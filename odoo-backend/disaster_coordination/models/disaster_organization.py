# -*- coding: utf-8 -*-
from odoo import models, fields

class DisasterOrganization(models.Model):
    _name = 'disaster.organization'
    _description = 'Participating Relief Organization / NGO'
    _sql_constraints = [
        ('code_uniq', 'unique(code)', 'Organization Code must be unique!')
    ]

    name = fields.Char(string='Organization Name', required=True)
    code = fields.Char(string='Org Code', required=True, copy=False, index=True)
    company_id = fields.Many2one(
        'res.company',
        string='Legal Company Entity',
        default=lambda self: self.env.company
    )
    contact_email = fields.Char(string='Operations Contact Email')
    contact_phone = fields.Char(string='Emergency 24/7 Hotline Phone')
    
    coordinator_user_ids = fields.Many2many(
        'res.users',
        'disaster_org_coordinator_rel',
        'org_id',
        'user_id',
        string='Designated Coordinators'
    )
    responder_ids = fields.One2many(
        'disaster.responder',
        'organization_id',
        string='Active Responders'
    )
    resource_ids = fields.One2many(
        'disaster.resource',
        'organization_id',
        string='Inventory Depots'
    )
    request_ids = fields.One2many(
        'disaster.request',
        'organization_id',
        string='Assigned Emergency Cases'
    )
