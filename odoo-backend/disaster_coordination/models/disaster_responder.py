# -*- coding: utf-8 -*-
from odoo import models, fields

class DisasterResponder(models.Model):
    _name = 'disaster.responder'
    _description = 'Field Disaster Emergency Responder'

    name = fields.Char(string='Responder Full Name', required=True)
    phone = fields.Char(string='Contact Mobile Phone', required=True, index=True)
    user_id = fields.Many2one('res.users', string='Linked User Account', index=True)
    employee_id = fields.Many2one('hr.employee', string='Linked Employee Record')
    organization_id = fields.Many2one(
        'disaster.organization',
        string='Affiliated NGO / Organization',
        required=True,
        index=True
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company
    )

    availability_status = fields.Selection([
        ('available', 'Available for Dispatch'),
        ('deployed', 'Currently Deployed'),
        ('en_route', 'En Route to Target'),
        ('rest', 'Rest / Off-Duty'),
        ('offline', 'Offline / Inactive')
    ], string='Availability Status', default='available', required=True, index=True)

    capabilities = fields.Selection([
        ('general', 'General Supplies & Logistics'),
        ('medical', 'First Aid / Medical Rescue'),
        ('cold_chain', 'Cold Chain Delivery (Refrigerated Food & Meds)'),
        ('search_rescue', 'Search & Rescue Extraction Unit'),
        ('water_purification', 'Water Purification & Distribution')
    ], string='Specialized Capability', default='general', required=True)

    current_lat = fields.Float(string='Telemetry Latitude', digits=(10, 7))
    current_lng = fields.Float(string='Telemetry Longitude', digits=(10, 7))

    assigned_request_ids = fields.One2many(
        'disaster.request',
        'responder_id',
        string='Assigned Emergency Cases'
    )
