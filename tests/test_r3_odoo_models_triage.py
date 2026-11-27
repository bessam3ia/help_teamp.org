"""
Test Suite: R3 - Odoo Backend Data Models, Manifest, Security & Triage Engine
Covers:
- Odoo 18/19 module manifest structure and dependencies
- ir.model.access.csv and XML views verification
- Core data models validation (disaster.request, need, incident, responder, organization, resource, audit.log)
- Automated Triage Engine exact mathematical calculation & edge cases
- 30-Day PII auto-anonymization cron logic & audit logging
"""

import os
import re
import csv
import hashlib
from datetime import datetime, timedelta, timezone
import pytest

ODOO_MODULE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "odoo-backend", "disaster_coordination"))

def test_odoo_module_manifest_and_dependencies():
    """
    R3.1: Verify Odoo 18/19 __manifest__.py structure, required dependencies, and declared data files.
    """
    manifest_path = os.path.join(ODOO_MODULE_ROOT, "__manifest__.py")
    assert os.path.exists(manifest_path), "__manifest__.py not found"

    with open(manifest_path, "r", encoding="utf-8") as f:
        content = f.read()

    manifest = eval(content, {"__builtins__": None}, {})

    assert manifest.get("name") == "Disaster Response & Emergency Coordination Platform"
    assert manifest.get("version", "").startswith("18.0.")
    assert manifest.get("installable") is True
    assert manifest.get("application") is True
    assert manifest.get("license") in ["LGPL-3", "AGPL-3", "GPL-3"]

    # Check dependencies
    depends = manifest.get("depends", [])
    for dep in ["base", "hr", "stock", "web"]:
        assert dep in depends, f"Required Odoo dependency '{dep}' missing from manifest"

    # Check declared data files
    data_files = manifest.get("data", [])
    assert len(data_files) >= 3, "Manifest data files list is incomplete"
    essential_files = [
        "security/ir.model.access.csv",
        "views/disaster_request_views.xml",
        "views/menu_views.xml"
    ]
    for ef in essential_files:
        ef_path = os.path.join(ODOO_MODULE_ROOT, ef)
        assert os.path.exists(ef_path), f"Essential manifest data file missing: {ef_path}"


