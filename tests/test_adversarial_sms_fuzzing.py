# -*- coding: utf-8 -*-
"""
Adversarial Stress Test Harness: SMS Ingestion Fuzzing & Mutation Oracle
Truncated strings, extra delimiters, corrupt floats, malicious injections, 22+ international phone formats.
"""

import sys
import os
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "sms-gateway")))
from parser import SmsPayloadParser, PhoneNumberNormalizer


# ============================================================================
# 1. TRUNCATED STRINGS & CORRUPT PREFIXES
# ============================================================================

@pytest.mark.parametrize("fuzzed_input", [
    "HELP",
    "HELP|",
    "HELP||",
    "HELP|LOC:",
    "HELP|LOC:36.75",
    "HELP|DANGER:",
    "HELP|HC:",
    "HELP|HC:-5",
    "HELP|HC:abc",
    "HELP|NEEDS:",
    "HELP|NEEDS:,",
    "HELP|VULN:",
    "HELP|TEL:",
    "HELP|LND:",
    "  help  ",
    "HELP|LOC:0,0|",
    "HELP|UNKNOWN_TAG:VALUE|ANOTHER:123"
])
def test_sms_truncated_and_partial_payloads(fuzzed_input):
    """
    Parser must handle any truncated, trailing-delimiter, or empty-field payload
    without crashing or raising unhandled exceptions.
    """
    res = SmsPayloadParser.parse(fuzzed_input, sender_phone="+15550100")
    assert isinstance(res, dict)
    assert res["valid"] is True
    assert "location" in res
    assert "needs" in res
    assert "householdSize" in res
    assert res["householdSize"] >= 1


@pytest.mark.parametrize("invalid_input", [
    "",
    "   ",
    "We are trapped in the house",
    "123456789",
    "HELLO WORLD",
    None
])
def test_sms_missing_mandatory_help_delimiter(invalid_input):
    """
    Inputs missing 'HELP' keyword must be safely rejected with INVALID_FORMAT error.
    """
    res = SmsPayloadParser.parse(invalid_input, sender_phone="+15550100")
    assert res["valid"] is False
    assert "INVALID_FORMAT" in res.get("error", "")


def test_sms_natural_language_help_fallback():
    """
    Inputs containing the word 'HELP' in free text without standard pipe syntax
    should be accepted with default missing coordinate landmark.
    """
    res = SmsPayloadParser.parse("SOS PLEASE HELP US", sender_phone="+15550100")
    assert res["valid"] is True
    assert res["location"]["has_coordinates"] is False
    assert res["phone"] == "+15550100"
    assert "Location Coordinates Missing" in res["landmark"]


# ============================================================================
# 2. MALFORMED DELIMITERS & NOISE
# ============================================================================

def test_sms_multiple_consecutive_delimiters():
    raw = "|||HELP||||LOC:36.7538,3.0588||||DANGER:1||||NEEDS:WATER,MEDIC||||HC:3||||"
    res = SmsPayloadParser.parse(raw, sender_phone="+15550100")
    
    assert res["valid"] is True
    assert res["location"]["has_coordinates"] is True
    assert pytest.approx(res["location"]["lat"], abs=1e-4) == 36.7538
    assert pytest.approx(res["location"]["lng"], abs=1e-4) == 3.0588
    assert res["immediateDanger"] is True
    assert res["householdSize"] == 3
    assert res["needs"]["water"] is True
    assert res["needs"]["medical"] is True


# ============================================================================
# 3. CORRUPT FLOATS & OUT-OF-BOUND COORDINATES
# ============================================================================

@pytest.mark.parametrize("corrupt_loc", [
    "LOC:abc,def",
    "LOC:36.75,",
    "LOC:,3.05",
    "LOC:NaN,3.05",
    "LOC:36.75,Inf",
    "LOC:91.0,0.0",        # Lat > 90
    "LOC:-91.0,0.0",       # Lat < -90
    "LOC:0.0,181.0",       # Lng > 180
    "LOC:0.0,-181.0",      # Lng < -180
    "LOC:36.75.88,3.05.99",
    "LOC:1e9,1e9",
    "LOC:null,null"
])
def test_sms_corrupt_coordinates_graceful_fallback(corrupt_loc):
    raw = f"HELP|{corrupt_loc}|DANGER:1|LND:Landmark near bridge"
    res = SmsPayloadParser.parse(raw, sender_phone="+15550100")

    assert res["valid"] is True
    assert res["location"]["has_coordinates"] is False
    assert res["location"]["lat"] == 0.0
    assert res["location"]["lng"] == 0.0
    assert res["landmark"] == "Landmark near bridge"


