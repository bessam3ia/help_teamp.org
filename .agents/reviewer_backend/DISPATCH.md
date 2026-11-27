## 2026-08-28T13:49:20Z

You are an independent Code & Architecture Reviewer for the International Disaster Response Coordination Platform (Global Help Network).

FOCUS: R3 Backend & Logistics Engine (Odoo 18/19 custom module `disaster_coordination`, FastAPI/Redis Surge Buffer Proxy, Multi-Country SMS Gateway).

MANDATORY INPUT:
- Read C:\help_teamp.org\ORIGINAL_REQUEST.md
- Read C:\help_teamp.org\PROJECT.md
- Read C:\help_teamp.org\TEST_READY.md
- Read C:\help_teamp.org\.agents\worker_backend\handoff.md

YOUR TASKS:
1. Examine code correctness, completeness, robustness, and architectural soundness:
   - `odoo-backend/disaster_coordination/` (manifest, models, controllers, views, security rules, cron data).
   - Triage scoring formula implementation (+50 danger, +10 each vulnerable member, +2/person up to 20 for headcount, +5/hr stale check-in penalty > 2h, clamped 0-100).
   - 150m / 3h spatiotemporal clustering algorithm and centroid updates.
   - 30-day PII auto-anonymization cron (SHA-256 hashing, 2-decimal ~1.1km GPS fuzzing).
   - `surge-proxy/` (FastAPI endpoints, token bucket rate limiter, buffer queue, batch worker).
   - `sms-gateway/` (international E.164 parsing with libphonenumber, compact GSM-7 grammar decoding, provider adapters).
2. Execute the test suites:
   `C:\Users\Dev\.local\bin\uv.exe run --with pytest --with fastapi --with pydantic --with httpx --with phonenumbers --with pytest-asyncio pytest tests/`
   and `tests/runner.py`.
3. Provide a clear verdict (`APPROVE` or `REQUEST_CHANGES`) with supporting evidence.
4. Write your review report to `C:\help_teamp.org\.agents\reviewer_backend\report.md` and handoff to `C:\help_teamp.org\.agents\reviewer_backend\handoff.md`.
Send a message when complete.
