## 2026-08-28T13:31:34Z
You are a Specification Miner exploring the requirements and technical architecture for:
- R2: Field Responder Surface (React Native + Expo App)

MANDATORY INPUT:
Read and examine C:\help_teamp.org\ORIGINAL_REQUEST.md.

YOUR TASKS:
1. Thoroughly analyze the requirements for R2:
   - Cross-platform mobile app built with React Native + Expo (Expo SDK).
   - Authentication for NGO staff and field volunteers.
   - Offline caching using Expo SQLite with SQLCipher encryption support for data-at-rest security.
   - Incident & request feed with list view and map view, sorted by priority score (0-100) and geographic distance (Haversine formula).
   - Offline status transition updates with strict state machine (assigned -> acknowledged -> en route -> on scene / delivered / resolved -> failed / blocked) with reason capture and timestamps.
   - Background outbox sync mechanism that automatically drains queued status transitions and notes when network connectivity is restored.
   - Push notification handling for urgent dispatch alerts.
2. Enumerate all required features, data models, state machines, API integration endpoints, offline synchronization protocols, boundary cases, and test verification criteria.
3. Write your detailed technical specification report to:
   C:\help_teamp.org\.agents\spec_miner_r2\report.md
   and write your handoff to:
   C:\help_teamp.org\.agents\spec_miner_r2\handoff.md

Send a message back to the orchestrator when your report and handoff are complete.