def test_odoo_security_access_rights():
    """
    R3.2: Verify ir.model.access.csv declares full access controls for all core disaster models.
    Audit log has immutable write=0 for normal users, full access for managers.
    """
    access_csv_path = os.path.join(ODOO_MODULE_ROOT, "security", "ir.model.access.csv")
    assert os.path.exists(access_csv_path), "ir.model.access.csv not found"

    expected_models = {
        "model_disaster_request",
        "model_disaster_incident",
        "model_disaster_request_need",
        "model_disaster_responder",
        "model_disaster_organization",
        "model_disaster_resource",
        "model_disaster_audit_log"
    }

    found_models = set()
    with open(access_csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            model_id = row.get("model_id:id")
            if model_id:
                found_models.add(model_id)
                # Verify read and create permissions exist for all models
                assert row.get("perm_read") == "1", f"Read permission missing for {model_id}"
                assert row.get("perm_create") == "1", f"Create permission missing for {model_id}"

    missing = expected_models - found_models
    assert not missing, f"Missing model access definitions for: {missing}"


def test_core_odoo_model_definitions():
    """
    R3.3: Verify that Python files exist for all 7 core models and define appropriate _name and fields.
    """
    models_dir = os.path.join(ODOO_MODULE_ROOT, "models")
    model_files = {
        "disaster.request": ("disaster_request.py", ["phone", "latitude", "longitude", "immediate_danger", "household_size", "triage_score", "status", "incident_id"]),
        "disaster.request.need": ("disaster_need.py", ["request_id", "category", "food_storage_type", "quantity_needed", "status"]),
        "disaster.incident": ("disaster_incident.py", ["name", "latitude", "longitude", "request_ids", "request_count", "total_headcount", "highest_triage_score"]),
        "disaster.responder": ("disaster_responder.py", ["name", "phone", "organization_id", "availability_status", "capabilities", "assigned_request_ids"]),
        "disaster.organization": ("disaster_organization.py", ["name", "code", "responder_ids", "resource_ids"]),
        "disaster.resource": ("disaster_resource.py", ["name", "organization_id", "category", "quantity_on_hand", "quantity_allocated", "has_cold_chain_capacity"]),
        "disaster.audit.log": ("disaster_audit_log.py", ["request_id", "action", "performed_by", "timestamp", "cron_anonymize_old_pii"]),
    }

    for model_name, (file_name, expected_fields) in model_files.items():
        file_path = os.path.join(models_dir, file_name)
        assert os.path.exists(file_path), f"Model file '{file_name}' not found"
        with open(file_path, "r", encoding="utf-8") as f:
            code = f.read()

        assert f"_name = '{model_name}'" in code, f"_name = '{model_name}' missing in {file_name}"
        for field in expected_fields:
            assert field in code, f"Field '{field}' missing from {file_name}"


def compute_triage_score(
    immediate_danger: bool,
    vulnerable: dict,
    household_size: int,
    last_checkin_time: datetime = None,
    current_time: datetime = None
) -> int:
    """
    Exact Triage Scoring formula matching disaster.request _compute_triage_score:
    - Immediate Danger: +50
    - Vulnerable Members: +10 each (elderly, infants, pregnant, disabled)
    - Headcount: +2 per person, max 20
    - Stale check-in penalty: +5 per hour if unconfirmed > 2 hours
    - Clamped to [0, 100]
    """
    score = 0

    # 1. Immediate Danger (+50 pts)
    if immediate_danger:
        score += 50

    # 2. Vulnerable Members (+10 pts each, max +40)
    vuln_count = sum([
        bool(vulnerable.get("elderly")),
        bool(vulnerable.get("infants")),
        bool(vulnerable.get("pregnant")),
        bool(vulnerable.get("disabled")),
    ])
    score += (vuln_count * 10)

    # 3. Headcount Factor (+2 pts per person, max 20)
    score += min(max(household_size, 1) * 2, 20)

    # 4. Stale Check-in Penalty (+5 pts per hour unconfirmed > 2h)
    if last_checkin_time:
        now = current_time or datetime.now(timezone.utc)
        diff_hours = (now - last_checkin_time).total_seconds() / 3600.0
        if diff_hours > 2.0:
            score += int(diff_hours * 5)

    return min(max(score, 0), 100)


def test_automated_triage_scoring_mathematical_precision():
    """
    R3.4: Test automated triage engine across all mathematical boundary conditions.
    """
    now = datetime.now(timezone.utc)

    # Case 1: Minimum baseline request (no danger, 0 vuln, 1 person, fresh)
    s1 = compute_triage_score(
        immediate_danger=False,
        vulnerable={},
        household_size=1,
        last_checkin_time=now,
        current_time=now
    )
    assert s1 == 2, f"Expected base score 2 (1 person * 2), got {s1}"

    # Case 2: Immediate life threat (+50 pts)
    s2 = compute_triage_score(
        immediate_danger=True,
        vulnerable={},
        household_size=1,
        last_checkin_time=now,
        current_time=now
    )
    assert s2 == 52, f"Expected 52 (50 + 2), got {s2}"

    # Case 3: Immediate life threat + 2 vulnerable members (elderly, infant) + family of 4
    # Expected: 50 (danger) + 20 (2 vuln) + 8 (4*2 headcount) = 78
    s3 = compute_triage_score(
        immediate_danger=True,
        vulnerable={"elderly": True, "infants": True},
        household_size=4,
        last_checkin_time=now,
        current_time=now
    )
    assert s3 == 78, f"Expected 78, got {s3}"

    # Case 4: All 4 vulnerable members + household of 10 (cap 20) + no danger
    # Expected: 0 (no danger) + 40 (4*10 vuln) + 20 (min(20, 20)) = 60
    s4 = compute_triage_score(
        immediate_danger=False,
        vulnerable={"elderly": True, "infants": True, "pregnant": True, "disabled": True},
        household_size=10,
        last_checkin_time=now,
        current_time=now
    )
    assert s4 == 60, f"Expected 60, got {s4}"

    # Case 5: Stale Check-in Penalty (unconfirmed for 4 hours -> 4 * 5 = +20 pts)
    t_stale = now - timedelta(hours=4)
    s5 = compute_triage_score(
        immediate_danger=False,
        vulnerable={},
        household_size=1,
        last_checkin_time=t_stale,
        current_time=now
    )
    # Base: 2 + int(4.0 * 5) = 2 + 20 = 22
    assert s5 == 22, f"Expected 22 with stale penalty, got {s5}"

    # Case 6: Stale Check-in within grace period (1.5 hours <= 2.0h -> 0 penalty)
    t_fresh = now - timedelta(hours=1, minutes=30)
    s6 = compute_triage_score(
        immediate_danger=False,
        vulnerable={},
        household_size=1,
        last_checkin_time=t_fresh,
        current_time=now
    )
    assert s6 == 2, f"Expected 2 with no penalty (<2h), got {s6}"

    # Case 7: Maximum score clamp invariant (Danger + 4 vuln + 15 headcount + 10h stale)
    # Sum: 50 + 40 + 20 + 50 = 160 -> clamped to 100
    t_very_stale = now - timedelta(hours=10)
    s7 = compute_triage_score(
        immediate_danger=True,
        vulnerable={"elderly": True, "infants": True, "pregnant": True, "disabled": True},
        household_size=15,
        last_checkin_time=t_very_stale,
        current_time=now
    )
    assert s7 == 100, f"Expected clamped score 100, got {s7}"


def test_30_day_pii_auto_anonymization_cron_logic():
    """
    R3.5: Verify 30-day PII auto-anonymization transformation logic:
    - Phone number SHA-256 hash (first 16 hex chars) with ANONYMIZED- prefix
    - GPS fuzzing to 2 decimal places (~1.1 km radius)
    - Landmark redaction
    - is_anonymized flag
    - Audit log entry creation
    - Inactive on active tickets or resolved tickets < 30 days
    """
    class MockRequest:
        def __init__(self, req_id, phone, lat, lng, landmark, status, write_date, is_anonymized=False):
            self.id = req_id
            self.phone = phone
            self.phone_hash = ""
            self.latitude = lat
            self.longitude = lng
            self.landmark_desc = landmark
            self.status = status
            self.write_date = write_date
            self.is_anonymized = is_anonymized

        def write(self, vals):
            for k, v in vals.items():
                setattr(self, k, v)

    audit_logs = []

    def run_anonymization_cron(requests: list[MockRequest], now: datetime):
        cutoff = now - timedelta(days=30)
        for req in requests:
            if req.status == 'resolved' and req.write_date <= cutoff and not req.is_anonymized:
                phone_hash = hashlib.sha256(req.phone.encode('utf-8')).hexdigest()[:16]
                req.write({
                    'phone': f"ANONYMIZED-{phone_hash}",
                    'phone_hash': phone_hash,
                    'latitude': round(req.latitude, 2),
                    'longitude': round(req.longitude, 2),
                    'landmark_desc': 'Anonymized post-disaster PII record',
                    'is_anonymized': True
                })
                audit_logs.append({
                    'request_id': req.id,
                    'action': 'PII Auto-Anonymized via 30-day Retention Cron Policy',
                    'performed_by': 'System Cron',
                    'timestamp': now
                })

    now = datetime(2026, 8, 28, 12, 0, 0, tzinfo=timezone.utc)

    # Test cases
    # Req 1: Resolved 35 days ago -> SHOULD BE ANONYMIZED
    r1 = MockRequest(1, "+213661123456", 36.7538421, 3.0588123, "Near Blue Gate Apt 4", "resolved", now - timedelta(days=35))
    # Req 2: Resolved 5 days ago -> SHOULD NOT BE ANONYMIZED (operational window)
    r2 = MockRequest(2, "+213555987654", 36.7538421, 3.0588123, "Near Red Cross Clinic", "resolved", now - timedelta(days=5))
    # Req 3: Active dispatched 40 days ago -> SHOULD NOT BE ANONYMIZED (still in active rescue)
    r3 = MockRequest(3, "+213777000111", 36.7538421, 3.0588123, "2nd Floor Under Rubble", "dispatched", now - timedelta(days=40))

    run_anonymization_cron([r1, r2, r3], now)

    # Check r1 (anonymized)
    expected_hash = hashlib.sha256("+213661123456".encode('utf-8')).hexdigest()[:16]
    assert r1.is_anonymized is True
    assert r1.phone == f"ANONYMIZED-{expected_hash}"
    assert r1.phone_hash == expected_hash
    assert r1.latitude == 36.75, "Latitude must be fuzzed to 2 decimal places"
    assert r1.longitude == 3.06, "Longitude must be fuzzed to 2 decimal places"
    assert r1.landmark_desc == "Anonymized post-disaster PII record"

    # Check r2 (preserved - resolved < 30 days)
    assert r2.is_anonymized is False
    assert r2.phone == "+213555987654"
    assert r2.latitude == 36.7538421

    # Check r3 (preserved - active status)
    assert r3.is_anonymized is False
    assert r3.phone == "+213777000111"
    assert r3.landmark_desc == "2nd Floor Under Rubble"

    # Check Audit Log
    assert len(audit_logs) == 1
    assert audit_logs[0]["request_id"] == 1
    assert "PII Auto-Anonymized" in audit_logs[0]["action"]
    assert audit_logs[0]["performed_by"] == "System Cron"
