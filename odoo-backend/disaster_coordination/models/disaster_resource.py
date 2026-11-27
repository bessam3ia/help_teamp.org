# -*- coding: utf-8 -*-
from odoo import models, fields, api

class DisasterResource(models.Model):
    _name = 'disaster.resource'
    _description = 'Relief Inventory Stockpile Resource'
    _order = 'name asc'

    name = fields.Char(string='Resource Item Name', required=True)
    organization_id = fields.Many2one(
        'disaster.organization',
        string='Owner Organization / NGO',
        required=True,
        index=True
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company
    )
    category = fields.Selection([
        ('water', 'Clean Water (Liters)'),
        ('food_non_perishable', 'Food (Non-Perishable Packs)'),
        ('food_refrigerated', 'Food (Cold-Chain Packs)'),
        ('shelter', 'Tents & Emergency Shelter'),
        ('medical', 'Medical Aid & Trauma Kits'),
        ('clothing', 'Clothing & Thermal Blankets'),
        ('rescue_equipment', 'Search & Rescue Gear')
    ], string='Resource Category', required=True, index=True)

    quantity_on_hand = fields.Integer(string='Physical Stock On Hand', default=0)
    quantity_allocated = fields.Integer(string='Allocated / Reserved Stock', default=0)
    quantity_available = fields.Integer(
        string='Available Unallocated Stock',
        compute='_compute_quantity_available',
        store=True
    )
    has_cold_chain_capacity = fields.Boolean(string='Cold Chain Capable', default=False)
    location_desc = fields.Char(string='Depot / Warehouse Location')

    @api.depends('quantity_on_hand', 'quantity_allocated')
    def _compute_quantity_available(self):
        for rec in self:
            rec.quantity_available = max(0, rec.quantity_on_hand - rec.quantity_allocated)
