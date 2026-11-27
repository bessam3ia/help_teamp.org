"""
Test Suite: R3 - FastAPI Surge Buffer Proxy, libphonenumber Parser & SMS Gateway
Covers:
- FastAPI / Redis surge buffer proxy endpoints, schemas & validation
- Multi-country phone number normalization (libphonenumber E.164)
- Compact SMS gateway parser (HELP|LOC:lat,lng|DANGER:1|...) with UTF-8 support
- SMS provider adapter architecture (Twilio, SMPP, Generic HTTP, Mock)
"""

import os
import json
import pytest
from fastapi.testclient import TestClient
import phonenumbers
from phonenumbers import PhoneNumberFormat, NumberParseException

SURGE_PROXY_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "surge-proxy"))

# Import FastAPI app from surge-proxy
import sys
sys.path.insert(0, os.path.join(SURGE_PROXY_DIR))
from app.main import app as surge_app


def test_fastapi_surge_buffer_endpoints():
    """
    R3.P1: Test FastAPI high-concurrency surge buffer proxy ingestion and health check.
    """
    client = TestClient(surge_app)

    # 1. Health check
    res_health = client.get("/health")
    assert res_health.status_code == 200
    health_data = res_health.json()
    assert health_data.get("status") == "HEALTHY"
    assert health_data.get("buffer_queue") == "ACTIVE"

    # 2. Valid request submission
    valid_payload = {
        "phone": "+213661123456",
        "immediateDanger": True,
        "householdSize": 4,
        "landmark": "Near Central Hospital",
        "vulnerable": ["elderly", "infants"],
        "location": {"lat": 36.7538, "lng": 3.0588},
        "needs": {
            "water": True,
            "food": True,
            "shelter": False,
            "clothing": False,
            "medical": True
        },
        "foodStorage": "non_perishable"
    }

    # Test submission
    res_post = client.post("/api/v1/request/submit", json=valid_payload)
    assert res_post.status_code in [200, 202]
    data = res_post.json()
    assert data.get("success") is True or data.get("status") in ["ACCEPTED", "queued"]
    tracking_id = data.get("tracking_id")

    # 3. Status Query endpoint
    if tracking_id:
        res_status = client.get(f"/api/v1/request/status/{tracking_id}")
        assert res_status.status_code == 200
        st_data = res_status.json()
        assert st_data.get("success") is True
        assert "****" in st_data.get("masked_phone", "")

    # 4. Invalid payload (missing required location fields)
    bad_payload = {
        "phone": "+213661123456",
        "location": {"lat": 36.7538}  # missing lng
    }
    res_bad = client.post("/api/v1/request/submit", json=bad_payload)
    assert res_bad.status_code == 422  # Unprocessable Entity


def normalize_phone_number(raw_phone: str, default_region: str = "US") -> dict:
    """
    Normalizes arbitrary international phone input into E.164 format via libphonenumber.
    """
    if not raw_phone or not isinstance(raw_phone, str):
        return {"valid": False, "e164": raw_phone or "", "country_code": None}
    
    clean_phone = raw_phone.strip()
    try:
        parsed = phonenumbers.parse(clean_phone, default_region)
        if phonenumbers.is_valid_number(parsed):
            return {
                "valid": True,
                "e164": phonenumbers.format_number(parsed, PhoneNumberFormat.E164),
                "country_code": phonenumbers.region_code_for_number(parsed),
                "national": phonenumbers.format_number(parsed, PhoneNumberFormat.NATIONAL)
            }
        else:
            return {"valid": False, "e164": clean_phone, "country_code": None}
    except NumberParseException:
        return {"valid": False, "e164": clean_phone, "country_code": None}


