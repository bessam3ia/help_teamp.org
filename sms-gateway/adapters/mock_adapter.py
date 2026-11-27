# -*- coding: utf-8 -*-
"""
Mock In-Memory SMS Carrier Adapter for Testing and Verification Suites.
Records all sent/received messages, delivery status receipts, and transmission histories.
"""

import uuid
from typing import Dict, Any, List, Optional

try:
    from .base_adapter import BaseSmsAdapter
except (ImportError, ValueError):
    from base_adapter import BaseSmsAdapter

class MockSmsAdapter(BaseSmsAdapter):
    """
    In-memory SMS carrier simulator for unit and integration testing.
    """
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.sent_messages: List[Dict[str, Any]] = []
        self.received_messages: List[Dict[str, Any]] = []
        self.should_fail: bool = False
        self.failure_reason: str = "Carrier temporary failure simulation"

    async def send_sms(self, to_phone: str, message: str, **kwargs) -> Dict[str, Any]:
        msg_id = f"MOCK-{uuid.uuid4().hex[:12]}"
        
        if self.should_fail:
            record = {
                "success": False,
                "message_id": msg_id,
                "to": to_phone,
                "body": message,
                "status": "failed",
                "provider": "mock",
                "error": self.failure_reason
            }
            self.sent_messages.append(record)
            return record

        record = {
            "success": True,
            "message_id": msg_id,
            "to": to_phone,
            "body": message,
            "status": "delivered",
            "provider": "mock",
            "error": None
        }
        self.sent_messages.append(record)
        return record

    def parse_inbound_webhook(self, payload: Dict[str, Any], headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        sender = payload.get("from", "") or payload.get("From", "") or payload.get("msisdn", "")
        body = payload.get("body", "") or payload.get("Body", "") or payload.get("text", "")
        msg_id = payload.get("message_id", "") or f"MOCK-{uuid.uuid4().hex[:12]}"
        
        record = {
            "from": sender,
            "body": body,
            "message_id": msg_id,
            "provider": "mock"
        }
        self.received_messages.append(record)
        return record

    def clear(self):
        self.sent_messages.clear()
        self.received_messages.clear()
        self.should_fail = False
