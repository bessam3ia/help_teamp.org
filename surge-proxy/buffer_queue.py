"""
Surge Buffer Queue & Async Worker Engine for Global Help Network
Supports Redis Streams / In-Memory resilient fallback buffer with Dead-Letter-Queue (DLQ).
"""

import os
import json
import time
import uuid
import asyncio
import logging
from collections import deque
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
import httpx

_logger = logging.getLogger(__name__)

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_STREAM_KEY = os.getenv("REDIS_STREAM_KEY", "disaster_stream")
REDIS_DLQ_KEY = os.getenv("REDIS_DLQ_KEY", "disaster_dlq")
ODOO_BACKEND_URL = os.getenv("ODOO_BACKEND_URL", "http://localhost:8069/api/request/submit")
BATCH_SIZE = int(os.getenv("BATCH_SIZE", 50))
FLUSH_INTERVAL_SECONDS = float(os.getenv("FLUSH_INTERVAL_SECONDS", 1.0))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", 3))

class TokenBucketRateLimiter:
    """
    Thread-safe Token Bucket Rate Limiter for DDoS & traffic spike throttling.
    """
    def __init__(self, rate: float = 60.0, capacity: float = 120.0):
        self.rate = rate  # tokens added per second
        self.capacity = capacity  # maximum burst capacity
        self.tokens: Dict[str, float] = {}
        self.last_update: Dict[str, float] = {}
        self._lock = asyncio.Lock()

    async def acquire(self, key: str, tokens_needed: float = 1.0) -> bool:
        async with self._lock:
            now = time.monotonic()
            if key not in self.tokens:
                self.tokens[key] = self.capacity
                self.last_update[key] = now

            # Replenish tokens based on elapsed time
            elapsed = now - self.last_update[key]
            self.tokens[key] = min(self.capacity, self.tokens[key] + elapsed * self.rate)
            self.last_update[key] = now

            if self.tokens[key] >= tokens_needed:
                self.tokens[key] -= tokens_needed
                return True
            return False

