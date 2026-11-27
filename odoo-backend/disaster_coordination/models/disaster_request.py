# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from datetime import datetime, timedelta
import math
import logging

_logger = logging.getLogger(__name__)

class DisasterRequest(models.Model):
    _name = 'disaster.request'
    _description = 'Disaster Emergency Request'
    _order = 'triage_score desc, create_date desc'

    name = fields.Char(
        string='Reference Number',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New')
    )
    phone = fields.Char(string='Reporter Phone', required=True, index=True)
    phone_hash = fields.Char(string='Obfuscated Phone Hash', readonly=True, index=True)
    
    latitude = fields.Float(string='Latitude', digits=(10, 7), required=True)
    longitude = fields.Float(string='Longitude', digits=(10, 7), required=True)
    plus_code = fields.Char(string='Plus Code / Grid')
    landmark_desc = fields.Text(string='Landmark Description')

    immediate_danger = fields.Boolean(string='Immediate Life Threat / Rescue', default=False, index=True)
    household_size = fields.Integer(string='Affected Household Headcount', default=1)
    
    has_elderly = fields.Boolean(string='Has Elderly (65+)', default=False)
    has_infants = fields.Boolean(string='Has Infants/Children', default=False)
    has_pregnant = fields.Boolean(string='Has Pregnant Women', default=False)
    has_disabled = fields.Boolean(string='Has Disabled/Medical Condition', default=False)

    need_ids = fields.One2many('disaster.request.need', 'request_id', string='Categorized Needs')
    incident_id = fields.Many2one('disaster.incident', string='Clustered Parent Incident', index=True)
    responder_id = fields.Many2one('disaster.responder', string='Assigned Responder', index=True)
    organization_id = fields.Many2one('disaster.organization', string='Assigned Organization', index=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)

    status = fields.Selection([
        ('reported', 'Reported'),
        ('triaged', 'Triaged'),
        ('matched', 'Matched to Org'),
        ('dispatched', 'Dispatched / En Route'),
        ('en_route', 'En Route'),
        ('delivered', 'Delivered'),
        ('resolved', 'Resolved'),
        ('failed', 'Delivery Failed'),
        ('stale', 'Stale / Needs Re-check')
    ], string='Status', default='reported', required=True, tracking=True, index=True)

    triage_score = fields.Integer(
        string='Automated Triage Score (0-100)',
        compute='_compute_triage_score',
        store=True,
        index=True
    )
    last_checkin_time = fields.Datetime(string='Last Reporter Check-in', default=fields.Datetime.now)
    is_anonymized = fields.Boolean(string='PII Anonymized', default=False, index=True)
    resolution_notes = fields.Text(string='Resolution / Delivery Notes')

    @api.model
    def create(self, vals):
        if vals.get('name', _('New')) == _('New'):
            seq = self.env['ir.sequence'].next_by_code('disaster.request')
            vals['name'] = seq or _('New')
        request_rec = super(DisasterRequest, self).create(vals)
        request_rec._auto_cluster_incident()
        return request_rec

    @api.depends(
        'immediate_danger', 'household_size', 'has_elderly', 'has_infants',
        'has_pregnant', 'has_disabled', 'need_ids', 'need_ids.category',
        'need_ids.food_storage_type', 'create_date', 'last_checkin_time'
    )
    def _compute_triage_score(self):
        for rec in self:
            score = 0

            # 1. Immediate Danger (+50 pts)
            if rec.immediate_danger:
                score += 50

            # 2. Vulnerable Members (+10 pts each: elderly, infants, pregnant, disabled)
            vulnerable_count = sum([
                bool(rec.has_elderly),
                bool(rec.has_infants),
                bool(rec.has_pregnant),
                bool(rec.has_disabled)
            ])
            score += (vulnerable_count * 10)

            # 3. Categorized Needs Urgency Score (capped at 25 pts)
            needs_weight = 0
            for need in rec.need_ids:
                if need.category == 'medical':
                    needs_weight += 15
                elif need.category == 'water':
                    needs_weight += 10
                elif need.category == 'shelter':
                    needs_weight += 8
                elif need.category == 'food':
                    if need.food_storage_type == 'refrigerated':
                        needs_weight += 8
                    else:
                        needs_weight += 5
                elif need.category == 'clothing':
                    needs_weight += 3
                elif need.category == 'search_rescue':
                    needs_weight += 20
            score += min(needs_weight, 25)

            # 4. Headcount Factor (+2 pts per person, capped at 20 pts)
            headcount = rec.household_size if rec.household_size > 0 else 1
            score += min(headcount * 2, 20)

            # 5. Stale Check-in Penalty (+5 pts per hour unconfirmed after 2 hours)
            checkin_dt = rec.last_checkin_time or rec.create_date
            if checkin_dt:
                now_dt = fields.Datetime.now()
                diff_seconds = (now_dt - checkin_dt).total_seconds()
                if diff_seconds > 7200:  # > 2 hours
                    diff_hours = diff_seconds / 3600.0
                    stale_score = int(diff_hours * 5)
                    score += stale_score

            # Clamp strictly between 0 and 100
            rec.triage_score = max(0, min(100, score))

    def _auto_cluster_incident(self):
        """
        Auto-groups requests within 150m (0.15km) and 3 hours into a single disaster.incident.
        Updates incident centroid, headcount, request count, and peak severity.
        """
        for rec in self:
            if not rec.latitude and not rec.longitude:
                continue

            three_hours_ago = fields.Datetime.now() - timedelta(hours=3)
            recent_incidents = self.env['disaster.incident'].search([
                ('create_date', '>=', three_hours_ago),
                ('active', '=', True)
            ])

            matched_incident = None
            min_dist = float('inf')

            for inc in recent_incidents:
                dist_km = self._haversine(rec.latitude, rec.longitude, inc.latitude, inc.longitude)
                if dist_km <= 0.15 and dist_km < min_dist:  # 150 meters threshold
                    min_dist = dist_km
                    matched_incident = inc

            if matched_incident:
                rec.incident_id = matched_incident.id
                matched_incident._compute_incident_metrics()
            else:
                new_inc = self.env['disaster.incident'].create({
                    'latitude': rec.latitude,
                    'longitude': rec.longitude,
                    'landmark_desc': rec.landmark_desc or 'Clustered Emergency Zone',
                    'active': True,
                    'organization_id': rec.organization_id.id if rec.organization_id else False,
                })
                rec.incident_id = new_inc.id
                new_inc._compute_incident_metrics()

    @staticmethod
    def _haversine(lat1, lon1, lat2, lon2):
        """
        Calculate the great-circle distance between two points on the Earth (in kilometers).
        """
        R = 6371.0  # Earth radius in kilometers
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = math.sin(dlat / 2.0) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2.0) ** 2
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
        return R * c