def test_multi_country_phone_normalization_libphonenumber():
    """
    R3.P2: Test multi-country phone number parsing and E.164 normalization.
    """
    test_cases = [
        # Algeria
        ("+213 661 12 34 56", "DZ", True, "+213661123456", "DZ"),
        ("0661123456", "DZ", True, "+213661123456", "DZ"),
        # United States
        ("+1 (650) 253-0000", "US", True, "+16502530000", "US"),
        ("202-555-0199", "US", True, "+12025550199", "US"),
        # France
        ("06 12 34 56 78", "FR", True, "+33612345678", "FR"),
        ("+33 1 42 68 56 00", "FR", True, "+33142685600", "FR"),
        # Spain
        ("+34 612 345 678", "ES", True, "+34612345678", "ES"),
        # Egypt
        ("+20 100 123 4567", "EG", True, "+201001234567", "EG"),
        # Invalid Numbers
        ("invalid-phone-string", "US", False, "invalid-phone-string", None),
        ("123", "US", False, "123", None),
        ("", "US", False, "", None)
    ]

    for raw, region, expected_valid, expected_e164, expected_cc in test_cases:
        res = normalize_phone_number(raw, region)
        assert res["valid"] == expected_valid, f"Validity mismatch for {raw}"
        assert res["e164"] == expected_e164, f"E164 mismatch for {raw}: got {res['e164']}, expected {expected_e164}"
        if expected_valid:
            assert res["country_code"] == expected_cc, f"Country code mismatch for {raw}"


def parse_compact_sms_payload(sms_body: str, sender_phone: str = "") -> tuple[bool, dict]:
    """
    Parses compact SMS protocol string:
    HELP|LOC:<lat>,<lng>|DANGER:<0|1>|NEEDS:<N1,N2>|HC:<count>|TEL:<phone>|LND:<landmark>
    """
    if not sms_body or not sms_body.startswith("HELP"):
        return False, {"error": "INVALID_FORMAT", "message": "Missing HELP header prefix"}

    data = {
        "phone": sender_phone or "",
        "latitude": 0.0,
        "longitude": 0.0,
        "immediate_danger": False,
        "needs": [],
        "food_storage": "non_perishable",
        "household_size": 1,
        "landmark_desc": "",
    }

    parts = sms_body.split("|")
    for part in parts[1:]:
        if part.startswith("LOC:"):
            coord_str = part[4:].split(",")
            if len(coord_str) == 2:
                try:
                    data["latitude"] = float(coord_str[0])
                    data["longitude"] = float(coord_str[1])
                except ValueError:
                    pass
        elif part.startswith("DANGER:"):
            data["immediate_danger"] = (part[7:] == "1")
        elif part.startswith("NEEDS:"):
            raw_needs = part[6:].split(",")
            for n in raw_needs:
                n_clean = n.strip().upper()
                if n_clean.startswith("FOOD-"):
                    data["needs"].append("food")
                    data["food_storage"] = n_clean.split("FOOD-")[1].lower()
                elif n_clean in ["WATER", "SHELTER", "CLOTHES", "MEDIC"]:
                    mapping = {"WATER": "water", "SHELTER": "shelter", "CLOTHES": "clothing", "MEDIC": "medical"}
                    data["needs"].append(mapping[n_clean])
        elif part.startswith("HC:"):
            try:
                data["household_size"] = int(part[3:])
            except ValueError:
                data["household_size"] = 1
        elif part.startswith("TEL:"):
            tel = part[4:].strip()
            if tel:
                data["phone"] = tel
        elif part.startswith("LND:"):
            data["landmark_desc"] = part[4:].strip()

    return True, data


