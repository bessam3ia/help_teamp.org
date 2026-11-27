# -*- coding: utf-8 -*-
"""
Unit & Integration Tests for SMS Gateway Service & Carrier Adapters.
"""

import sys
import os
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "sms-gateway")))
from gateway_service import SmsGatewayService
from adapters import MockSmsAdapter, TwilioAdapter, SMPPAdapter, GenericHttpAdapter


@pytest.mark.asyncio
async def test_mock_sms_adapter_send():
    adapter = MockSmsAdapter()
    res = await adapter.send_sms("+15550199", "Test Alert Message")
    assert res["success"] is True
    assert res["status"] == "delivered"
    assert len(adapter.sent_messages) == 1
    assert adapter.sent_messages[0]["body"] == "Test Alert Message"


@pytest.mark.asyncio
async def test_gateway_inbound_webhook_and_auto_ack():
    gateway = SmsGatewayService()
    mock_adapter = MockSmsAdapter()
    gateway.register_adapter("mock", mock_adapter)
    gateway.set_primary_adapter("mock")

    inbound_payload = {
        "from": "+15550199283",
        "body": "HELP|LOC:36.75,3.05|DANGER:1|NEEDS:WATER,MEDIC|HC:3|LND:City Center"
    }

    result = await gateway.handle_inbound_webhook(inbound_payload, provider_name="mock")
    assert result["success"] is True
    assert result["parsed_request"]["immediateDanger"] is True
    assert result["parsed_request"]["householdSize"] == 3
    assert result["outbound_ack"]["success"] is True
    # Verify auto-confirmation SMS was dispatched
    assert len(mock_adapter.sent_messages) == 1
    assert "Emergency assistance request received" in mock_adapter.sent_messages[0]["body"]


@pytest.mark.asyncio
async def test_gateway_fallback_adapter_on_primary_failure():
    primary_mock = MockSmsAdapter()
    primary_mock.should_fail = True  # Simulate primary carrier rejection

    fallback_mock = MockSmsAdapter()

    gateway = SmsGatewayService(primary_adapter=primary_mock, fallback_adapter=fallback_mock)
    
    res = await gateway.send_sms("+15550199283", "High-Priority Notification")
    assert res["success"] is True
    assert res.get("fallback_used") is True
    assert len(fallback_mock.sent_messages) == 1


@pytest.mark.asyncio
async def test_twilio_and_smpp_adapters():
    twilio = TwilioAdapter({"account_sid": "AC_MOCK", "auth_token": "mock"})
    t_res = await twilio.send_sms("+15550199", "Twilio Notification")
    assert t_res["success"] is True
    assert t_res["provider"] == "twilio"

    smpp = SMPPAdapter({"system_id": "DISASTER_911"})
    s_res = await smpp.send_sms("+15550199", "SMPP Notification")
    assert s_res["success"] is True
    assert s_res["provider"] == "smpp_3.4"
