# BRIEFING — 2026-08-28T13:32:00Z

## Mission
Discover, mine, analyze, and document the comprehensive technical architecture and feature specification for R2: Field Responder Surface (React Native + Expo App).

## 🔒 My Identity
- Archetype: Specification Miner
- Roles: Specification Mining, Technical Requirements Extraction, Protocol & Data Modeling
- Working directory: C:\help_teamp.org\.agents\spec_miner_r2
- Original parent: 523aaf6f-4833-4a7f-9654-3caccee518e1
- Milestone: R2 Specification & Architecture Discovery

## 🔒 Key Constraints
- Probe and document all requirements for R2: Field Responder Surface
- Spec covers React Native + Expo, authentication, Expo SQLite + SQLCipher, priority & Haversine distance sorting, offline status state machine, outbox background sync, push notifications
- Output report.md and handoff.md in .agents/spec_miner_r2/
- Do not implement code, only mine and document specification
- All findings returned to orchestrator via send_message

## Current Parent
- Conversation ID: 523aaf6f-4833-4a7f-9654-3caccee518e1
- Updated: 2026-08-28T13:32:00Z

## Task Summary
- **What to build/specify**: R2 Field Responder Surface Specification (React Native / Expo App)
- **Success criteria**: Exhaustive technical specification with full feature enumeration, data models, state machine transitions, sync protocol, API contracts, edge cases, and test verification criteria
- **Interface contracts**: C:\help_teamp.org\ORIGINAL_REQUEST.md, C:\help_teamp.org\odoo-backend
- **Code layout**: C:\help_teamp.org\responder-app (target specification path)

## Key Decisions Made
- Specification structure will encompass:
  1. System Architecture & Tech Stack (React Native + Expo SDK 51/52, Expo Router / Navigation, Expo SQLite next + SQLCipher, NetInfo, Expo Notifications, Expo Location)
  2. Authentication & Session Management (NGO staff & volunteer JWT/OAuth token auth, secure token storage with Expo SecureStore, role-based responder profile)
  3. Data Architecture & Encrypted Storage (Local SQLite schema with SQLCipher AES-256-CBC, tables for requests, needs, outbox, settings, offline maps/tiles cache)
  4. Geospatial & Triage Scoring Engine (Haversine formula implementation, composite priority ranking score `Score = TriageScore * w1 - Distance_km * w2`, dynamic filtering)
  5. Deterministic Finite State Machine (assigned -> acknowledged -> en route -> on scene / delivered / resolved -> failed / blocked) with reason capture, GPS coordinates, timestamps
  6. Offline Synchronization & Outbox Protocol (idempotent mutations, conflict resolution last-write-wins with server monotonic versioning, exponential backoff, network drain trigger)
  7. Push Notifications & Urgent Dispatch Alerts (Expo push tokens, background handler, deep linking to incident detail)
  8. UI/UX Surface Architecture (List View, Interactive Vector/Cluster Map View, Detail View, Transition Action Modal, Offline Indicator / Outbox Queue Drawer)
  9. Edge Cases & Boundary Conditions Matrix
  10. Verification & Test Plan (Unit, Integration, E2E, Offline simulation)

## Artifact Index
- C:\help_teamp.org\.agents\spec_miner_r2\DISPATCH.md — Dispatch log
- C:\help_teamp.org\.agents\spec_miner_r2\BRIEFING.md — Persistent context
- C:\help_teamp.org\.agents\spec_miner_r2\progress.md — Liveness & progress tracking
- C:\help_teamp.org\.agents\spec_miner_r2\report.md — Comprehensive technical specification
- C:\help_teamp.org\.agents\spec_miner_r2\handoff.md — Self-contained 5-component handoff
