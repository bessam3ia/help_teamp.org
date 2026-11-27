# Handoff Report: R2 Field Responder Surface Technical Specification

**Agent:** Specification Miner (`spec_miner_r2`)  
**Target:** Orchestrator (`orchestrator_1`)  
**Date:** 2026-08-28  
**Status:** Hard Handoff (Task Complete)  

---

## 1. Observation

1. **`C:\help_teamp.org\ORIGINAL_REQUEST.md` (Lines 15–17, 38)**:
   > "### R2. Field Responder Surface (React Native + Expo App)  
   > Expo cross-platform mobile app for authenticated NGO staff/volunteers. Caches assigned requests locally in Expo SQLite with SQLCipher encryption, presents list/map views sorted by priority & distance, offline status transition updates (acknowledge, en route, delivered/resolved, failed), push notifications, and background outbox sync."  
   > Line 38: "- [ ] Expo mobile app compiles cleanly and handles offline status transitions via local SQLite outbox queue."

2. **`C:\help_teamp.org\odoo-backend\disaster_coordination\models\disaster_request.py` (Lines 33–44, 53–75, 100–107)**:
   - Status field values: `[('reported', 'Reported'), ('matched', 'Matched to Org'), ('dispatched', 'Responder En Route'), ('resolved', 'Resolved'), ('stale', 'Stale / Needs Re-check')]`
   - Triage scoring logic: Immediate danger (+50 pts), vulnerable members (+10 pts each for elderly, infants, pregnant, disabled), headcount factor (+2 pts/person, max 20), stale check-in penalty (+5 pts/hr > 2h).
   - Haversine distance formula implemented with earth radius $R = 6371.0\text{ km}$.

3. **`C:\help_teamp.org\odoo-backend\disaster_coordination\controllers\api_controller.py` (Lines 108–139)**:
   - Authenticated responder API `/api/responder/assigned` queries `disaster.request` where `responder_id = responder.id` and status in `['matched', 'dispatched']`, returning coordinates, triage score, headcount, and need items.

4. **`C:\help_teamp.org\odoo-backend\disaster_coordination\models\disaster_responder.py` (Lines 13–24)**:
   - Responder fields: `availability_status` (`available`, `deployed`, `offline`), `capabilities` (`general`, `medical`, `cold_chain`, `search_rescue`), `organization_id`.

5. **`C:\help_teamp.org\odoo-backend\disaster_coordination\models\disaster_audit_log.py` (Lines 17–40)**:
   - Anonymization policy hashes phone numbers and truncates coordinates to 2 decimals (~1.1 km) after 30 days.

---

## 2. Logic Chain

1. **Need for SQLCipher**: Based on Observation #1 and #5, field responders store victim phone numbers, medical needs, and exact coordinates. To guarantee data-at-rest security in hostile/disaster environments where devices might be lost or seized, the local SQLite database must use 256-bit AES encryption via SQLCipher, with keys stored in hardware-backed `expo-secure-store`.
2. **Deterministic State Machine**: Based on Observation #1, #2, and #3, emergency response operations require a deterministic FSM (`assigned` $\rightarrow$ `acknowledged` $\rightarrow$ `en_route` $\rightarrow$ `on_scene` $\rightarrow$ `delivered`/`resolved` $\rightarrow$ `blocked`/`failed`) so coordinators have real-time visibility into responder travel and field arrival. Transitions to `blocked` or `failed` must mandate a reason code and notes.
3. **Outbox Synchronization Engine**: Based on Observation #1 and #3, intermittent network availability dictates an offline-first transactional outbox pattern. State transitions are written locally to `outbox_transitions` with client-generated UUIDs and drained automatically via `NetInfo` listeners and background tasks to `/api/responder/sync-outbox`.
4. **Geospatial & Triage Sorting**: Based on Observation #1 and #2, responders must prioritize cases effectively. By coupling the 0–100 automated triage score with the Haversine great-circle distance from the device's GPS, the application delivers dynamic list and map sorting.
5. **Push Alerts & Deep Linking**: Based on Observation #1, urgent dispatches (triage score $\ge 80$) must ring alarms on field devices via Expo Push Notifications and deep-link directly into the tactical incident card.

---

## 3. Caveats

- **Prebuild vs Managed Workflow**: SQLCipher native encryption bindings typically require Expo Prebuild (`npx expo prebuild` or custom development client / EAS Build) rather than the standard Expo Go client. The project configuration in `responder-app` should account for this.
- **Offline Map Vector Tiles**: Live Google Maps / Apple Maps tiles require data connectivity unless local PMTiles or mbtiles are bundled/cached on the device. Pre-cached bounding box tile packages are specified.

---

## 4. Conclusion

The technical architecture and specification for **R2: Field Responder Surface** is fully documented in `C:\help_teamp.org\.agents\spec_miner_r2\report.md`. It covers:
- Complete feature inventory (23 enumerated functional features).
- Complete encrypted SQLite schema with SQLCipher (6 relational tables with indexes).
- Geospatial Haversine calculation and multi-factor triage priority ranking algorithms.
- Finite State Machine lifecycle with transition validation and reason code capture.
- Offline-first transactional outbox sync protocol with idempotency and 409 conflict handling.
- Push notification handling and deep-linking schemas.
- REST API contracts for authentication, assigned queues, outbox sync, and device registration.
- Edge cases and boundary conditions matrix (12 comprehensive disaster scenarios).
- Test verification plan with 10 unit, storage, integration, and E2E test criteria.

---

## 5. Verification Method

To independently verify this specification:
1. Inspect the full specification report:
   ```powershell
   Get-Content C:\help_teamp.org\.agents\spec_miner_r2\report.md
   ```
2. Verify cross-surface alignment with backend models:
   - Check `C:\help_teamp.org\odoo-backend\disaster_coordination\models\disaster_request.py` for matching triage score formulas and status selections.
   - Check `C:\help_teamp.org\odoo-backend\disaster_coordination\controllers\api_controller.py` for endpoint contract parity.
3. Validate against `C:\help_teamp.org\ORIGINAL_REQUEST.md` § R2 and Acceptance Criteria.
