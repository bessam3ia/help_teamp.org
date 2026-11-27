# -*- coding: utf-8 -*-
from odoo import models, fields, api

class DisasterRequestNeed(models.Model):
    _name = 'disaster.request.need'
    _description = 'Categorized Emergency Need Line'

    request_id = fields.Many2one(
        'disaster.request',
        string='Disaster Request',
        required=True,
        ondelete='cascade',
        index=True
    )
    category = fields.Selection([
        ('water', 'Clean Water (Liters)'),
        ('food', 'Food Supplies'),
        ('shelter', 'Shelter / Tents / Blankets'),
        ('clothing', 'Warm Clothing / Hygiene'),
        ('medical', 'Medical Aid / First Aid'),
        ('search_rescue', 'Search & Rescue Extraction')
    ], string='Category', required=True, index=True)

    food_storage_type = fields.Selection([
        ('non_perishable', 'Non-Perishable / Dry Goods'),
        ('daily', 'Daily Fresh / Ready-to-Eat'),
        ('refrigerated', 'Cold Chain / Refrigerated')
    ], string='Food Storage Requirement', default='non_perishable')

    quantity_needed = fields.Integer(string='Estimated Quantity Needed', default=1)
    quantity = fields.Integer(string='Quantity', related='quantity_needed', store=True, readonly=False)
    notes = fields.Text(string='Specific Requirements / Notes')

    urgency_weight = fields.Float(
        string='Urgency Weight Points',
        compute='_compute_urgency_weight',
        store=True
    )

    status = fields.Selection([
        ('unmet', 'Unmet'),
        ('partially_met', 'Partially Met'),
        ('fulfilled', 'Fulfilled')
    ], string='Fulfillment Status', default='unmet', required=True)

    @api.depends('category', 'food_storage_type')
    def _compute_urgency_weight(self):
        for rec in self:
            if rec.category == 'medical':
                rec.urgency_weight = 15.0
            elif rec.category == 'water':
                rec.urgency_weight = 10.0
            elif rec.category == 'shelter':
                rec.urgency_weight = 8.0
            elif rec.category == 'food':
                if rec.food_storage_type == 'refrigerated':
                    rec.urgency_weight = 8.0
                else:
                    rec.urgency_weight = 5.0
            elif rec.category == 'clothing':
                rec.urgency_weight = 3.0
            elif rec.category == 'search_rescue':
                rec.urgency_weight = 20.0
            else:
                rec.urgency_weight = 0.0
