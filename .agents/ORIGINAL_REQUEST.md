# Original User Request

## Initial Request — 2026-08-28T13:30:37Z

International Disaster Response Coordination Platform (Global Help Network) — A lightweight, cross-platform coordination system connecting victims of disasters worldwide with NGOs, volunteers, and coordinators. Features an ultra-light PWA for victims with zero-install & SMS fallback, an Expo mobile app for field responders, an Odoo ERP backend for logistics & coordination, spatial incident clustering, internationalization (i18n), and automated priority triage.

Working directory: C:\help_teamp.org
Integrity mode: development

## Requirements

### R1. Reporter Surface (Zero-Install Web PWA)
Lightweight (<1MB) PWA with multi-language support (English, French, Arabic, Spanish, etc.), locale switcher, offline Service Worker shell, IndexedDB offline outbox, MapLibre GL vector map pin dropping, Plus Codes / text landmark entry, needs assessment form (rescue, water, food with storage details, shelter, medical, vulnerable members), periodic check-ins, and fallback to native sms: deep-link trigger when data connection is unavailable.

### R2. Field Responder Surface (React Native + Expo App)
Expo cross-platform mobile app for authenticated NGO staff/volunteers. Caches assigned requests locally in Expo SQLite with SQLCipher encryption, presents list/map views sorted by priority & distance, offline status transition updates (acknowledge, en route, delivered/resolved, failed), push notifications, and background outbox sync.

### R3. Backend & Logistics Engine (Odoo 18/19 Module & Surge API Proxy)
Custom Odoo ERP module (disaster_coordination) featuring:
- Core models: disaster.request, disaster.request.need, disaster.incident (spatial/temporal clustering), disaster.responder, disaster.organization, disaster.resource (inventory).
- Automated Triage Engine (-100$ priority score).
- Kanban, map, and demand analytics dashboards for coordinators.
- REST/JSON API endpoints + FastAPI/Redis surge buffer proxy to handle traffic spikes.
- Inbound/outbound SMS gateway integration with multi-country/telecom support (Twilio / SMPP / direct HTTP).
- Multi-org security record rules and 30-day PII auto-anonymization cron.

### R4. Public Information Layer & Maps
No-login map view showing open shelters, water points, and danger zones, using MapLibre GL with PMTiles vector tile caching for offline map viewing.

## Acceptance Criteria

### Verification & Testing
- [ ] PWA bundle size stays under 1 MB and loads static shell offline via Service Worker.
- [ ] Submitting PWA form without network triggers local IndexedDB queue and presents working sms: deep-link fallback.
- [ ] Odoo module installs cleanly on Odoo 18/19 structure without syntax or schema errors.
- [ ] Spatial clustering auto-groups requests within 150m and 3h into a single disaster.incident.
- [ ] Priority triage algorithm correctly scores immediate danger (+50 pts) and vulnerable members.
- [ ] Expo mobile app compiles cleanly and handles offline status transitions via local SQLite outbox queue.
- [ ] Multi-country phone number parsing (libphonenumber) and multi-language support (i18n) work seamlessly across PWA, App, and Backend.
