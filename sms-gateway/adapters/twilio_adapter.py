# -*- coding: utf-8 -*-
"""
Twilio REST SMS Carrier Adapter.
"""

import uuid
import logging
from typing import Dict, Any, Optional
import httpx

try:
    from .base_adapter import BaseSmsAdapter
except (ImportError, ValueError):
    from base_adapter import BaseSmsAdapter

_logger = logging.getLogger(__name__)

class TwilioAdapter(BaseSmsAdapter):
    """
    Twilio SMS provider adapter.
    """
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.account_sid = self.config.get("account_sid", "AC_MOCK_ACCOUNT_SID")
        self.auth_token = self.config.get("auth_token", "mock_auth_token")
        self.from_number = self.config.get("from_number", "+15005550006")
        self.api_url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"

    async def send_sms(self, to_phone: str, message: str, **kwargs) -> Dict[str, Any]:
        msg_id = f"SM{uuid.uuid4().hex[:32]}"
        _logger.info("[TwilioAdapter] Sending SMS to %s: '%s' (SID: %s)", to_phone, message[:30], msg_id)
        
        if not self.account_sid.startswith("AC_MOCK"):
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(
                        self.api_url,
                        auth=(self.account_sid, self.auth_token),
                        data={"To": to_phone, "From": self.from_number, "Body": message}
                    )
                    if resp.status_code in [200, 201]:
                        data = resp.json()
                        return {"success": True, "message_id": data.get("sid", msg_id), "status": "sent", "error": None}
                    else:
                        return {"success": False, "message_id": msg_id, "status": "failed", "error": resp.text}
            except Exception as e:
                _logger.error("[TwilioAdapter] Error sending SMS: %s", e)
                return {"success": False, "message_id": msg_id, "status": "failed", "error": str(e)}

        return {
            "success": True,
            "message_id": msg_id,
            "status": "sent",
            "provider": "twilio",
            "error": None
        }

    def parse_inbound_webhook(self, payload: Dict[str, Any], headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        sender = payload.get("From", "") or payload.get("from", "")
        body = payload.get("Body", "") or payload.get("body", "")
        msg_sid = payload.get("MessageSid", "") or payload.get("SmsSid", "") or str(uuid.uuid4())
        return {
            "from": sender,
            "body": body,
            "message_id": msg_sid,
            "provider": "twilio"
        }
