# -*- coding: utf-8 -*-
"""
Multi-Country International Phone Number Normalizer & Compact SMS Grammar Parser.
Supports E.164 standardization via phonenumbers and robust HELP|LOC: grammar extraction.
"""

import re
import logging
from typing import Dict, Any, Optional, Tuple, List

_logger = logging.getLogger(__name__)

try:
    import phonenumbers
    from phonenumbers import PhoneNumberFormat, NumberParseException
    PHONENUMBERS_AVAILABLE = True
except ImportError:
    PHONENUMBERS_AVAILABLE = False
    _logger.warning("phonenumbers library not available, fallback heuristic parser activated.")


class PhoneNumberNormalizer:
    """
    Standardizes international phone numbers into E.164 format (+[country code][subscriber number]).
    """
    DEFAULT_REGION = "US"

    @classmethod
    def normalize(cls, raw_phone: str, default_region: str = "US") -> Dict[str, Any]:
        """
        Parses and validates phone number.
        Returns: { 'valid': bool, 'e164': str, 'country_code': str, 'national': str, 'raw': str }
        """
        if not raw_phone:
            return {"valid": False, "e164": "", "country_code": None, "national": "", "raw": ""}

        cleaned = raw_phone.strip()

        if PHONENUMBERS_AVAILABLE:
            try:
                # If number doesn't start with +, use default region
                region = default_region if not cleaned.startswith("+") else None
                parsed = phonenumbers.parse(cleaned, region)
                if phonenumbers.is_valid_number(parsed) or phonenumbers.is_possible_number(parsed):
                    return {
                        "valid": True,
                        "e164": phonenumbers.format_number(parsed, PhoneNumberFormat.E164),
                        "country_code": phonenumbers.region_code_for_number(parsed) or default_region,
                        "national": phonenumbers.format_number(parsed, PhoneNumberFormat.NATIONAL),
                        "raw": cleaned
                    }
                else:
                    e164_candidate = phonenumbers.format_number(parsed, PhoneNumberFormat.E164)
                    return {
                        "valid": False,
                        "e164": e164_candidate or cleaned,
                        "country_code": phonenumbers.region_code_for_number(parsed) or default_region,
                        "national": cleaned,
                        "raw": cleaned
                    }
            except NumberParseException:
                pass

        # Fallback heuristic normalization
        digits_only = re.sub(r'[^\d+]', '', cleaned)
        if digits_only.startswith("+"):
            return {"valid": len(digits_only) >= 8, "e164": digits_only, "country_code": None, "national": digits_only, "raw": cleaned}
        elif len(digits_only) == 10 and default_region == "US":
            return {"valid": True, "e164": f"+1{digits_only}", "country_code": "US", "national": digits_only, "raw": cleaned}
        elif len(digits_only) >= 7:
            return {"valid": False, "e164": f"+{digits_only}", "country_code": None, "national": digits_only, "raw": cleaned}

        return {"valid": False, "e164": cleaned, "country_code": None, "national": cleaned, "raw": cleaned}

    @classmethod
    def format_e164(cls, raw_phone: str, default_region: str = "US") -> str:
        res = cls.normalize(raw_phone, default_region)
        return res["e164"] if res["e164"] else raw_phone


