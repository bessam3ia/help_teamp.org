# -*- coding: utf-8 -*-
"""
Generic HTTP / JSON REST Webhook Adapter for Regional Telecoms
(e.g., Infobip, Orange, Africa's Talking, Sinch).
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

class GenericHttpAdapter(BaseSmsAdapter):
    """
    Configurable HTTP POST Webhook adapter for local and regional carriers.
    """
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.endpoint_url = self.config.get("endpoint_url", "http://carrier-gateway.local/api/send")
        self.api_key = self.config.get("api_key", "MOCK_HTTP_KEY")
        self.sender_name = self.config.get("sender_name", "GlobalHelp")

    async def send_sms(self, to_phone: str, message: str, **kwargs) -> Dict[str, Any]:
        msg_id = f"HTTP-{uuid.uuid4().hex[:16]}"
        _logger.info("[GenericHttpAdapter] POST %s -> To=%s, Text='%s'", self.endpoint_url, to_phone, message[:30])

        if not self.api_key.startswith("MOCK"):
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(
                        self.endpoint_url,
                        headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                        json={"recipient": to_phone, "message": message, "sender": self.sender_name}
                    )
                    if resp.status_code in [200, 201, 202]:
                        return {"success": True, "message_id": msg_id, "status": "sent", "error": None}
                    else:
                        return {"success": False, "message_id": msg_id, "status": "failed", "error": resp.text}
            except Exception as e:
                return {"success": False, "message_id": msg_id, "status": "failed", "error": str(e)}

        return {
            "success": True,
            "message_id": msg_id,
            "status": "sent",
            "provider": "generic_http",
            "error": None
        }

    def parse_inbound_webhook(self, payload: Dict[str, Any], headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        sender = payload.get("from", "") or payload.get("sender", "") or payload.get("msisdn", "")
        body = payload.get("text", "") or payload.get("message", "") or payload.get("body", "")
        msg_id = payload.get("id", "") or payload.get("message_id", "") or f"HTTP-{uuid.uuid4().hex[:12]}"
        return {
            "from": sender,
            "body": body,
            "message_id": msg_id,
            "provider": "generic_http"
        }
