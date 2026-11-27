# BRIEFING — 2026-08-28T14:32:00Z

## Mission
Specification Miner for R1 (Reporter Surface Zero-Install Web PWA) and R4 (Public Information Layer & Maps)

## 🔒 My Identity
- Archetype: Specification Miner
- Roles: Specification Miner, Teamwork Specialist
- Working directory: C:\help_teamp.org\.agents\spec_miner_r1_r4
- Original parent: 523aaf6f-4833-4a7f-9654-3caccee518e1
- Milestone: Requirements & Technical Architecture Mining for R1 & R4

## 🔒 Key Constraints
- Read-only on implementation; sole job is to discover and document features by probing authoritative specification.
- Hard <1MB bundle size limit for PWA.
- Full multi-language i18n including Arabic (RTL), French, Spanish, English.
- Offline Service Worker + IndexedDB queue.
- MapLibre GL + PMTiles + Plus Codes/text landmark fallback.
- Native SMS deep link payload.
- No-login public map layer for shelters/water/hazards.
- Output report to C:\help_teamp.org\.agents\spec_miner_r1_r4\report.md and handoff to C:\help_teamp.org\.agents\spec_miner_r1_r4\handoff.md.

## Current Parent
- Conversation ID: 523aaf6f-4833-4a7f-9654-3caccee518e1
- Updated: 2026-08-28T14:32:00Z

## Task Summary
- **What to build**: Comprehensive technical specification & feature mining for R1 and R4.
- **Success criteria**: Detailed specification covering all features, data schemas, API contracts, boundary cases, error conditions, SMS encoding, offline mechanisms, test criteria.
- **Interface contracts**: API controller endpoints, Odoo models, PWA schemas, SMS payload specs.
- **Code layout**: reporter-pwa/ (public/, src/), odoo-backend/disaster_coordination/.

## Key Decisions Made
- Mining existing files in reporter-pwa/ and odoo-backend/ to ensure full alignment between client PWA and Odoo backend.

## Artifact Index
- C:\help_teamp.org\.agents\spec_miner_r1_r4\report.md — Technical specification report for R1 & R4
- C:\help_teamp.org\.agents\spec_miner_r1_r4\handoff.md — 5-component handoff report
