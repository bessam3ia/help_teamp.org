# -*- coding: utf-8 -*-
"""
Unit & Integration Tests for FastAPI Surge Buffer Proxy & Rate Limiter.
"""

import sys
import os
import pytest
import asyncio
from httpx import AsyncClient, ASGITransport

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "surge-proxy")))
from proxy_app import app, rate_limiter, buffer_queue
from buffer_queue import TokenBucketRateLimiter


@pytest.mark.asyncio
async def test_token_bucket_rate_limiter():
    limiter = TokenBucketRateLimiter(rate=10.0, capacity=5.0)

    # 5 requests should pass instantly
    for _ in range(5):
        allowed = await limiter.acquire("test_ip", 1.0)
        assert allowed is True

    # 6th request immediately exceeds capacity
    exceeded = await limiter.acquire("test_ip", 1.0)
    assert exceeded is False

    # Wait 0.2s to replenish 2 tokens
    await asyncio.sleep(0.25)
    allowed_after = await limiter.acquire("test_ip", 1.0)
    assert allowed_after is True


@pytest.mark.asyncio
async def test_surge_buffer_enqueue_and_estimate_score():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {
            "phone": "+15550199283",
            "location": {
                "lat": 36.7538,
                "lng": 3.0588
            },
            "immediateDanger": True,
            "householdSize": 4,
            "vulnerable": ["elderly", "infants"],
            "needs": {
                "water": True,
                "food": True,
                "medical": True
            },
            "foodStorage": "refrigerated",
            "landmark": "Near Central Hospital"
        }

        resp = await client.post("/api/v1/request/submit", json=payload)
        assert resp.status_code == 202
        data = resp.json()
        assert data["success"] is True
        assert data["status"] == "queued"
        assert "tracking_id" in data
        assert data["queue_position"] >= 1
        # Estimated triage: 50 (danger) + 20 (elderly, infants) + 8 (headcount) + 25 (medical 15 + water 10 + food 8 capped at 25) = 100 clamped
        assert data["estimated_triage_score"] == 100

        tracking_id = data["tracking_id"]

        # Check status endpoint
        status_resp = await client.get(f"/api/v1/request/status/{tracking_id}")
        assert status_resp.status_code == 200
        status_data = status_resp.json()
        assert status_data["success"] is True
        assert status_data["status"] == "queued"
        assert "****" in status_data["masked_phone"]


@pytest.mark.asyncio
async def test_validation_error_invalid_coordinates():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {
            "phone": "+15550199283",
            "location": {
                "lat": 150.0,  # Invalid latitude > 90
                "lng": 3.0588
            }
        }
        resp = await client.post("/api/v1/request/submit", json=payload)
        assert resp.status_code == 422


@pytest.mark.asyncio
async def test_health_check_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "HEALTHY"
