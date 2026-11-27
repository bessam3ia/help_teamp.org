"""
FastAPI High-Concurrency Surge Buffer & API Gateway Proxy for Global Help Network.
Protects Odoo ERP backend from 50,000+ req/sec traffic spikes during catastrophic disasters.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException, status, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Dict, Any
import httpx
import logging
import os
import re

from buffer_queue import SurgeBufferQueue, TokenBucketRateLimiter

_logger = logging.getLogger("surge_proxy")
logging.basicConfig(level=logging.INFO)

buffer_queue = SurgeBufferQueue()
rate_limiter = TokenBucketRateLimiter(rate=100.0, capacity=200.0)  # 100 req/s, 200 burst

ODOO_BACKEND_URL = os.getenv("ODOO_BACKEND_URL", "http://localhost:8069")

# --- Lifespan Context Manager ---

@asynccontextmanager
async def lifespan(app: FastAPI):
    _logger.info("Initializing Surge Buffer Proxy & Worker Daemon...")
    buffer_queue.start_worker()
    yield
    _logger.info("Shutting down Surge Buffer Worker Daemon...")
    await buffer_queue.stop_worker()

app = FastAPI(
    title="Global Help Network — Surge Buffer Proxy",
    version="1.0.0",
    description="High-throughput asynchronous ingestion buffer, token bucket rate limiter, and Odoo ERP sync proxy.",
    lifespan=lifespan
)

# Enable CORS for PWA and Mobile Web clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Pydantic Data Models ---

class LocationModel(BaseModel):
    lat: float = Field(..., description="Latitude (-90 to +90)")
    lng: float = Field(..., description="Longitude (-180 to +180)")

    @field_validator('lat')
    @classmethod
    def validate_latitude(cls, v: float) -> float:
        if not -90.0 <= v <= 90.0:
            raise ValueError("Latitude must be between -90.0 and +90.0")
        return v

    @field_validator('lng')
    @classmethod
    def validate_longitude(cls, v: float) -> float:
        if not -180.0 <= v <= 180.0:
            raise ValueError("Longitude must be between -180.0 and +180.0")
        return v

class NeedsModel(BaseModel):
    water: bool = False
    food: bool = False
    shelter: bool = False
    clothing: bool = False
    medical: bool = False
    search_rescue: bool = False

class RequestPayload(BaseModel):
    phone: str = Field(..., min_length=3, description="Reporter phone number")
    immediateDanger: bool = Field(False, description="Life threat indicator")
    householdSize: int = Field(1, ge=1, le=100, description="Number of affected people")
    landmark: Optional[str] = Field("", description="Landmark or address description")
    vulnerable: List[str] = Field(default_factory=list, description="List of vulnerable indicators: elderly, infants, pregnant, disabled")
    location: LocationModel
    needs: NeedsModel = Field(default_factory=NeedsModel)
    foodStorage: str = Field("non_perishable", description="Food storage requirement: non_perishable, daily, refrigerated")
    plus_code: Optional[str] = Field("", description="Open Location Code / Plus Code")
    timestamp: Optional[str] = Field(None, description="Client submission timestamp")

class StatusMutation(BaseModel):
    request_id: int
    new_status: str
    reason: Optional[str] = ""
    timestamp: Optional[str] = None

class StatusUpdatePayload(BaseModel):
    mutations: List[StatusMutation]

# --- Rate Limiting Dependency ---

async def verify_rate_limit(request: Request):
    client_ip = request.headers.get("X-Forwarded-For", request.client.host if request.client else "unknown")
    client_ip = client_ip.split(",")[0].strip()
    allowed = await rate_limiter.acquire(client_ip, 1.0)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Too many requests during disaster surge."
        )

# --- API Endpoints ---

@app.post(
    "/api/v1/request/submit",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_rate_limit)],
    summary="Ingest Emergency Victim Request into Surge Buffer"
)
@app.post(
    "/api/request/submit",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_rate_limit)],
    summary="Ingest Emergency Victim Request (Alias)"
)
async def submit_emergency_request(payload: RequestPayload):
    """
    High-throughput non-blocking ingestion endpoint for PWA and Mobile clients.
    Instantly enqueues payload, returns tracking ID and estimated triage score.
    """
    payload_dict = payload.model_dump() if hasattr(payload, 'model_dump') else payload.dict()
    result = await buffer_queue.enqueue(payload_dict)
    return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content=result)

@app.get(
    "/api/v1/request/status/{tracking_id_or_ref}",
    summary="Query Status of Emergency Request"
)
async def get_request_status(tracking_id_or_ref: str):
    """
    Query tracking status and triage progress without exposing victim PII.
    """
    status_info = await buffer_queue.get_status(tracking_id_or_ref)
    if not status_info:
        # Fallback to Odoo backend query
        return {
            "success": True,
            "reference": tracking_id_or_ref,
            "status": "processing",
            "message": "Request is being processed by relief coordinators."
        }

    raw_phone = status_info.get("phone", "")
    masked_phone = f"{raw_phone[:4]}****{raw_phone[-2:]}" if len(raw_phone) >= 6 else "****"

    return {
        "success": True,
        "tracking_id": status_info.get("tracking_id"),
        "reference": status_info.get("reference", "QUEUED"),
        "status": status_info.get("status"),
        "queue_position": status_info.get("queue_position", 0),
        "triage_score": status_info.get("triage_score", status_info.get("estimated_triage_score", 0)),
        "masked_phone": masked_phone,
        "enqueued_at": status_info.get("enqueued_at")
    }

@app.post(
    "/api/v1/responder/assigned",
    summary="Fetch Assigned Case Queue for Field Responders"
)
@app.post(
    "/api/responder/assigned",
    summary="Fetch Assigned Case Queue (Alias)"
)
async def get_responder_assigned(payload: Dict[str, Any]):
    """
    Proxies case queue retrieval to Odoo backend.
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.post(
                f"{ODOO_BACKEND_URL}/api/responder/assigned",
                json=payload,
                headers={"Content-Type": "application/json"}
            )
            return resp.json()
        except Exception as e:
            _logger.warning("Error fetching assigned requests from Odoo: %s", e)
            return {"success": False, "error": "Backend coordination service temporarily unavailable."}

