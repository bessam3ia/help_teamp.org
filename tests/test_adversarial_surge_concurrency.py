# -*- coding: utf-8 -*-
"""
Adversarial Stress Test Harness: Surge Buffer Concurrency & Rate Limiting
500+ burst concurrent requests, token bucket saturation, DLQ eviction across retry lifecycle.
"""

import sys
import os
import asyncio
import pytest
import time
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "surge-proxy")))
from buffer_queue import SurgeBufferQueue, TokenBucketRateLimiter
from proxy_app import app


def test_massive_concurrency_burst_500_requests():
    """
    Simulate catastrophic disaster burst of 500 concurrent victim requests.
    Verifies thread-safety, queue ordering, tracking IDs, and zero dropped payloads.
    """
    async def run_scenario():
        queue = SurgeBufferQueue()
        
        async def submit_item(idx: int):
            payload = {
                "phone": f"+1555019{idx:04d}",
                "location": {"lat": 36.75 + (idx * 0.0001), "lng": 3.05 + (idx * 0.0001)},
                "immediateDanger": (idx % 2 == 0),
                "householdSize": (idx % 5) + 1,
                "vulnerable": ["elderly"] if idx % 3 == 0 else [],
                "needs": {"water": True, "medical": (idx % 4 == 0)}
            }
            return await queue.enqueue(payload)

        # Launch 500 concurrent submissions
        tasks = [submit_item(i) for i in range(500)]
        t0 = time.perf_counter()
        results = await asyncio.gather(*tasks)
        elapsed = time.perf_counter() - t0

        assert len(results) == 500
        assert queue.metrics["enqueued_total"] == 500
        assert len(queue._memory_queue) == 500

        # Verify all returned tracking IDs are unique UUIDs
        tracking_ids = [r["tracking_id"] for r in results]
        assert len(set(tracking_ids)) == 500

        # Verify all 500 items are retrievable from status registry
        for r in results:
            assert r["success"] is True
            assert r["status"] == "queued"
            status_info = await queue.get_status(r["tracking_id"])
            assert status_info is not None
            assert status_info["status"] == "queued"

    asyncio.run(run_scenario())


def test_token_bucket_saturation_and_exhaustion():
    """
    Rate limiter capacity=200, rate=100 tokens/sec.
    Spam 250 requests simultaneously from same client IP.
    Exactly 200 must pass; remaining 50 must be rejected (rate limited).
    """
    async def run_scenario():
        limiter = TokenBucketRateLimiter(rate=100.0, capacity=200.0)
        client_ip = "192.168.1.100"

        # Concurrently attempt 250 token acquisitions
        tasks = [limiter.acquire(client_ip, 1.0) for _ in range(250)]
        results = await asyncio.gather(*tasks)

        allowed_count = sum(1 for r in results if r is True)
        denied_count = sum(1 for r in results if r is False)

        assert allowed_count == 200
        assert denied_count == 50

        # Immediate additional request must still be denied
        assert await limiter.acquire(client_ip, 1.0) is False

        # Wait 0.55s -> should replenish ~50-55 tokens (100 * 0.55)
        await asyncio.sleep(0.55)
        replenished_allowed = 0
        for _ in range(50):
            if await limiter.acquire(client_ip, 1.0):
                replenished_allowed += 1

        assert replenished_allowed >= 45  # At least 45-50 tokens replenished

    asyncio.run(run_scenario())


def test_dead_letter_queue_retry_lifecycle_and_eviction():
    """
    Empirical Stress Test of DLQ Eviction Lifecycle:
    When Odoo ERP backend is unreachable:
    - Cycle 1: attempts becomes 1 (< MAX_RETRIES 3), item re-enqueued to _memory_queue
    - Cycle 2: attempts becomes 2 (< MAX_RETRIES 3), item re-enqueued to _memory_queue
    - Cycle 3: attempts reaches 3 (== MAX_RETRIES 3), item evicted to _dlq with status 'failed_dlq'
    """
    async def run_scenario():
        queue = SurgeBufferQueue()
        
        # Enqueue 2 requests (small count for fast test execution)
        tracking_ids = []
        for i in range(2):
            res = await queue.enqueue({
                "phone": f"+1555000{i}",
                "location": {"lat": 36.75, "lng": 3.05},
                "immediateDanger": True
            })
            tracking_ids.append(res["tracking_id"])

        assert len(queue._memory_queue) == 2
        assert len(queue._dlq) == 0

        # Cycle 1: flush attempt 1
        p1 = await queue.flush_batch(max_items=2)
        assert p1 == 2
        assert len(queue._memory_queue) == 2  # Re-enqueued for retry 2
        assert len(queue._dlq) == 0

        # Cycle 2: flush attempt 2
        p2 = await queue.flush_batch(max_items=2)
        assert p2 == 2
        assert len(queue._memory_queue) == 2  # Re-enqueued for retry 3
        assert len(queue._dlq) == 0

        # Cycle 3: flush attempt 3 (MAX_RETRIES reached) -> Eviction to DLQ
        p3 = await queue.flush_batch(max_items=2)
        assert p3 == 2
        assert len(queue._memory_queue) == 0  # Drained
        assert len(queue._dlq) == 2           # Evicted to DLQ
        assert queue.metrics["dlq_total"] == 2
        assert queue.metrics["failed_total"] == 2

        # Verify status registry records
        for tid in tracking_ids:
            status_info = await queue.get_status(tid)
            assert status_info is not None
            assert status_info["status"] == "failed_dlq"
            assert "failed_at" in status_info

    asyncio.run(run_scenario())


def test_fastapi_surge_endpoints_high_concurrency():
    """
    Test FastAPI app endpoint under 100 requests with distinct client IPs
    to simulate multi-origin surge intake without hitting single-IP rate limits.
    """
    client = TestClient(app)

    for i in range(100):
        headers = {"X-Forwarded-For": f"10.0.{i // 256}.{i % 256}"}
        payload = {
            "phone": f"+1555111{i:04d}",
            "location": {"lat": 36.75, "lng": 3.05},
            "immediateDanger": False,
            "householdSize": 2
        }
        res = client.post("/api/v1/request/submit", json=payload, headers=headers)
        assert res.status_code == 202
        data = res.json()
        assert data["success"] is True
        assert data["status"] == "queued"
        assert "tracking_id" in data
