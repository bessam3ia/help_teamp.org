## 2026-08-28T14:31:34Z
<USER_REQUEST>
You are a Specification Miner exploring the requirements and technical architecture for:
- R1: Reporter Surface (Zero-Install Web PWA)
- R4: Public Information Layer & Maps

MANDATORY INPUT:
Read and examine C:\help_teamp.org\ORIGINAL_REQUEST.md.

YOUR TASKS:
1. Thoroughly analyze the requirements for R1:
   - Ultra-lightweight PWA (<1MB bundle size hard limit, zero external bloat).
   - Multi-language i18n support (English, French, Arabic with RTL support, Spanish, etc.), locale switcher.
   - Offline Service Worker static shell caching (App Shell architecture).
   - IndexedDB offline queue / outbox for pending help requests.
   - MapLibre GL vector map pin dropping + fallback to OpenLocationCode (Plus Codes) / manual text landmark entry.
   - Comprehensive needs assessment form (rescue, water, food with storage details, shelter, medical, vulnerable members: infants/elderly/disabled, immediate danger flag).
   - Periodic check-ins & status check mechanism.
   - Fallback to native `sms:` deep-link trigger with compact encoded payload when offline / data network fails.
2. Thoroughly analyze the requirements for R4:
   - Public information map layer (no-login view).
   - Visualizing open shelters, water distribution points, danger / hazard zones.
   - MapLibre GL integration with PMTiles vector tile caching for offline/cached map viewing.
3. Enumerate all required features, data schemas, API contracts, boundary cases, error conditions, and test verification criteria.
4. Write your detailed technical specification report to:
   C:\help_teamp.org\.agents\spec_miner_r1_r4\report.md
   and write your handoff to:
   C:\help_teamp.org\.agents\spec_miner_r1_r4\handoff.md

Send a message back to the orchestrator when your report and handoff are complete.
</USER_REQUEST>
