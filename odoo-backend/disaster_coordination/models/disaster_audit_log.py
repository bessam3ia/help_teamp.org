# -*- coding: utf-8 -*-
from odoo import models, fields, api
from datetime import datetime, timedelta
import hashlib
import logging

_logger = logging.getLogger(__name__)

class DisasterAuditLog(models.Model):
    _name = 'disaster.audit.log'
    _description = 'Audit Trail & PII Privacy Management'
    _order = 'timestamp desc'

    request_id = fields.Many2one('disaster.request', string='Target Request', ondelete='cascade', index=True)
    action = fields.Char(string='Action Taken', required=True)
    performed_by = fields.Char(string='User / System Process', default='System')
    timestamp = fields.Datetime(string='Timestamp', default=fields.Datetime.now, index=True)
    details = fields.Text(string='Action Details')

    @api.model
    def cron_anonymize_old_pii(self):
        """
        Scheduled Cron: Anonymizes PII (phone number SHA-256 hashing, 2-decimal GPS fuzzing,
        landmark redaction) for requests resolved over 30 days ago.
        """
        thirty_days_ago = fields.Datetime.now() - timedelta(days=30)
        old_requests = self.env['disaster.request'].search([
            ('status', '=', 'resolved'),
            ('write_date', '<=', thirty_days_ago),
            ('is_anonymized', '=', False)
        ])

        _logger.info("Running 30-Day PII Auto-Anonymization Cron on %d resolved records...", len(old_requests))

        anonymized_count = 0
        for req in old_requests:
            raw_phone = req.phone or 'UNKNOWN'
            phone_hash = hashlib.sha256(raw_phone.encode('utf-8')).hexdigest()[:16]
            
            # Fuzz GPS coordinates to 2 decimal places (~1.1km resolution)
            fuzzed_lat = round(req.latitude, 2) if req.latitude else 0.0
            fuzzed_lng = round(req.longitude, 2) if req.longitude else 0.0

            req.write({
                'phone': f'ANONYMIZED-{phone_hash}',
                'phone_hash': phone_hash,
                'latitude': fuzzed_lat,
                'longitude': fuzzed_lng,
                'landmark_desc': 'Anonymized post-disaster PII record',
                'is_anonymized': True
            })

            self.create({
                'request_id': req.id,
                'action': 'PII Auto-Anonymized via 30-day Retention Cron Policy',
                'performed_by': 'System Cron',
                'details': f'Phone hashed to {phone_hash}, GPS fuzzed to 2 decimals ({fuzzed_lat}, {fuzzed_lng}), landmark redacted.'
            })
            anonymized_count += 1

        _logger.info("Successfully anonymized %d disaster request records.", anonymized_count)
        return anonymized_count