class SurgeBufferQueue:
    """
    High-throughput ingestion buffer with Redis stream support and in-memory fallback.
    """
    def __init__(self, redis_client=None):
        self.redis = redis_client
        self._memory_queue = deque()
        self._status_registry: Dict[str, Dict[str, Any]] = {}
        self._dlq = deque()
        self._lock = asyncio.Lock()
        self._running = False
        self._worker_task: Optional[asyncio.Task] = None
        self.metrics = {
            "enqueued_total": 0,
            "flushed_total": 0,
            "failed_total": 0,
            "dlq_total": 0,
            "redis_active": False,
        }

    def _estimate_triage_score(self, payload: Dict[str, Any]) -> int:
        score = 0
        if payload.get("immediateDanger") or payload.get("immediate_danger"):
            score += 50

        vulnerable = payload.get("vulnerable", [])
        score += (len(vulnerable) * 10)

        household = payload.get("householdSize", payload.get("household_size", 1))
        score += min(int(household) * 2, 20)

        needs = payload.get("needs", {})
        needs_score = 0
        if isinstance(needs, dict):
            if needs.get("medical"): needs_score += 15
            if needs.get("water"): needs_score += 10
            if needs.get("shelter"): needs_score += 8
            if needs.get("food"):
                storage = payload.get("foodStorage", payload.get("food_storage", "non_perishable"))
                needs_score += 8 if storage == "refrigerated" else 5
            if needs.get("clothing"): needs_score += 3
            if needs.get("search_rescue") or needs.get("rescue"): needs_score += 20
        score += min(needs_score, 25)

        return max(0, min(100, score))

    async def enqueue(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        tracking_id = str(uuid.uuid4())
        estimated_score = self._estimate_triage_score(payload)
        now_iso = datetime.now(timezone.utc).isoformat()

        record = {
            "tracking_id": tracking_id,
            "payload": payload,
            "estimated_triage_score": estimated_score,
            "enqueued_at": now_iso,
            "status": "queued",
            "attempts": 0
        }

        async with self._lock:
            self._memory_queue.append(record)
            queue_len = len(self._memory_queue)
            self._status_registry[tracking_id] = {
                "tracking_id": tracking_id,
                "status": "queued",
                "queue_position": queue_len,
                "estimated_triage_score": estimated_score,
                "enqueued_at": now_iso,
                "phone": payload.get("phone", "")
            }
            self.metrics["enqueued_total"] += 1

        # Push to Redis Stream if client configured
        if self.redis:
            try:
                await self.redis.xadd(REDIS_STREAM_KEY, {"data": json.dumps(record)})
                self.metrics["redis_active"] = True
            except Exception as e:
                _logger.warning("Redis stream unavailable, operating on in-memory buffer: %s", e)
                self.metrics["redis_active"] = False

        return {
            "success": True,
            "status": "queued",
            "tracking_id": tracking_id,
            "queue_position": queue_len,
            "estimated_triage_score": estimated_score
        }

    async def get_status(self, tracking_id_or_ref: str) -> Optional[Dict[str, Any]]:
        async with self._lock:
            # Check by tracking_id
            if tracking_id_or_ref in self._status_registry:
                return self._status_registry[tracking_id_or_ref]
            # Check by reference
            for status_info in self._status_registry.values():
                if status_info.get("reference") == tracking_id_or_ref:
                    return status_info
        return None

    async def flush_batch(self, max_items: int = BATCH_SIZE) -> int:
        """
        Drains up to max_items from buffer and syncs them to Odoo backend.
        """
        items_to_process = []
        async with self._lock:
            while self._memory_queue and len(items_to_process) < max_items:
                items_to_process.append(self._memory_queue.popleft())

        if not items_to_process:
            return 0

        async with httpx.AsyncClient(timeout=15.0) as client:
            for item in items_to_process:
                tracking_id = item["tracking_id"]
                payload = item["payload"]
                item["attempts"] += 1

                synced = False
                for attempt in range(MAX_RETRIES):
                    try:
                        resp = await client.post(
                            ODOO_BACKEND_URL,
                            json=payload,
                            headers={"Content-Type": "application/json"}
                        )
                        if resp.status_code == 200:
                            data = resp.json()
                            result = data.get("result", data)
                            ref = result.get("reference", f"REQ-{tracking_id[:8]}")
                            score = result.get("triage_score", item["estimated_triage_score"])
                            
                            async with self._lock:
                                self._status_registry[tracking_id].update({
                                    "status": "synced",
                                    "reference": ref,
                                    "triage_score": score,
                                    "synced_at": datetime.now(timezone.utc).isoformat()
                                })
                                self.metrics["flushed_total"] += 1
                            synced = True
                            break
                        else:
                            _logger.warning("Odoo returned status %d on attempt %d: %s", resp.status_code, attempt + 1, resp.text)
                    except Exception as exc:
                        _logger.warning("Connection error to Odoo backend: %s (attempt %d/%d)", exc, attempt + 1, MAX_RETRIES)
                    
                    await asyncio.sleep(0.1 * (2 ** attempt))

                if not synced:
                    async with self._lock:
                        if item["attempts"] < MAX_RETRIES:
                            self._memory_queue.append(item)
                        else:
                            self._dlq.append(item)
                            self._status_registry[tracking_id].update({
                                "status": "failed_dlq",
                                "failed_at": datetime.now(timezone.utc).isoformat()
                            })
                            self.metrics["failed_total"] += 1
                            self.metrics["dlq_total"] += 1

        return len(items_to_process)

    async def worker_loop(self):
        self._running = True
        while self._running:
            try:
                await self.flush_batch(BATCH_SIZE)
            except Exception as e:
                _logger.error("Error in surge buffer worker loop: %s", e, exc_info=True)
            await asyncio.sleep(FLUSH_INTERVAL_SECONDS)

    def start_worker(self):
        if not self._worker_task or self._worker_task.done():
            self._worker_task = asyncio.create_task(self.worker_loop())

    async def stop_worker(self):
        self._running = False
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