class SmsPayloadParser:
    """
    Parses compact SMS protocol strings designed for zero-data disaster fallback.
    Grammar Specification:
    HELP|LOC:<lat>,<lng>|DANGER:<1|0>|NEEDS:<item1>,<item2>|HC:<headcount>|TEL:<callback>|LND:<landmark>
    """

    @classmethod
    def parse(cls, sms_body: str, sender_phone: str = "", default_region: str = "US") -> Dict[str, Any]:
        """
        Parses compact SMS payload string into structured disaster request dictionary.
        """
        if not sms_body or "HELP" not in sms_body.upper():
            return {
                "valid": False,
                "error": "INVALID_FORMAT: Missing mandatory HELP start delimiter.",
                "raw_body": sms_body
            }

        # Normalize delimiter and split parts
        cleaned_body = sms_body.strip()
        parts = [p.strip() for p in cleaned_body.split("|") if p.strip()]

        lat: float = 0.0
        lng: float = 0.0
        has_coordinates = False
        immediate_danger = False
        headcount = 1
        callback_phone = ""
        landmark = ""
        food_storage = "non_perishable"
        needs_dict = {
            "water": False,
            "food": False,
            "shelter": False,
            "clothing": False,
            "medical": False,
            "search_rescue": False
        }
        vulnerable_list: List[str] = []

        for part in parts:
            part_upper = part.upper()

            if part_upper == "HELP":
                continue
            elif part_upper.startswith("LOC:"):
                coord_str = part[4:].strip()
                coord_match = re.match(r'^\s*([-+]?\d*\.?\d+)\s*,\s*([-+]?\d*\.?\d+)\s*$', coord_str)
                if coord_match:
                    try:
                        lat_val = float(coord_match.group(1))
                        lng_val = float(coord_match.group(2))
                        if -90.0 <= lat_val <= 90.0 and -180.0 <= lng_val <= 180.0:
                            lat = lat_val
                            lng = lng_val
                            has_coordinates = True
                    except ValueError:
                        pass
            elif part_upper.startswith("DANGER:") or part_upper.startswith("LIFE:"):
                val = part.split(":", 1)[1].strip()
                immediate_danger = val in ["1", "true", "TRUE", "yes", "YES", "Y"]
            elif part_upper.startswith("HC:") or part_upper.startswith("HEADCOUNT:"):
                val = part.split(":", 1)[1].strip()
                try:
                    headcount = max(1, int(val))
                except ValueError:
                    headcount = 1
            elif part_upper.startswith("TEL:") or part_upper.startswith("PHONE:"):
                callback_phone = part.split(":", 1)[1].strip()
            elif part_upper.startswith("LND:") or part_upper.startswith("LANDMARK:"):
                landmark = part.split(":", 1)[1].strip()
            elif part_upper.startswith("VULN:") or part_upper.startswith("VULNERABLE:"):
                vuln_tokens = [v.strip().lower() for v in part.split(":", 1)[1].split(",")]
                for v in vuln_tokens:
                    if "eld" in v: vulnerable_list.append("elderly")
                    if "inf" in v or "child" in v or "baby" in v: vulnerable_list.append("infants")
                    if "preg" in v: vulnerable_list.append("pregnant")
                    if "dis" in v or "wheel" in v or "blind" in v: vulnerable_list.append("disabled")
            elif part_upper.startswith("NEEDS:") or part_upper.startswith("NEED:"):
                items = [item.strip().upper() for item in part.split(":", 1)[1].split(",")]
                for item in items:
                    if "WATER" in item:
                        needs_dict["water"] = True
                    if "FOOD" in item:
                        needs_dict["food"] = True
                        if "REFRIGERATED" in item or "COLD" in item:
                            food_storage = "refrigerated"
                        elif "DAILY" in item or "FRESH" in item:
                            food_storage = "daily"
                    if "SHELTER" in item or "TENT" in item or "BLANKET" in item:
                        needs_dict["shelter"] = True
                    if "CLOTH" in item:
                        needs_dict["clothing"] = True
                    if "MEDIC" in item or "FIRSTAID" in item or "DOCTOR" in item:
                        needs_dict["medical"] = True
                    if "RESCUE" in item or "BOAT" in item or "EXTRACT" in item:
                        needs_dict["search_rescue"] = True
                        immediate_danger = True

        raw_phone = callback_phone or sender_phone or "SMS-UNKNOWN"
        normalized_phone_info = PhoneNumberNormalizer.normalize(raw_phone, default_region)
        final_phone = normalized_phone_info["e164"] if normalized_phone_info["valid"] else raw_phone

        if not has_coordinates and not landmark:
            landmark = "[SMS Ingestion: Location Coordinates Missing]"

        return {
            "valid": True,
            "phone": final_phone,
            "phone_normalized": normalized_phone_info,
            "location": {
                "lat": lat,
                "lng": lng,
                "has_coordinates": has_coordinates
            },
            "immediateDanger": immediate_danger,
            "householdSize": headcount,
            "landmark": landmark,
            "vulnerable": list(set(vulnerable_list)),
            "needs": needs_dict,
            "foodStorage": food_storage,
            "raw_body": sms_body
        }
