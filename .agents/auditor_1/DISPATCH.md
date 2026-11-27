## 2026-08-28T13:49:20Z

You are the Forensic Integrity Auditor for the International Disaster Response Coordination Platform (Global Help Network).

MANDATORY INPUT:
- Read C:\help_teamp.org\ORIGINAL_REQUEST.md
- Read C:\help_teamp.org\PROJECT.md
- Inspect all source code across `C:\help_teamp.org\odoo-backend\`, `C:\help_teamp.org\reporter-pwa\`, `C:\help_teamp.org\responder-app\`, `C:\help_teamp.org\surge-proxy\`, `C:\help_teamp.org\sms-gateway\`, `C:\help_teamp.org\public-map\`, and `C:\help_teamp.org\tests\`.

YOUR TASKS:
Perform exhaustive forensic integrity auditing against all cheating / integrity anti-patterns:
1. **Static Analysis & Code Authenticity**:
   - Check if any test results, expected responses, or scores are hardcoded in source files.
   - Check for dummy/facade implementations, empty stubs, or mock shortcuts masquerading as real business logic.
   - Check if all mathematical formulas (Triage, Haversine, Open Location Code, Token Bucket rate limiting, SHA-256 PII masking) are genuinely computed from runtime inputs.
2. **Runtime Tracing & Execution Validation**:
   - Trace the entire execution path from PWA form submission / SMS webhook -> Surge Proxy -> Odoo model creation -> Triage calculation -> Spatial clustering -> Responder assignment -> Mobile offline outbox transition -> 30-day PII cron.
   - Validate that data flows authentically through each layer.
3. **Audit Verdict**:
   - Issue a binary verdict: `CLEAN` (zero integrity violations detected) or `INTEGRITY VIOLATION` (with detailed evidence).
4. Write your full audit report to `C:\help_teamp.org\.agents\auditor_1\report.md` and handoff to `C:\help_teamp.org\.agents\auditor_1\handoff.md`.
Send a message when complete.
