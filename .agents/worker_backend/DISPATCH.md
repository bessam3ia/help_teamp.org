# DISPATCH

## 2026-08-28T13:34:48Z
Task: Implement, verify, and test all components for R3 (Backend & Logistics Engine):
1. Odoo 18/19 `disaster_coordination` module:
   - __manifest__.py, __init__.py with dependencies ['base', 'hr', 'stock', 'web']
   - disaster_request.py: disaster.request, Triage Engine formula, Spatial Clustering (150m, 3hr)
   - disaster_need.py: disaster.request.need (categories, food_storage_type, quantity)
   - disaster_incident.py: disaster.incident with centroid, request count, bounding box, severity
   - disaster_responder.py: disaster.responder with user_id, organization_id, availability, capabilities
   - disaster_organization.py: disaster.organization with tenant isolation and coordinator assignments
   - disaster_resource.py: disaster.resource for inventory management
   - disaster_audit_log.py: disaster.audit.log and 30-day PII auto-anonymization cron_anonymize_old_pii
   - security: ir.model.access.csv, disaster_security.xml (multi-org ir.rule)
   - views: disaster_request_views.xml, disaster_incident_views.xml, disaster_responder_views.xml, menu_views.xml (Tree, Form, Kanban, Map)
   - data: disaster_cron.xml (30-day anonymization cron), disaster_sequence.xml
   - controllers/api_controller.py: POST /api/request/submit, POST /api/sms/webhook, POST /api/responder/assigned, POST /api/responder/sync-outbox, GET /api/public/map-layers
2. FastAPI + Redis Surge Buffer Proxy (`surge-proxy/`):
   - proxy_app.py, buffer_queue.py with token bucket rate limiting, async ingestion, batch worker synchronization
3. SMS Gateway Service (`sms-gateway/`):
   - gateway_service.py, parser.py (E.164 phone parsing & HELP|LOC: grammar)
   - adapters/ (Twilio, SMPP, Generic HTTP, Mock)
4. Comprehensive test suites for all components.
