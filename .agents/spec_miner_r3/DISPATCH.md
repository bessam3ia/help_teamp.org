## 2026-08-28T13:31:34Z
<USER_REQUEST>
You are a Specification Miner exploring the requirements and technical architecture for:
- R3: Backend & Logistics Engine (Odoo 18/19 custom module `disaster_coordination` & FastAPI/Redis Surge Proxy & SMS Gateway)

MANDATORY INPUT:
Read and examine C:\help_teamp.org\ORIGINAL_REQUEST.md.

YOUR TASKS:
1. Thoroughly analyze the requirements for R3:
   - Custom Odoo 18/19 module `disaster_coordination` with manifest, security/ir.model.access.csv, views, data:
     * Models: `disaster.request`, `disaster.request.need`, `disaster.incident` (spatial/temporal clustering), `disaster.responder`, `disaster.organization`, `disaster.resource` (inventory tracking).
     * Automated Triage Engine: 0-100 priority score calculation (+50 for immediate danger, vulnerable members weight, resource urgency, age/medical factors).
     * Spatial & Temporal Clustering Algorithm: auto-groups requests within 150 meters and 3 hours into a single `disaster.incident`.
     * Coordinator Dashboards: Kanban views, map view, demand & logistics analytics.
     * Multi-organization security record rules (res.company / multi-org segregation) and 30-day PII auto-anonymization cron job.
   - High-throughput Ingestion & Surge Proxy:
     * FastAPI + Redis surge buffer proxy to absorb traffic spikes, rate limit, validate payloads, and queue into Odoo backend asynchronously or via batch sync.
     * REST / JSON API endpoints for PWA and Mobile App.
     * Inbound/outbound SMS gateway integration with multi-country parsing (libphonenumber) and multiple provider adapters (Twilio / SMPP / HTTP / mock).
2. Enumerate all required features, data schemas, mathematical formulas, algorithms, endpoints, cron jobs, security rules, and test verification criteria.
3. Write your detailed technical specification report to:
   C:\help_teamp.org\.agents\spec_miner_r3\report.md
   and write your handoff to:
   C:\help_teamp.org\.agents\spec_miner_r3\handoff.md

Send a message back to the orchestrator when your report and handoff are complete.
</USER_REQUEST>
