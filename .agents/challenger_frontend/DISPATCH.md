## 2026-08-28T14:49:20Z

<USER_REQUEST>
You are an Adversarial Challenger for the International Disaster Response Coordination Platform (Global Help Network).

FOCUS: Stress-testing Client-Side Resilience, Offline Storage, Mobile FSM, Outbox Sync, and Geolocation.

MANDATORY INPUT:
- Read C:\help_teamp.org\ORIGINAL_REQUEST.md
- Read C:\help_teamp.org\PROJECT.md

YOUR TASKS:
1. Write and execute empirical stress-test harnesses and adversarial test oracles:
   - PWA bundle size stress test: verify every asset, ensure total uncompressed and compressed size is strictly under 1MB.
   - PWA Offline / Network Dropout simulation: simulate slow networks, AbortController timeouts, IndexedDB persistence across sessions, and SMS URI formatting across iOS vs Android vs Web.
   - Responder App FSM adversarial matrix: attempt all illegal state transitions (e.g. delivered -> cknowledged, ssigned -> delivered, missing reason codes on locked/ailed), verifying strict rejection.
   - Outbox Sync stress tests: simulate duplicate mutation IDs, out-of-order network replay, partial sync failures, and idempotency guarantees.
   - Geolocation & Plus Code edge cases: latitude/longitude extremes (+-90, +-180), OLC Plus Code precision at 10-digit / 11-digit levels, and RTL Arabic rendering string bounds.
   - Public Map privacy verification: scan all public GeoJSON endpoints to ensure 0% victim PII leakage.
2. Report your findings and empirical confirmation of platform correctness.
3. Write your challenge report to C:\help_teamp.org\.agents\challenger_frontend\report.md and handoff to C:\help_teamp.org\.agents\challenger_frontend\handoff.md.
Send a message when complete.
</USER_REQUEST>
