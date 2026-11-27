# -*- coding: utf-8 -*-
"""
Unit Tests for 30-Day PII Auto-Anonymization Logic & Retention Policy.
"""

import hashlib
import pytest
from datetime import datetime, timedelta

def anonymize_record(rec: dict, current_time: datetime = None) -> bool:
    """
    Simulates disaster.audit.log cron_anonymize_old_pii logic.
    """
    now = current_time or datetime.utcnow()
    thirty_days_ago = now - timedelta(days=30)

    # Condition: status == 'resolved' AND write_date <= thirty_days_ago AND not is_anonymized
    if rec.get('status') != 'resolved':
        return False
    if rec.get('write_date') > thirty_days_ago:
        return False
    if rec.get('is_anonymized', False):
        return False

    raw_phone = rec.get('phone', '')
    phone_hash = hashlib.sha256(raw_phone.encode('utf-8')).hexdigest()[:16]

    rec['phone'] = f"ANONYMIZED-{phone_hash}"
    rec['phone_hash'] = phone_hash
    rec['latitude'] = round(rec.get('latitude', 0.0), 2)
    rec['longitude'] = round(rec.get('longitude', 0.0), 2)
    rec['landmark_desc'] = "Anonymized post-disaster PII record"
    rec['is_anonymized'] = True
    return True


def test_anonymize_resolved_over_30_days():
    now = datetime(2026, 8, 28, 14, 0, 0)
    resolved_40d_ago = now - timedelta(days=40)

    record = {
        'id': 101,
        'phone': '+15550199283',
        'latitude': 36.7538291,
        'longitude': 3.0588492,
        'landmark_desc': 'Apartment 4B, Building 12, Blue Door',
        'status': 'resolved',
        'write_date': resolved_40d_ago,
        'is_anonymized': False
    }

    modified = anonymize_record(record, current_time=now)
    assert modified is True
    assert record['is_anonymized'] is True
    assert record['phone'].startswith('ANONYMIZED-')
    assert len(record['phone_hash']) == 16
    assert record['latitude'] == 36.75
    assert record['longitude'] == 3.06
    assert record['landmark_desc'] == "Anonymized post-disaster PII record"


def test_skip_resolved_less_than_30_days():
    now = datetime(2026, 8, 28, 14, 0, 0)
    resolved_5d_ago = now - timedelta(days=5)

    record = {
        'id': 102,
        'phone': '+15550199283',
        'latitude': 36.7538291,
        'longitude': 3.0588492,
        'landmark_desc': 'Apartment 4B',
        'status': 'resolved',
        'write_date': resolved_5d_ago,
        'is_anonymized': False
    }

    modified = anonymize_record(record, current_time=now)
    assert modified is False
    assert record['is_anonymized'] is False
    assert record['phone'] == '+15550199283'
    assert record['latitude'] == 36.7538291


def test_skip_unresolved_active_case_even_if_old():
    """Active cases (e.g. dispatched, reported) must never be anonymized while active"""
    now = datetime(2026, 8, 28, 14, 0, 0)
    opened_45d_ago = now - timedelta(days=45)

    record = {
        'id': 103,
        'phone': '+15550199283',
        'latitude': 36.7538291,
        'longitude': 3.0588492,
        'landmark_desc': 'Cave entrance near river',
        'status': 'dispatched',
        'write_date': opened_45d_ago,
        'is_anonymized': False
    }

    modified = anonymize_record(record, current_time=now)
    assert modified is False
    assert record['is_anonymized'] is False
    assert record['phone'] == '+15550199283'
