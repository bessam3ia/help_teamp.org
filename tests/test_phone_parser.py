# -*- coding: utf-8 -*-
"""
Unit Tests for Multi-Country Phone Parsing and E.164 Normalization.
"""

import sys
import os
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "sms-gateway")))
from parser import PhoneNumberNormalizer


def test_normalize_us_phone():
    res = PhoneNumberNormalizer.normalize("202-555-0199", default_region="US")
    assert res["valid"] is True
    assert res["e164"] == "+12025550199"
    assert res["country_code"] == "US"


def test_normalize_france_phone():
    res = PhoneNumberNormalizer.normalize("+33 6 12 34 56 78")
    assert res["valid"] is True
    assert res["e164"] == "+33612345678"
    assert res["country_code"] == "FR"


def test_normalize_algeria_phone():
    # Algerian mobile: 0661123456 -> +213661123456
    res = PhoneNumberNormalizer.normalize("0661123456", default_region="DZ")
    assert res["valid"] is True
    assert res["e164"] == "+213661123456"
    assert res["country_code"] == "DZ"


def test_normalize_spain_phone():
    res = PhoneNumberNormalizer.normalize("+34 600 00 00 00")
    assert res["valid"] is True
    assert res["e164"] == "+34600000000"
    assert res["country_code"] == "ES"


def test_normalize_egypt_phone():
    res = PhoneNumberNormalizer.normalize("+20 100 123 4567")
    assert res["valid"] is True
    assert res["e164"] == "+201001234567"
    assert res["country_code"] == "EG"


def test_normalize_turkey_phone():
    res = PhoneNumberNormalizer.normalize("+90 532 123 45 67")
    assert res["valid"] is True
    assert res["e164"] == "+905321234567"
    assert res["country_code"] == "TR"


def test_normalize_invalid_phone_fallback():
    res = PhoneNumberNormalizer.normalize("invalid-phone-string")
    assert res["valid"] is False
    assert res["raw"] == "invalid-phone-string"
