# -*- coding: utf-8 -*-
"""
Central SMS Gateway Service for Global Help Network.
Coordinates multi-adapter routing, inbound parser normalization, and automated outbound transactional notifications.
"""

import logging
from typing import Dict, Any, Optional, List
import httpx

try:
    from .parser import PhoneNumberNormalizer, SmsPayloadParser
    from .adapters import BaseSmsAdapter, MockSmsAdapter, TwilioAdapter, SMPPAdapter, GenericHttpAdapter
except (ImportError, ValueError):
    from parser import PhoneNumberNormalizer, SmsPayloadParser
    from adapters import BaseSmsAdapter, MockSmsAdapter, TwilioAdapter, SMPPAdapter, GenericHttpAdapter

_logger = logging.getLogger(__name__)

class SmsGatewayService:
    """
    Central SMS Gateway coordinating inbound telecom ingestion and outbound emergency notifications.
    """
    def __init__(self, primary_adapter: Optional[BaseSmsAdapter] = None, fallback_adapter: Optional[BaseSmsAdapter] = None):
        self.adapters: Dict[str, BaseSmsAdapter] = {
            "mock": MockSmsAdapter(),
            "twilio": TwilioAdapter(),
            "smpp": SMPPAdapter(),
            "generic_http": GenericHttpAdapter()
        }
        self.primary_adapter = primary_adapter or self.adapters["mock"]
        self.fallback_adapter = fallback_adapter or self.adapters["generic_http"]
        self.dispatch_log: List[Dict[str, Any]] = []

    def register_adapter(self, name: str, adapter: BaseSmsAdapter):
        self.adapters[name] = adapter

    def set_primary_adapter(self, adapter_or_name):
        if isinstance(adapter_or_name, str):
            self.primary_adapter = self.adapters[adapter_or_name]
        else:
            self.primary_adapter = adapter_or_name

    async def handle_inbound_webhook(
        self,
        payload: Dict[str, Any],
        provider_name: str = "mock",
        headers: Optional[Dict[str, str]] = None,
        forward_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Ingests telecom webhook, standardizes payload, parses compact SMS grammar,
        and optionally triggers auto-confirmation SMS.
        """
        adapter = self.adapters.get(provider_name, self.primary_adapter)
        parsed_inbound = adapter.parse_inbound_webhook(payload, headers)
        
        sender_phone = parsed_inbound.get("from", "")
        sms_body = parsed_inbound.get("body", "")

        # Parse compact disaster grammar
        parsed_request = SmsPayloadParser.parse(sms_body, sender_phone=sender_phone)
        
        if not parsed_request.get("valid"):
            return {
                "success": False,
                "error": parsed_request.get("error", "Invalid SMS format"),
                "raw_inbound": parsed_inbound
            }

        # If forwarding URL (e.g. Odoo or Surge Proxy) is provided, post payload
        backend_response = None
        if forward_url:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(forward_url, json=parsed_request)
                    if resp.status_code in [200, 201, 202]:
                        backend_response = resp.json()
            except Exception as e:
                _logger.warning("Error forwarding parsed SMS to backend: %s", e)

        # Trigger Outbound Transactional Confirmation SMS
        victim_phone = parsed_request["phone"]
        ref_code = backend_response.get("reference") if backend_response else "REQ-PENDING"
        ack_message = (
            f"Global Help Network: Emergency assistance request received! "
            f"Ref: {ref_code}. Relief coordinators and field responders have been alerted."
        )
        send_result = await self.send_sms(victim_phone, ack_message)

        return {
            "success": True,
            "parsed_request": parsed_request,
            "backend_response": backend_response,
            "outbound_ack": send_result
        }

    async def send_sms(self, to_phone: str, message: str, provider_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Sends outbound SMS with automatic fallback to secondary provider on carrier rejection.
        """
        normalized = PhoneNumberNormalizer.normalize(to_phone)
        target_phone = normalized["e164"] if normalized["valid"] else to_phone

        adapter = self.adapters.get(provider_name, self.primary_adapter) if provider_name else self.primary_adapter

        result = await adapter.send_sms(target_phone, message)
        
        # Fallback handling
        if not result.get("success") and self.fallback_adapter and self.fallback_adapter != adapter:
            _logger.warning("Primary SMS adapter failed (%s), switching to fallback...", result.get("error"))
            result = await self.fallback_adapter.send_sms(target_phone, message)
            result["fallback_used"] = True

        self.dispatch_log.append({
            "to": target_phone,
            "message": message,
            "result": result
        })
        return result

    async def send_responder_en_route_alert(self, victim_phone: str, responder_name: str, eta_minutes: int = 15) -> Dict[str, Any]:
        msg = f"Global Help Network: Field responder {responder_name} is EN ROUTE to your location. Estimated arrival in ~{eta_minutes} mins."
        return await self.send_sms(victim_phone, msg)

    async def send_resolution_notice(self, victim_phone: str, reference: str) -> Dict[str, Any]:
        msg = f"Global Help Network: Emergency case {reference} has been marked RESOLVED. Stay safe."
        return await self.send_sms(victim_phone, msg)