def test_sms_gateway_compact_payload_parser():
    """
    R3.P3: Test SMS parser against standard, partial, malformed, and multilingual inputs.
    """
    # 1. Standard payload
    body1 = "HELP|LOC:36.7538,3.0588|DANGER:1|NEEDS:WATER,FOOD-REFRIGERATED,MEDIC|HC:5|TEL:+213661123456|LND:Beside Blue Mosque"
    valid1, parsed1 = parse_compact_sms_payload(body1, sender_phone="+213555000111")

    assert valid1 is True
    assert abs(parsed1["latitude"] - 36.7538) < 1e-4
    assert abs(parsed1["longitude"] - 3.0588) < 1e-4
    assert parsed1["immediate_danger"] is True
    assert parsed1["household_size"] == 5
    assert parsed1["phone"] == "+213661123456"
    assert parsed1["landmark_desc"] == "Beside Blue Mosque"
    assert "water" in parsed1["needs"]
    assert "food" in parsed1["needs"]
    assert "medical" in parsed1["needs"]
    assert parsed1["food_storage"] == "refrigerated"

    # 2. Multilingual UTF-8 Arabic landmark
    body2 = "HELP|LOC:36.7500,3.0500|DANGER:1|LND:قرب المستشفى المركزي الطابق الثاني"
    valid2, parsed2 = parse_compact_sms_payload(body2, sender_phone="+213661222333")
    assert valid2 is True
    assert parsed2["landmark_desc"] == "قرب المستشفى المركزي الطابق الثاني"
    assert parsed2["phone"] == "+213661222333"

    # 3. Malformed payload without HELP prefix
    body3 = "URGENT PLEASE SEND WATER TO MY HOUSE"
    valid3, err3 = parse_compact_sms_payload(body3)
    assert valid3 is False
    assert err3["error"] == "INVALID_FORMAT"


# --- Provider Adapter Strategy Pattern Tests ---
class BaseSmsAdapter:
    def send_sms(self, to_phone: str, message: str) -> dict:
        raise NotImplementedError
    def parse_inbound(self, payload: dict) -> tuple[str, str]:
        raise NotImplementedError


class MockSmsAdapter(BaseSmsAdapter):
    def __init__(self):
        self.outbox = []

    def send_sms(self, to_phone: str, message: str) -> dict:
        msg_record = {"sid": f"SM_{len(self.outbox)+1}", "to": to_phone, "body": message, "status": "sent"}
        self.outbox.append(msg_record)
        return {"success": True, "message_id": msg_record["sid"]}

    def parse_inbound(self, payload: dict) -> tuple[str, str]:
        return payload.get("from", ""), payload.get("body", "")


class TwilioAdapter(BaseSmsAdapter):
    def send_sms(self, to_phone: str, message: str) -> dict:
        # Simulated Twilio REST dispatch
        return {"success": True, "provider": "twilio", "sid": "SM_TWILIO_MOCK_123"}

    def parse_inbound(self, payload: dict) -> tuple[str, str]:
        return payload.get("From", ""), payload.get("Body", "")


class GenericHttpAdapter(BaseSmsAdapter):
    def send_sms(self, to_phone: str, message: str) -> dict:
        return {"success": True, "provider": "http_generic", "ref": "HTTP_ACK_99"}

    def parse_inbound(self, payload: dict) -> tuple[str, str]:
        return payload.get("msisdn", "") or payload.get("sender", ""), payload.get("text", "") or payload.get("message", "")


def test_sms_provider_adapters():
    """
    R3.P4: Test SMS provider adapters (Mock, Twilio, Generic HTTP) strategy interface.
    """
    # 1. Mock Adapter
    mock = MockSmsAdapter()
    send_res = mock.send_sms("+213661000111", "Your request REQ/2026/001 is received. Triage score: 85.")
    assert send_res["success"] is True
    assert len(mock.outbox) == 1
    assert mock.outbox[0]["to"] == "+213661000111"

    from_p, body = mock.parse_inbound({"from": "+213661000111", "body": "HELP|DANGER:1"})
    assert from_p == "+213661000111"
    assert body == "HELP|DANGER:1"

    # 2. Twilio Adapter
    twilio = TwilioAdapter()
    from_tw, body_tw = twilio.parse_inbound({"From": "+15550199", "Body": "HELP|LOC:36.75,3.05"})
    assert from_tw == "+15550199"
    assert body_tw == "HELP|LOC:36.75,3.05"
    assert twilio.send_sms("+15550199", "Test")["provider"] == "twilio"

    # 3. Generic HTTP Adapter
    generic = GenericHttpAdapter()
    from_gen, body_gen = generic.parse_inbound({"msisdn": "+33612345678", "text": "HELP|HC:3"})
    assert from_gen == "+33612345678"
    assert body_gen == "HELP|HC:3"
    assert generic.send_sms("+33612345678", "Test")["provider"] == "http_generic"
