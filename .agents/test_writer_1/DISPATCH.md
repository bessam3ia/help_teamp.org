## 2026-08-28T13:34:48Z

Build the comprehensive automated test suite in `C:\help_teamp.org\tests\` covering:
1. `tests/test_r1_pwa.py`:
   - PWA bundle size verification (<1MB hard ceiling, checks all assets in `reporter-pwa`).
   - Service Worker offline shell cache validation and static assets enumeration.
   - IndexedDB outbox queue logic and storage schema verification.
   - Multilingual i18n completeness and RTL layout markers (EN, FR, AR, ES).
   - Plus Codes generation and manual landmark validation.
   - Compact SMS deep-link URI generator verification (`HELP|LOC:...`, character length <140, platform specific delimiters).
   - Needs assessment form field completeness (immediate danger flag, vulnerable groups, food storage classifications).
2. `tests/test_r2_responder_app.py`:
   - React Native + Expo app structure and dependencies.
   - SQLite / SQLCipher encrypted offline cache schema and queries.
   - Deterministic status transition Finite State Machine (`assigned` -> `acknowledged` -> `en_route` -> `on_scene` -> `delivered`/`resolved` -> `blocked`/`failed`).
   - Priority triage (0-100) + Haversine distance ranking algorithm.
   - Offline transactional outbox sync protocol and idempotency keys.
3. `tests/test_r3_odoo_models_triage.py`:
   - Odoo 18/19 module manifest structure and dependencies (`__manifest__.py`, `ir.model.access.csv`, XML views, cron data).
   - All core models: `disaster.request`, `disaster.request.need`, `disaster.incident`, `disaster.responder`, `disaster.organization`, `disaster.resource`, `disaster.audit.log`.
   - Automated Triage Engine exact mathematical calculation (+50 danger, +10 each vulnerable member, +2/person up to 20 for headcount, +5/hr stale check-in penalty, clamped 0-100).
   - 30-day PII auto-anonymization cron logic (SHA-256 phone hash, 2-decimal ~1.1km GPS fuzzing, landmark redaction).
4. `tests/test_r3_spatial_clustering.py`:
   - Spatiotemporal clustering algorithm: requests within 150 meters and 3 hours are auto-grouped into a single `disaster.incident`.
   - Requests outside 150m or beyond 3 hours create separate incidents.
   - Dynamic incident centroid recalculation on member addition.
5. `tests/test_r3_surge_sms.py`:
   - FastAPI / Redis surge buffer proxy endpoints, rate limiting, and queue ingestion.
   - Multi-country phone number parsing (`libphonenumber` E.164 normalization).
   - SMS gateway parser for compact `HELP|LOC:...` string grammar.
   - Provider adapters (Twilio, SMPP, Generic HTTP, Mock).
6. `tests/test_r4_public_maps.py`:
   - Public map layer endpoints and GeoJSON schemas (open shelters, water points, danger zones).
   - MapLibre GL & PMTiles vector tile caching integration.
7. `tests/test_e2e_scenarios.py`:
   - Tier 4 real-world mission workflows: Coastal Cyclone Surge Ingestion, Total Telecom Blackout SMS Fallback, Field Responder Offline Delivery Mission, Multilingual Refugee Hub, Post-Disaster 30-Day PII Lifecycle.
8. `tests/runner.py`:
   - Master test runner that executes all test suites, records timings and assertion counts, and produces a structured test report.
   - Ensures clean exit code 0 when all tests pass.

Write a complete report to `C:\help_teamp.org\.agents\test_writer_1\report.md` and handoff to `C:\help_teamp.org\.agents\test_writer_1\handoff.md`.
Also create `C:\help_teamp.org\TEST_READY.md` when the test suite is ready and tested.
Send a message when complete.