# ============================================================================
# 4. MALICIOUS INJECTION STRINGS & CONTROL CHARACTERS
# ============================================================================

@pytest.mark.parametrize("malicious_string", [
    "'; DROP TABLE disaster_request; SELECT * FROM res_users; --",
    "' OR '1'='1",
    "<script>alert(document.cookie)</script><img src=x onerror=alert(1)>",
    "{{ 7 * 7 }} ${7*7} <% 7*7 %>",
    "%s%s%s%n%x%d",
    "../../../../../../etc/passwd",
    r"..\..\..\..\Windows\System32\cmd.exe",
    "Victim\x00NullByte\r\nCRLF\tTab",
    "A" * 5000  # Large buffer stress
])
def test_sms_malicious_string_sanitization(malicious_string):
    raw = f"HELP|LOC:36.75,3.05|LND:{malicious_string}"
    res = SmsPayloadParser.parse(raw, sender_phone="+15550100")

    assert res["valid"] is True
    assert res["location"]["has_coordinates"] is True
    assert isinstance(res["landmark"], str)
    # The landmark should preserve content safely as text without code execution
    assert len(res["landmark"]) > 0


# ============================================================================
# 5. EXOTIC E.164 PHONE NUMBER NORMALIZATION (22 COUNTRIES)
# ============================================================================

@pytest.mark.parametrize("country, raw_phone, default_region, expected_e164", [
    ("United States", "+1 (202) 555-0199", "US", "+12025550199"),
    ("United States (National)", "2025550199", "US", "+12025550199"),
    ("United Kingdom", "+44 7911 123456", "GB", "+447911123456"),
    ("United Kingdom (National)", "07911 123456", "GB", "+447911123456"),
    ("France", "+33 6 12 34 56 78", "FR", "+33612345678"),
    ("France (National)", "06 12 34 56 78", "FR", "+33612345678"),
    ("Algeria", "+213 661 12 34 56", "DZ", "+213661123456"),
    ("Algeria (National)", "0661123456", "DZ", "+213661123456"),
    ("Egypt", "+20 100 123 4567", "EG", "+201001234567"),
    ("Germany", "+49 151 12345678", "DE", "+4915112345678"),
    ("Japan", "+81 90-1234-5678", "JP", "+819012345678"),
    ("India", "+91 98765 43210", "IN", "+919876543210"),
    ("Brazil", "+55 11 91234-5678", "BR", "+5511912345678"),
    ("Australia", "+61 412 345 678", "AU", "+61412345678"),
    ("South Africa", "+27 82 123 4567", "ZA", "+27821234567"),
    ("China", "+86 138 0013 8000", "CN", "+8613800138000"),
    ("Nigeria", "+234 802 123 4567", "NG", "+2348021234567"),
    ("Kenya", "+254 712 345678", "KE", "+254712345678"),
    ("Turkey", "+90 532 123 45 67", "TR", "+905321234567"),
    ("Saudi Arabia", "+966 50 123 4567", "SA", "+966501234567"),
    ("Spain", "+34 612 345 678", "ES", "+34612345678"),
    ("Italy", "+39 347 1234567", "IT", "+393471234567"),
    ("Argentina", "+54 9 11 1234-5678", "AR", "+5491112345678"),
    ("Indonesia", "+62 812-3456-7890", "ID", "+6281234567890"),
    ("Morocco", "+212 661-234567", "MA", "+212661234567"),
])
def test_multi_country_phone_e164_normalization_22_countries(country, raw_phone, default_region, expected_e164):
    norm = PhoneNumberNormalizer.normalize(raw_phone, default_region=default_region)
    assert norm["valid"] is True, f"Failed for {country}: {raw_phone}"
    assert norm["e164"] == expected_e164, f"Mismatch for {country}: got {norm['e164']}, expected {expected_e164}"
