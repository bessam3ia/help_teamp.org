# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
import logging

_logger = logging.getLogger(__name__)

class DisasterIncident(models.Model):
    _name = 'disaster.incident'
    _description = 'Clustered Disaster Incident Zone'
    _order = 'highest_triage_score desc, create_date desc'

    name = fields.Char(
        string='Incident Cluster Code',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New')
    )
    latitude = fields.Float(string='Centroid Latitude', digits=(10, 7), required=True)
    longitude = fields.Float(string='Centroid Longitude', digits=(10, 7), required=True)
    landmark_desc = fields.Char(string='Incident Landmark / Zone Title')
    
    request_ids = fields.One2many('disaster.request', 'incident_id', string='Grouped Member Requests')
    request_count = fields.Integer(string='Total Submissions', compute='_compute_incident_metrics', store=True)
    total_headcount = fields.Integer(string='Total Affected Headcount', compute='_compute_incident_metrics', store=True)
    highest_triage_score = fields.Integer(string='Peak Triage Score', compute='_compute_incident_metrics', store=True)
    
    severity = fields.Selection([
        ('low', 'Low (0-25)'),
        ('medium', 'Medium (26-50)'),
        ('high', 'High (51-75)'),
        ('critical', 'Critical (76-100)')
    ], string='Severity Level', compute='_compute_incident_metrics', store=True)

    incident_status = fields.Selection([
        ('active', 'Active Ingestion'),
        ('responding', 'Responders Deployed'),
        ('contained', 'Contained / Stabilized'),
        ('closed', 'Closed')
    ], string='Incident Status', default='active', required=True)

    active = fields.Boolean(string='Active Zone', default=True, index=True)
    organization_id = fields.Many2one('disaster.organization', string='Primary Coordinating Org')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)

    min_lat = fields.Float(string='Min Latitude', digits=(10, 7), compute='_compute_incident_metrics', store=True)
    max_lat = fields.Float(string='Max Latitude', digits=(10, 7), compute='_compute_incident_metrics', store=True)
    min_lng = fields.Float(string='Min Longitude', digits=(10, 7), compute='_compute_incident_metrics', store=True)
    max_lng = fields.Float(string='Max Longitude', digits=(10, 7), compute='_compute_incident_metrics', store=True)
    bounding_box = fields.Char(string='Bounding Box (SW/NE)', compute='_compute_incident_metrics', store=True)

    @api.model
    def create(self, vals):
        if vals.get('name', _('New')) == _('New'):
            seq = self.env['ir.sequence'].next_by_code('disaster.incident')
            vals['name'] = seq or _('New')
        return super(DisasterIncident, self).create(vals)

    @api.depends(
        'request_ids',
        'request_ids.household_size',
        'request_ids.triage_score',
        'request_ids.latitude',
        'request_ids.longitude'
    )
    def _compute_incident_metrics(self):
        for rec in self:
            requests = rec.request_ids
            count = len(requests)
            rec.request_count = count

            if count > 0:
                rec.total_headcount = sum(r.household_size for r in requests)
                scores = [r.triage_score for r in requests]
                max_score = max(scores) if scores else 0
                rec.highest_triage_score = max_score

                # Calculate Centroid: arithmetic mean of member coordinates
                lats = [r.latitude for r in requests if r.latitude]
                lngs = [r.longitude for r in requests if r.longitude]

                if lats and lngs:
                    rec.latitude = sum(lats) / len(lats)
                    rec.longitude = sum(lngs) / len(lngs)
                    rec.min_lat = min(lats)
                    rec.max_lat = max(lats)
                    rec.min_lng = min(lngs)
                    rec.max_lng = max(lngs)
                    rec.bounding_box = f"[{rec.min_lat:.5f},{rec.min_lng:.5f}]-[{rec.max_lat:.5f},{rec.max_lng:.5f}]"
                else:
                    rec.bounding_box = ""

                # Compute Severity Classification
                if max_score >= 76:
                    rec.severity = 'critical'
                elif max_score >= 51:
                    rec.severity = 'high'
                elif max_score >= 26:
                    rec.severity = 'medium'
                else:
                    rec.severity = 'low'
            else:
                rec.total_headcount = 0
                rec.highest_triage_score = 0
                rec.severity = 'low'
                rec.bounding_box = ""
