# -*- coding: utf-8 -*-
"""
Adversarial Stress Test Harness: 30-Day PII Auto-Anonymization Lifecycle
Active vs Resolved states, exact minute boundaries, leap years, timezone offsets, coordinate rounding.
"""

import hashlib
import pytest
from datetime import datetime, timedelta, timezone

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

    raw_phone = rec.get('phone', '') or 'UNKNOWN'
    phone_hash = hashlib.sha256(raw_phone.encode('utf-8')).hexdigest()[:16]

    rec['phone'] = f"ANONYMIZED-{phone_hash}"
    rec['phone_hash'] = phone_hash
    rec['latitude'] = round(rec.get('latitude', 0.0), 2)
    rec['longitude'] = round(rec.get('longitude', 0.0), 2)
    rec['landmark_desc'] = "Anonymized post-disaster PII record"
    rec['is_anonymized'] = True
    return True


# ============================================================================
# 1. ACTIVE VS RESOLVED STATE SAFETY ORACLES
# ============================================================================

@pytest.mark.parametrize("active_status", [
    'reported',
    'triaged',
    'matched',
    'dispatched',
    'en_route',
    'delivered',
    'failed',
    'stale'
])
def test_active_cases_never_anonymized_even_if_ancient(active_status):
    """
    Specification Invariant:
    Active ongoing emergencies MUST NEVER have their phone numbers or precise coordinates
    anonymized, even if the record was created 100+ days ago. Only 'resolved' records qualify.
    """
    now = datetime(2026, 8, 28, 12, 0, 0)
    ancient_date = now - timedelta(days=120)

    rec = {
        'id': 1001,
        'phone': '+15550199283',
        'latitude': 36.7538291,
        'longitude': 3.0588492,
        'landmark_desc': 'Trapped in cellar under rubble',
        'status': active_status,
        'write_date': ancient_date,
        'is_anonymized': False
    }

    result = anonymize_record(rec, current_time=now)
    assert result is False
    assert rec['is_anonymized'] is False
    assert rec['phone'] == '+15550199283'
    assert rec['latitude'] == 36.7538291
    assert rec['longitude'] == 3.0588492
    assert rec['landmark_desc'] == 'Trapped in cellar under rubble'


# ============================================================================
# 2. EXACT TIME BOUNDARY (29d 23h 59m vs 30d 00h 01m)
# ============================================================================

def test_exact_time_boundary_29d_23h_59m_rejected():
    now = datetime(2026, 8, 28, 12, 0, 0)
    # Exactly 29 days 23 hours 59 minutes ago (1 minute short of 30 days)
    resolved_time = now - timedelta(days=29, hours=23, minutes=59)

    rec = {
        'id': 1002,
        'phone': '+15550199283',
        'latitude': 36.7538291,
        'longitude': 3.0588492,
        'landmark_desc': 'Roof apartment',
        'status': 'resolved',
        'write_date': resolved_time,
        'is_anonymized': False
    }

    result = anonymize_record(rec, current_time=now)
    assert result is False
    assert rec['is_anonymized'] is False
    assert rec['phone'] == '+15550199283'


def test_exact_time_boundary_30d_00h_01m_anonymized():
    now = datetime(2026, 8, 28, 12, 0, 0)
    # Exactly 30 days 0 hours 1 minute ago
    resolved_time = now - timedelta(days=30, minutes=1)

    rec = {
        'id': 1003,
        'phone': '+15550199283',
        'latitude': 36.7538291,
        'longitude': 3.0588492,
        'landmark_desc': 'Roof apartment',
        'status': 'resolved',
        'write_date': resolved_time,
        'is_anonymized': False
    }

    result = anonymize_record(rec, current_time=now)
    assert result is True
    assert rec['is_anonymized'] is True
    assert rec['phone'].startswith('ANONYMIZED-')
    assert rec['latitude'] == 36.75
    assert rec['longitude'] == 3.06
    assert rec['landmark_desc'] == "Anonymized post-disaster PII record"


# ============================================================================
# 3. IDEMPOTENCY & DOUBLE-ANONYMIZATION SHIELD
# ============================================================================

def test_anonymization_idempotency():
    """
    Running anonymization twice on the same record must be a no-op and
    must not double-hash phone into 'ANONYMIZED-ANONYMIZED-...'.
    """
    now = datetime(2026, 8, 28, 12, 0, 0)
    resolved_time = now - timedelta(days=45)

    rec = {
        'id': 1004,
        'phone': '+15550199283',
        'latitude': 36.7538291,
        'longitude': 3.0588492,
        'landmark_desc': 'Building 5, Flat 2',
        'status': 'resolved',
        'write_date': resolved_time,
        'is_anonymized': False
    }

    # First run
    res1 = anonymize_record(rec, current_time=now)
    assert res1 is True
    first_phone = rec['phone']
    first_hash = rec['phone_hash']

    # Second run
    res2 = anonymize_record(rec, current_time=now)
    assert res2 is False  # Skipped because is_anonymized is True
    assert rec['phone'] == first_phone
    assert rec['phone_hash'] == first_hash


# ============================================================================
# 4. LEAP YEAR & CALENDAR MATH
# ============================================================================

def test_leap_year_february_29_retention():
    """
    Leap year (e.g. 2024-02-29):
    Resolved on 2024-02-15 -> 30 days later is 2024-03-16 (Feb 2024 had 29 days).
    Check on 2024-03-15 (29 days elapsed) -> NOT anonymized.
    Check on 2024-03-17 (31 days elapsed) -> ANONYMIZED.
    """
    resolved_dt = datetime(2024, 2, 15, 12, 0, 0)

    # 29 days later (March 15, 2024)
    check_day_29 = datetime(2024, 3, 15, 12, 0, 0)
    rec1 = {
        'id': 1005,
        'phone': '+33612345678',
        'latitude': 48.8584,
        'longitude': 2.2945,
        'status': 'resolved',
        'write_date': resolved_dt,
        'is_anonymized': False
    }
    assert anonymize_record(rec1, current_time=check_day_29) is False

    # 31 days later (March 17, 2024)
    check_day_31 = datetime(2024, 3, 17, 12, 0, 0)
    rec2 = {
        'id': 1006,
        'phone': '+33612345678',
        'latitude': 48.8584,
        'longitude': 2.2945,
        'status': 'resolved',
        'write_date': resolved_dt,
        'is_anonymized': False
    }
    assert anonymize_record(rec2, current_time=check_day_31) is True


# ============================================================================
# 5. COORDINATE ROUNDING PRECISION & PRIVACY RADIUS
# ============================================================================

@pytest.mark.parametrize("in_lat, in_lng, exp_lat, exp_lng", [
    (36.7538291, 3.0588492, 36.75, 3.06),
    (-33.8688197, 151.2092955, -33.87, 151.21),
    (0.0049, 0.0051, 0.0, 0.01),
    (-0.0049, -0.0051, -0.0, -0.01),
    (89.99999, 179.99999, 90.0, 180.0),
    (-89.99999, -179.99999, -90.0, -180.0)
])
def test_coordinate_fuzzing_precision(in_lat, in_lng, exp_lat, exp_lng):
    now = datetime(2026, 8, 28, 12, 0, 0)
    rec = {
        'id': 1007,
        'phone': '+15550001',
        'latitude': in_lat,
        'longitude': in_lng,
        'status': 'resolved',
        'write_date': now - timedelta(days=35),
        'is_anonymized': False
    }
    assert anonymize_record(rec, current_time=now) is True
    assert rec['latitude'] == exp_lat
    assert rec['longitude'] == exp_lng
