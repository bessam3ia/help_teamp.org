# -*- coding: utf-8 -*-
"""
Unit Tests for Compact SMS Payload Parser.
Protocol: HELP|LOC:<lat>,<lng>|DANGER:<1|0>|NEEDS:<item1>,<item2>|HC:<headcount>|TEL:<callback>|LND:<landmark>
"""

import sys
import os
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "sms-gateway")))
from parser import SmsPayloadParser


def test_parse_full_sms_payload():
    sms = "HELP|LOC:36.7538,3.0588|DANGER:1|NEEDS:WATER,FOOD-REFRIGERATED,MEDIC|HC:4|TEL:+15550199|LND:Near Central Hospital Gate"
    parsed = SmsPayloadParser.parse(sms, sender_phone="+15550199")

    assert parsed["valid"] is True
    assert pytest.approx(parsed["location"]["lat"], abs=1e-4) == 36.7538
    assert pytest.approx(parsed["location"]["lng"], abs=1e-4) == 3.0588
    assert parsed["location"]["has_coordinates"] is True
    assert parsed["immediateDanger"] is True
    assert parsed["householdSize"] == 4
    assert parsed["phone"] == "+15550199"
    assert parsed["landmark"] == "Near Central Hospital Gate"
    assert parsed["needs"]["water"] is True
    assert parsed["needs"]["food"] is True
    assert parsed["needs"]["medical"] is True
    assert parsed["foodStorage"] == "refrigerated"


def test_parse_sms_with_arabic_unicode_landmark():
    sms = "HELP|LOC:36.75,3.05|DANGER:1|HC:2|LND:قرب المستشفى المركزي ومحطة القطار"
    parsed = SmsPayloadParser.parse(sms, sender_phone="+213661123456", default_region="DZ")

    assert parsed["valid"] is True
    assert parsed["immediateDanger"] is True
    assert parsed["householdSize"] == 2
    assert "المستشفى المركزي" in parsed["landmark"]
    assert parsed["phone"] == "+213661123456"


def test_parse_sms_missing_coordinates():
    sms = "HELP|DANGER:1|HC:3|LND:Roof of building on Main St flooded"
    parsed = SmsPayloadParser.parse(sms, sender_phone="+15551234")

    assert parsed["valid"] is True
    assert parsed["location"]["has_coordinates"] is False
    assert parsed["immediateDanger"] is True
    assert parsed["householdSize"] == 3
    assert "Roof of building" in parsed["landmark"]


def test_parse_sms_vulnerability_flags():
    sms = "HELP|LOC:48.85,2.35|VULN:elderly,infants,pregnant,disabled|HC:5"
    parsed = SmsPayloadParser.parse(sms, sender_phone="+33612345678")

    assert parsed["valid"] is True
    assert "elderly" in parsed["vulnerable"]
    assert "infants" in parsed["vulnerable"]
    assert "pregnant" in parsed["vulnerable"]
    assert "disabled" in parsed["vulnerable"]
    assert parsed["householdSize"] == 5


def test_parse_invalid_format_missing_help():
    sms = "Hello can you please send water to my house?"
    parsed = SmsPayloadParser.parse(sms, sender_phone="+15551234")

    assert parsed["valid"] is False
    assert "INVALID_FORMAT" in parsed["error"]