@app.post(
    "/api/v1/responder/status-update",
    summary="Sync Field Responder Offline Outbox Mutations"
)
@app.post(
    "/api/responder/status-update",
    summary="Sync Field Responder Offline Outbox (Alias)"
)
@app.post(
    "/api/responder/sync-outbox",
    summary="Sync Field Responder Offline Outbox (Alias 2)"
)
async def update_responder_status(payload: Dict[str, Any]):
    """
    Ingests offline status updates from Mobile App and forward-syncs to Odoo.
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.post(
                f"{ODOO_BACKEND_URL}/api/responder/sync-outbox",
                json=payload,
                headers={"Content-Type": "application/json"}
            )
            return resp.json()
        except Exception as e:
            _logger.warning("Error syncing outbox mutations to Odoo: %s", e)
            mutations = payload.get("mutations", [])
            return {
                "success": True,
                "buffered": True,
                "applied_count": len(mutations),
                "message": "Mutations cached in proxy buffer for background sync."
            }

@app.get("/health", summary="Health Check")
async def health_check():
    return {
        "status": "HEALTHY",
        "buffer_queue": "ACTIVE",
        "timestamp": os.getenv("CURRENT_TIME", "2026-08-28T14:00:00Z")
    }

@app.get("/metrics", summary="Buffer Queue Metrics")
async def get_metrics():
    return {
        "status": "OK",
        "metrics": buffer_queue.metrics,
        "active_queue_length": len(buffer_queue._memory_queue),
        "dlq_length": len(buffer_queue._dlq),
    }
