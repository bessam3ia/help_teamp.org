# Technical Architecture & Specification Report: R2 Field Responder Surface

**Document ID:** SPEC-R2-RESPONDER-APP-001  
**Target Subsystem:** R2: Field Responder Surface (React Native + Expo Mobile Application)  
**Author:** Specification Miner (Teamwork Specialist)  
**Date:** 2026-08-28  
**Status:** Complete / Authoritative Specification  

---

## 1. Executive Summary & Architectural Overview

The **Field Responder Surface (R2)** is a dedicated, offline-first cross-platform mobile application built with React Native and the Expo SDK. It is engineered specifically for emergency relief workers, NGO staff, medical teams, search-and-rescue units, and registered field volunteers operating in degraded, volatile, and austere post-disaster environments.

In emergency disaster zones, cellular connectivity and power infrastructure are frequently compromised. Field responders must be able to view their assigned emergency queues, inspect victim headcounts and specific supply needs (e.g., cold-chain food, potable water, medical triage), navigate via offline geospatial data, and update incident statuses through a strict, auditable lifecycle.

### Key Architectural Pillars
1. **Offline-First Resilience**: All core capabilities (incident view, map navigation, triage ranking, status updates, reason logs) execute with zero network connectivity.
2. **Encrypted Data-at-Rest**: Local persistence using Expo SQLite backed by SQLCipher (AES-256-CBC) to prevent unauthorized exfiltration of victim PII from lost or seized field devices.
3. **Deterministic State Machine**: Strict operational lifecycle (`assigned` $\rightarrow$ `acknowledged` $\rightarrow$ `en_route` $\rightarrow$ `on_scene` $\rightarrow$ `delivered`/`resolved` $\rightarrow$ `blocked`/`failed`) ensuring accurate coordinator situational awareness.
4. **Idempotent Outbox Synchronization**: A transactional, FIFO outbox queue that automatically captures state transitions offline and drains them reliably upon network restoration with conflict handling.
5. **Geospatial & Triage Prioritization**: Dynamic list and map prioritization utilizing Haversine distance computations combined with the backend's 0–100 automated triage score.
6. **Urgent Push Dispatch**: Real-time notifications for critical life-threat incidents with deep-linking directly into tactical dispatch cards.

```
+-----------------------------------------------------------------------------------+
|                        R2: FIELD RESPONDER MOBILE APP                             |
|                                                                                   |
|  +-----------------------------------------------------------------------------+  |
|  |                     UI Surface Layer (React Native / Expo)                  |  |
|  |  - Auth / Biometric Unlock Screen     - Incident Feed (List & Map Views)   |  |
|  |  - Incident Detail & Needs Breakdown  - Status Transition Action Modal      |  |
|  |  - Outbox Sync Queue Drawer           - Responder Profile & Availability    |  |
|  +-----------------------------------------------------------------------------+  |
|                                         |                                         |
|  +-----------------------------------------------------------------------------+  |
|  |                     Business Logic & Core Engines                           |  |
|  |  - Priority & Haversine Triage Ranker - Deterministic FSM Validator        |  |
|  |  - Background Outbox Sync Manager     - Expo Push Notification Handler      |  |
|  |  - Location & GPS Fix Tracker         - NetInfo Connectivity Monitor        |  |
|  +-----------------------------------------------------------------------------+  |
|                                         |                                         |
|  +-----------------------------------------------------------------------------+  |
|  |                     Secure Storage & Local Persistence                      |  |
|  |  - Expo SecureStore (Auth Tokens, SQLCipher Key, Biometric Credentials)     |  |
|  |  - Expo SQLite + SQLCipher (AES-256 Encrypted Tables: Requests, Outbox)     |  |
|  +-----------------------------------------------------------------------------+  |
+-----------------------------------------|-----------------------------------------+
                                          |
                      (HTTPS / REST JSON / Expo Push)
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                        ODOO 18/19 BACKEND & SURGE PROXY                           |
|  - `/api/responder/login`               - `/api/responder/assigned`               |
|  - `/api/responder/sync-outbox`         - `/api/responder/availability`          |
|  - `/api/responder/register-device`     - Spatial/Temporal Incident Cluster Engine |
+-----------------------------------------------------------------------------------+
```

---

## 2. Features Discovered & Functional Requirements

The following table provides the exhaustive feature breakdown discovered from probing `ORIGINAL_REQUEST.md`, backend models (`disaster.request`, `disaster.incident`, `disaster.need`, `disaster.responder`, `disaster.organization`, `disaster.audit.log`), API controller endpoints, and mobile architecture patterns.

### Features Discovered

| # | Category | Feature | Description | Inputs | Outputs | Error Behavior | Discovered Via |
|---|---|---|---|---|---|---|---|
| **F-01** | Architecture | Expo Cross-Platform Runtime | Native iOS & Android runtime leveraging Expo SDK (managed/prebuild workflow) supporting offline execution, hardware GPS, push notifications, and filesystem. | Device runtime, OS permissions | Native app execution | Graceful permission request prompts | `ORIGINAL_REQUEST.md` § R2 |
| **F-02** | Auth & Session | Responder Authentication | Secure login for NGO staff and accredited volunteers via email/phone + password or OTP + NGO Organization Code. | `email`/`phone`, `password`/`otp`, `org_code` | Session JWT, Refresh Token, Responder Profile | 401 Unauthorized; displays localized error; preserves offline state | `ORIGINAL_REQUEST.md` § R2, `disaster.responder` model |
| **F-03** | Auth & Session | Secure Token & Key Storage | Device keychain/keystore integration using `expo-secure-store` to hold auth tokens and SQLCipher encryption passphrases. | Auth token, generated encryption key | Secure key reference | Device without secure hardware falls back to OS-level secure storage | Security Architecture Spec |
| **F-04** | Auth & Session | Biometric Quick Unlock | Fast PIN / Fingerprint / FaceID unlocking via `expo-local-authentication` allowing field responders quick app access in cold/harsh conditions without re-entering credentials. | Biometric prompt / PIN | App unlock / Decryption key release | Falls back to master password/PIN | Mobile Usability Spec |
| **F-05** | Storage | SQLCipher Encrypted SQLite Cache | Encrypted relational persistence using Expo SQLite + SQLCipher (AES-256-CBC) to store requests, needs, incidents, and outbox mutations at rest. | SQL queries, encryption passphrase | Encrypted local database records | Returns `SQLITE_NOTADB` / `AUTH_FAILED` if key is invalid; triggers secure re-auth | `ORIGINAL_REQUEST.md` § R2 |
| **F-06** | Feed & Triage | Assigned Requests Feed (List View) | Displays active emergency cases assigned to the authenticated responder or their team, showing triage badge, distance, headcount, and quick actions. | Cached SQLite requests, responder GPS location | Sorted list of incident cards | Shows empty state with "No active assignments" | `ORIGINAL_REQUEST.md` § R2 |
| **F-07** | Feed & Triage | Incident Geospatial Feed (Map View) | Interactive vector map displaying assigned requests and clustered disaster zones with severity-coded map pins and distance indicators. | Request coordinates, user coordinates, offline tile cache | Visual map with interactive pins & callouts | Pins outside map bounds handled via bounds recalculation | `ORIGINAL_REQUEST.md` § R2, `disaster.incident` |
| **F-08** | Feed & Triage | Haversine Distance Engine | Computes real-time great-circle distance between responder's current GPS fix and victim incident coordinates in kilometers/meters. | Responder Lat/Lng, Victim Lat/Lng | Distance ($d_{\text{km}}$, formatted string) | If GPS fix is unavailable, flags distance as "Unknown" / uses last known fix | `disaster_request.py` § `_haversine` |
| **F-09** | Feed & Triage | Multi-Factor Priority Ranking | Computes composite ordering score combining automated triage score ($0-100$) and Haversine distance, supporting multiple sorting profiles (Urgency First, Distance First, Balanced). | Triage score, Haversine distance, sort setting | Sorted request array | Defaults to `Triage Score DESC` | `ORIGINAL_REQUEST.md` § R2, R3 |
| **F-10** | Detail View | Incident Detail & Needs Breakdown | Comprehensive case view displaying victim contact (obfuscated/verified), household headcount, vulnerability tags (elderly, infants, pregnant, disabled), categorized needs, landmark description, and Plus Code. | `request_id` | Full incident dossier view | Missing fields render clear placeholder labels | `disaster.request`, `disaster.need` models |
| **F-11** | Navigation | External Navigation Handoff | Deep-link launch to native navigation apps (Google Maps, Apple Maps, OsmAnd, Waze) passing victim coordinates. | Victim `latitude`, `longitude`, `landmark` | Opens external turn-by-turn navigation | If external app fails, offers coordinates copy / web fallback | Mobile Field Usability |
| **F-12** | State Machine | Strict Status Transition FSM | Deterministic state machine governing allowed transitions: `assigned` $\rightarrow$ `acknowledged` $\rightarrow$ `en_route` $\rightarrow$ `on_scene` $\rightarrow$ `delivered`/`resolved` $\rightarrow$ `blocked`/`failed`. | Current status, Target status, Action context | Validated transition or rejection | Disallows invalid transitions; logs validation failure | `ORIGINAL_REQUEST.md` § R2 |
| **F-13** | State Machine | Blocked/Failed Reason Capture | Mandatory capture of failure reason codes (`ROAD_IMPASSABLE`, `VICTIM_RELOCATED`, `SECURITY_HAZARD`, `RESOURCE_DEPLETED`, `WEATHER_RESTRICTION`, `COMMUNICATION_LOST`, `OTHER`) and freeform notes. | Selected reason enum, text notes, timestamp | Enriched transition payload | Disallows transition without reason selection when transitioning to `blocked`/`failed` | `ORIGINAL_REQUEST.md` § R2 |
| **F-14** | State Machine | Transition Geolocation & Timestamp Tagging | Captures exact UTC timestamp and device GPS coordinates at the moment a status transition is triggered by the responder. | Current device clock, current GPS location | Geotagged transition payload | If GPS lock fails, records accuracy flag `gps_accuracy: null` with last known position | Audit Trail Requirement |
| **F-15** | Outbox Sync | Transactional Local Outbox Queue | Stores all offline state transitions in an encrypted `outbox_transitions` table with unique client-side UUIDs for guaranteed delivery and idempotency. | Status transition payload | Queued outbox entry (`sync_state = 'pending'`) | SQLite transaction rollback on write error | `ORIGINAL_REQUEST.md` § R2 |
| **F-16** | Outbox Sync | Automatic Network Drain Manager | Background and foreground sync worker monitoring network connectivity (`NetInfo`) that automatically drains pending outbox items in FIFO order when connectivity resumes. | Network state change (`online`), pending outbox records | Batch API sync request, updated sync state | Retries with exponential backoff on transient network failures | `ORIGINAL_REQUEST.md` § R2 |
| **F-17** | Outbox Sync | Idempotency & Conflict Resolution | Server-side deduplication using client transition UUIDs and timestamp monotonicity checks to resolve conflicts if a coordinator or another responder modified the ticket. | Transition UUID, timestamp, server version | 200 OK / 409 Conflict with latest server record | On 409 Conflict, updates local record to server truth and displays conflict notification | Distributed Sync Architecture |
| **F-18** | Push Alerts | Urgent Push Dispatch Handler | Listens for high-priority dispatch notifications via `expo-notifications`, displaying emergency heads-up banners and triggering distinctive audible/vibration alerts. | Push notification payload (`requestId`, `priority`) | System notification banner, badge increment | Background notifications stored in notification tray | `ORIGINAL_REQUEST.md` § R2 |
| **F-19** | Push Alerts | Push Notification Deep-Linking | Tapping a dispatch alert notification automatically navigates the responder directly to the associated Incident Detail screen. | Notification data payload (`requestId`) | Direct navigation to Incident Detail | If request not in local cache, initiates immediate background fetch | Mobile UX Standard |
| **F-20** | Profile & Ops | Responder Status & Availability Toggle | Allows responders to toggle their operational readiness (`available`, `deployed`, `offline`) and transmits status to coordinator dashboard. | Selected status, current GPS | Local profile update, queued status push | Queues update in outbox if offline | `disaster.responder` model |
| **F-21** | UI & Indicators | Offline Status Banner & Outbox Drawer | Persistent visual indicator showing connectivity status (Online/Offline) and pending outbox count, with a slide-over drawer allowing manual "Sync Now" trigger and sync log inspection. | Network state, Outbox pending count | Header badge, Outbox sync drawer | Shows failed sync items with retry buttons | Mobile Reliability UX |
| **F-22** | Localization | Multi-Language Support (i18n & RTL) | Complete UI translation into English (`en`), French (`fr`), Arabic (`ar`), Spanish (`es`) with full RTL (Right-to-Left) layout mirroring for Arabic. | Selected locale / device locale | Localized text strings and RTL/LTR layout | Falls back to English (`en`) for missing keys | `ORIGINAL_REQUEST.md` § Acceptance Criteria |
| **F-23** | Security | Secure Logout & Data Purge | Complete wipe of decrypted memory buffers, session tokens in SecureStore, and option for full local SQLite wipe on responder de-registration. | Logout action | Sanitized device state, return to Login | Prompts warning if un-synced outbox items exist | Security & PII Protection |

---

## 3. Technology Stack & Component Architecture

### Recommended Technology Stack

| Layer | Technology | Version / Package | Rationale |
|---|---|---|---|
| **Framework** | React Native | `0.74+` | Industry standard for performant native mobile apps. |
| **Tooling & Runtime** | Expo SDK | `SDK 51` or `SDK 52` | Robust cross-platform ecosystem with managed native modules and continuous OTA update capabilities. |
| **Navigation** | Expo Router / React Navigation | `v3` / `v6+` | Type-safe file-based or stack-based routing with deep-link support for push notification dispatch. |
| **Encrypted Database** | Expo SQLite with SQLCipher | `expo-sqlite` (`next`) | High-performance relational database with transparent 256-bit AES database encryption. |
| **Secure Key Store** | Expo SecureStore | `expo-secure-store` | Hardware-backed Keychain (iOS) and Keystore (Android) for storing encryption keys and JWTs. |
| **Biometric Auth** | Expo Local Authentication | `expo-local-authentication` | Fast PIN/FaceID/Fingerprint unlock in field scenarios. |
| **Network Monitor** | NetInfo | `@react-native-community/netinfo` | Accurate online/offline event listener and connection type detection (cellular vs wifi). |
| **Geospatial & GPS** | Expo Location | `expo-location` | Accurate GPS coordinates, distance tracking, and geofencing. |
| **Map Rendering** | MapLibre React Native / Expo Maps | `@maplibre/maplibre-react-native` | Offline vector map tile rendering with custom pin clustering. |
| **Push Notifications** | Expo Notifications | `expo-notifications` | Push notification token registration, foreground alerts, and background payload handling. |
| **Internationalization** | i18next + react-i18next | `i18next` / `react-i18next` | Multi-language translation dictionaries with RTL support. |

---

## 4. Encrypted Data Architecture & SQLCipher Schema

All local data is stored in an encrypted SQLite database using SQLCipher. The database encryption key is generated upon first app activation and stored securely in `expo-secure-store`.

### Relational Database Schema

```sql
-- Database Initialization with SQLCipher
PRAGMA key = 'ENCRYPTION_PASSPHRASE_FROM_SECURESTORE';
PRAGMA cipher_compatibility = 4;
PRAGMA kdf_iter = 64000;
PRAGMA cipher_page_size = 4096;

-- 1. Assigned Requests Table
CREATE TABLE IF NOT EXISTS requests (
    id INTEGER PRIMARY KEY,                      -- Backend Odoo disaster.request ID
    name TEXT NOT NULL UNIQUE,                   -- Reference (e.g., 'REQ/2026/00142')
    phone TEXT NOT NULL,                         -- Victim Phone
    latitude REAL NOT NULL,                      -- Latitude (digits: 10,7)
    longitude REAL NOT NULL,                     -- Longitude (digits: 10,7)
    plus_code TEXT,                              -- Open Location Code / Grid
    landmark_desc TEXT,                          -- Human landmark notes
    immediate_danger INTEGER NOT NULL DEFAULT 0, -- Boolean (1 = Life Threat)
    household_size INTEGER NOT NULL DEFAULT 1,   -- Headcount
    has_elderly INTEGER NOT NULL DEFAULT 0,      -- Boolean (65+)
    has_infants INTEGER NOT NULL DEFAULT 0,      -- Boolean (Infants/Children)
    has_pregnant INTEGER NOT NULL DEFAULT 0,     -- Boolean (Pregnant women)
    has_disabled INTEGER NOT NULL DEFAULT 0,     -- Boolean (Disabled / Medical)
    triage_score INTEGER NOT NULL DEFAULT 0,     -- Score (0 - 100)
    status TEXT NOT NULL,                        -- Current state in lifecycle
    incident_id INTEGER,                         -- Parent Clustered Incident ID
    incident_name TEXT,                          -- Incident Code (e.g., 'INC-001')
    organization_id INTEGER,                     -- NGO Organization ID
    assigned_at TEXT NOT NULL,                   -- ISO-8601 UTC timestamp
    updated_at TEXT NOT NULL,                    -- ISO-8601 UTC timestamp
    is_anonymized INTEGER NOT NULL DEFAULT 0,    -- PII anonymization flag
    raw_payload TEXT                             -- Complete JSON blob backup
);

-- Indexes for Fast Querying & Priority Ordering
CREATE INDEX IF NOT EXISTS idx_requests_status ON requests(status);
CREATE INDEX IF NOT EXISTS idx_requests_triage ON requests(triage_score DESC);
CREATE INDEX IF NOT EXISTS idx_requests_incident ON requests(incident_id);

-- 2. Request Needs Breakdown Table
CREATE TABLE IF NOT EXISTS request_needs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL,
    category TEXT NOT NULL,                      -- 'water', 'food', 'shelter', 'clothing', 'medical'
    food_storage_type TEXT DEFAULT 'non_perishable', -- 'non_perishable', 'daily', 'refrigerated'
    quantity_needed INTEGER DEFAULT 1,
    status TEXT DEFAULT 'unmet',                 -- 'unmet', 'partially_met', 'fulfilled'
    FOREIGN KEY(request_id) REFERENCES requests(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_needs_request ON request_needs(request_id);

-- 3. Clustered Incidents Table
CREATE TABLE IF NOT EXISTS incidents (
    id INTEGER PRIMARY KEY,                      -- Backend disaster.incident ID
    name TEXT NOT NULL UNIQUE,                   -- Incident Code (e.g. 'INC-084')
    latitude REAL NOT NULL,                      -- Cluster Center Latitude
    longitude REAL NOT NULL,                     -- Cluster Center Longitude
    landmark_desc TEXT,                          -- Zone landmark
    request_count INTEGER DEFAULT 1,             -- Total grouped submissions
    total_headcount INTEGER DEFAULT 1,           -- Cumulative victim count
    highest_triage_score INTEGER DEFAULT 0,      -- Peak triage severity
    active INTEGER DEFAULT 1
);

-- 4. Transactional Outbox Sync Queue Table
CREATE TABLE IF NOT EXISTS outbox_transitions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid TEXT NOT NULL UNIQUE,                   -- Client-generated UUID v4 for idempotency
    request_id INTEGER NOT NULL,                 -- Target disaster.request ID
    from_status TEXT NOT NULL,                   -- Status before transition
    to_status TEXT NOT NULL,                     -- Target status
    reason_code TEXT,                            -- Enum reason for blocked/failed
    notes TEXT,                                  -- Field notes / explanation
    latitude REAL,                               -- Geotagged Lat at transition
    longitude REAL,                              -- Geotagged Lng at transition
    gps_accuracy REAL,                           -- GPS Accuracy radius in meters
    captured_at TEXT NOT NULL,                   -- ISO-8601 UTC timestamp of action
    sync_state TEXT NOT NULL DEFAULT 'pending',   -- 'pending', 'in_flight', 'synced', 'failed'
    retry_count INTEGER NOT NULL DEFAULT 0,      -- Number of sync retry attempts
    last_error TEXT,                             -- Last HTTP / validation error
    created_at TEXT NOT NULL                     -- Record creation timestamp
);

CREATE INDEX IF NOT EXISTS idx_outbox_sync_state ON outbox_transitions(sync_state, captured_at ASC);

-- 5. Responder Profile & Session Metadata
CREATE TABLE IF NOT EXISTS responder_profile (
    id INTEGER PRIMARY KEY,                      -- Responder ID
    user_id INTEGER NOT NULL,                    -- Odoo User ID
    name TEXT NOT NULL,                          -- Full Name
    phone TEXT NOT NULL,                         -- Contact Phone
    org_id INTEGER NOT NULL,                     -- Organization ID
    org_name TEXT NOT NULL,                      -- Organization Name
    availability_status TEXT DEFAULT 'available',-- 'available', 'deployed', 'offline'
    capabilities TEXT DEFAULT 'general',         -- 'general', 'medical', 'cold_chain', 'search_rescue'
    last_sync_time TEXT                          -- ISO-8601 UTC of last successful pull
);

-- 6. Application Configuration & Key-Value Metadata
CREATE TABLE IF NOT EXISTS app_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

---

## 5. Geospatial & Priority Triage Engine

In the field, responders need dynamic prioritization that balances **critical life urgency** against **geographic proximity**.

### 5.1 Haversine Distance Formulation
Given responder coordinates $(\phi_1, \lambda_1)$ and victim request coordinates $(\phi_2, \lambda_2)$ in radians:

$$\Delta \phi = \phi_2 - \phi_1$$

$$\Delta \lambda = \lambda_2 - \lambda_1$$

$$a = \sin^2\left(\frac{\Delta \phi}{2}\right) + \cos(\phi_1) \cdot \cos(\phi_2) \cdot \sin^2\left(\frac{\Delta \lambda}{2}\right)$$

$$c = 2 \cdot \operatorname{atan2}\left(\sqrt{a}, \sqrt{1 - a}\right)$$

$$d = R \cdot c \quad \text{where } R = 6371.0\text{ km}$$

### 5.2 Priority Ranking Formulations
The app supports three dynamic ranking modes:

1. **Urgency-First (Default Emergency Mode)**:
   $$\text{Order by: } \text{triage\_score DESC}, \quad d_{\text{km}} \text{ ASC}$$
   *Guarantees immediate life threats (+50 pts) and vulnerable households are prioritized regardless of distance.*

2. **Distance-First (Rapid Sector Sweep Mode)**:
   $$\text{Order by: } d_{\text{km}} \text{ ASC}, \quad \text{triage\_score DESC}$$
   *Optimizes logistical delivery when moving house-to-house in a specific neighborhood.*

3. **Composite Weighted Tactical Rank**:
   $$\text{Score}_{\text{tactical}} = w_1 \cdot \text{triage\_score} - w_2 \cdot \min(d_{\text{km}}, 50.0)$$
   *Where $w_1 = 1.0$, $w_2 = 1.5$. High scores rank highest.*

```typescript
// Haversine & Sorting Engine Implementation Specification
export function calculateHaversineDistance(
  lat1: number,
  lon1: number,
  lat2: number,
  lon2: number
): number {
  const R = 6371.0; // Earth radius in km
  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLon = ((lon2 - lon1) * Math.PI) / 180;
  const radLat1 = (lat1 * Math.PI) / 180;
  const radLat2 = (lat2 * Math.PI) / 180;

  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos(radLat1) * Math.cos(radLat2) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return R * c;
}

export function sortRequests(
  requests: RequestRecord[],
  responderCoords: { lat: number; lng: number } | null,
  sortMode: 'urgency' | 'distance' | 'balanced' = 'urgency'
): (RequestRecord & { distanceKm: number | null })[] {
  const withDistance = requests.map((req) => ({
    ...req,
    distanceKm: responderCoords
      ? calculateHaversineDistance(responderCoords.lat, responderCoords.lng, req.latitude, req.longitude)
      : null,
  }));

  return withDistance.sort((a, b) => {
    if (sortMode === 'distance') {
      if (a.distanceKm === null) return 1;
      if (b.distanceKm === null) return -1;
      if (a.distanceKm !== b.distanceKm) return a.distanceKm - b.distanceKm;
      return b.triage_score - a.triage_score;
    } else if (sortMode === 'balanced') {
      const distA = a.distanceKm ?? 25;
      const distB = b.distanceKm ?? 25;
      const scoreA = a.triage_score - distA * 1.5;
      const scoreB = b.triage_score - distB * 1.5;
      return scoreB - scoreA;
    } else {
      // 'urgency' default
      if (b.triage_score !== a.triage_score) {
        return b.triage_score - a.triage_score;
      }
      const distA = a.distanceKm ?? 999;
      const distB = b.distanceKm ?? 999;
      return distA - distB;
    }
  });
}
```

---

## 6. Deterministic Finite State Machine (FSM)

The mobile app enforces a strict status lifecycle for each emergency request. Responders cannot jump illegally between states (e.g. from `assigned` straight to `resolved` without acknowledgment).

### 6.1 State Transition Diagram

```
                 +-------------------+
                 |     ASSIGNED      |
                 +-------------------+
                   |               |
         (Accept)  |               | (Reject/Unavailable)
                   v               v
           +---------------+   +---------------+
           | ACKNOWLEDGED  |   |    BLOCKED    |<----+
           +---------------+   +---------------+     |
                   |               |                 |
(Start Journey)    |               | (Retry)         | (Impassable /
                   v               |                 |  Breakdown /
           +---------------+       |                 |  Hostile)
           |   EN ROUTE    |<------+                 |
           +---------------+                         |
                   |                                 |
 (Arrive on Scene) |                                 |
                   v                                 |
           +---------------+                         |
           |   ON SCENE    |-------------------------+
           +---------------+
                   |
 (Deliver Supplies / Rescue)
                   v
           +---------------+
           |   RESOLVED    |
           |  / DELIVERED  |
           +---------------+
```

### 6.2 State Transition Matrix

| From State | Allowed Target State | Trigger Action | Mandatory Payload Requirements |
|---|---|---|---|
| `assigned` | `acknowledged` | **Accept Assignment** | Timestamp, GPS Fix |
| `assigned` | `blocked` | **Reject Assignment** | Reason Code, Notes, Timestamp |
| `acknowledged` | `en_route` | **Start Journey / En Route** | Timestamp, GPS Fix |
| `acknowledged` | `blocked` | **Abort Mission** | Reason Code, Notes, Timestamp |
| `en_route` | `on_scene` | **Arrived on Scene** | Timestamp, GPS Fix |
| `en_route` | `blocked` | **Report Obstacle / Delay** | Reason Code (`ROAD_IMPASSABLE`, etc.), Notes, GPS Fix |
| `on_scene` | `resolved` / `delivered` | **Complete / Deliver Relief** | Timestamp, GPS Fix, Fulfillment Summary |
| `on_scene` | `failed` / `blocked` | **Report Failure** | Reason Code (`VICTIM_RELOCATED`, `HAZARD`), Notes, GPS Fix |
| `blocked` | `en_route` | **Resume Journey (Retry)** | Timestamp, GPS Fix, Resolution Note |

### 6.3 Reason Codes Enumeration

| Reason Code | Label | Typical Operational Scenario |
|---|---|---|
| `ROAD_IMPASSABLE` | Road Blocked / Flood / Debris | Route washed out, collapsed bridge, landslide. |
| `VICTIM_RELOCATED` | Victim Evacuated / Not Found | Victim moved to emergency shelter before responder arrived. |
| `SECURITY_HAZARD` | Security Threat / Unsafe Area | Armed conflict, structural collapse risk, gas leak. |
| `RESOURCE_DEPLETED` | Insufficient Supplies on Vehicle | Responder ran out of clean water or trauma kits en route. |
| `WEATHER_RESTRICTION` | Severe Weather / Storm Surge | Heavy lightning, hurricane winds preventing movement. |
| `COMMUNICATION_LOST` | Unable to Contact Reporter | Phone offline and landmark description ambiguous. |
| `OTHER` | Other Operational Obstacle | Freeform notes mandatory. |

---

## 7. Offline Synchronization Protocol & Outbox Engine

### 7.1 Mutation Pipeline Flow

```
[Responder Taps Status Action]
             |
             v
[Validate Transition via Local FSM Engine]
   ├── Valid: Proceed
   └── Invalid: Reject & Show Error
             |
             v
[Atomic Local SQLite Transaction]
   ├── 1. Update `requests.status` (Optimistic Local UI Update)
   └── 2. Insert into `outbox_transitions` (UUID, timestamp, GPS, sync_state='pending')
             |
             v
[Emit Outbox Change Event]
             |
             v
[Sync Worker Evaluation]
   ├── If Online (`NetInfo.isConnected === true`):
   │     └── Trigger Background Outbox Drain
   └── If Offline:
         └── Remain in queue; increment badge in Offline Status Banner
```

### 7.2 Outbox Drain Protocol
When connectivity is restored, the `OutboxSyncManager` triggers the drain sequence:

1. **Query Pending Mutations**:
   `SELECT * FROM outbox_transitions WHERE sync_state IN ('pending', 'failed') ORDER BY captured_at ASC LIMIT 25;`
2. **Mark In-Flight**:
   `UPDATE outbox_transitions SET sync_state = 'in_flight' WHERE id IN (...);`
3. **HTTP POST to `/api/responder/sync-outbox`**:
   Payload contains array of transition objects with their unique `uuid` and `captured_at` timestamps.
4. **Process Response**:
   - **Success (200 OK)**:
     `UPDATE outbox_transitions SET sync_state = 'synced' WHERE uuid IN (...);` (or delete synced entries older than 48h).
   - **Conflict (409 Conflict)**:
     Server returns list of conflicted IDs (e.g. request reassigned by coordinator). The sync manager updates the local `requests` table to match server truth and creates a local conflict alert.
   - **Network Timeout / 5xx Server Error**:
     `UPDATE outbox_transitions SET sync_state = 'pending', retry_count = retry_count + 1, last_error = ... WHERE id IN (...);`
     Schedule retry with exponential backoff: $T_{\text{wait}} = \min(2^{\text{retry\_count}} \cdot 1000\text{ms} + \operatorname{rand}(0, 500), 60000\text{ms})$.

---

## 8. Push Notifications & Urgent Dispatch Alerts

### 8.1 Architecture & Token Registration
The app utilizes `expo-notifications` for real-time dispatch alerts.

1. **Permission & Token Generation**:
   On first authentication, app requests notification permissions:
   `const tokenData = await Notifications.getExpoPushTokenAsync();`
2. **Backend Registration**:
   `POST /api/responder/register-device` with `{ push_token: tokenData.data, platform: Platform.OS }`.
3. **Foreground Notification Handling**:
   Configured to display high-priority heads-up banners with emergency audio alerts when in foreground:
   ```typescript
   Notifications.setNotificationHandler({
     handleNotification: async () => ({
       shouldShowAlert: true,
       shouldPlaySound: true,
       shouldSetBadge: true,
     }),
   });
   ```

### 8.2 Push Notification Payload Schema

```json
{
  "to": "ExponentPushToken[xxxxxxxxxxxxxxxxxxxxxx]",
  "title": "EMERGENCY DISPATCH: Critical Incident #REQ/2026/00142",
  "body": "Immediate Life Threat (Score 90). 4 victims (1 infant, 1 elderly). 1.2km away.",
  "sound": "emergency_chime.wav",
  "priority": "high",
  "data": {
    "type": "URGENT_DISPATCH",
    "requestId": 142,
    "requestName": "REQ/2026/00142",
    "triageScore": 90,
    "latitude": 36.7525000,
    "longitude": 3.0588000,
    "immediateDanger": true
  }
}
```

### 8.3 Deep-Linking Dispatch Workflow
When a responder taps the notification:
1. `Notifications.addNotificationResponseReceivedListener` intercepts the response.
2. Extracts `data.requestId`.
3. Router navigates to `/requests/[id]`.
4. If the record is already in local SQLite, it renders instantaneously. If not, the app queries the local SQLite and triggers an opportunistic delta sync with the backend.

---

## 9. API Integration Endpoints & Payload Contracts

### 9.1 Authentication: `POST /api/responder/login`
- **Auth**: Public
- **Request Body**:
```json
{
  "login": "responder.algeria@redcrescent.org",
  "password": "SecurePassword123!",
  "org_code": "DZ-RC-01",
  "device_id": "9f8a3c42-e1d2-4b3c-9a4f-123456789abc"
}
```
- **Response (200 OK)**:
```json
{
  "success": true,
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "def50200...",
  "expires_in": 86400,
  "responder": {
    "id": 14,
    "name": "Yacine Brahimi",
    "phone": "+213 555 123 456",
    "org_id": 3,
    "org_name": "Algerian Red Crescent",
    "org_code": "DZ-RC-01",
    "capabilities": "medical",
    "availability_status": "available"
  }
}
```

---

### 9.2 Fetch Assigned Queue: `POST /api/responder/assigned`
- **Auth**: Bearer Token
- **Request Body**:
```json
{
  "since_timestamp": "2026-08-28T12:00:00Z"
}
```
- **Response (200 OK)**:
```json
{
  "success": true,
  "server_timestamp": "2026-08-28T13:30:00Z",
  "requests": [
    {
      "id": 142,
      "name": "REQ/2026/00142",
      "phone": "+213 555 987 654",
      "latitude": 36.7525,
      "longitude": 3.0588,
      "plus_code": "7FRX+8V Algiers",
      "landmark_desc": "Near Central Post Office, Blue Building 2nd Floor",
      "immediate_danger": true,
      "household_size": 4,
      "has_elderly": true,
      "has_infants": true,
      "has_pregnant": false,
      "has_disabled": false,
      "triage_score": 90,
      "status": "matched",
      "incident_id": 84,
      "incident_name": "INC-084",
      "assigned_at": "2026-08-28T13:15:00Z",
      "updated_at": "2026-08-28T13:20:00Z",
      "needs": [
        {
          "category": "water",
          "quantity_needed": 12,
          "food_storage_type": null,
          "status": "unmet"
        },
        {
          "category": "food",
          "quantity_needed": 4,
          "food_storage_type": "non_perishable",
          "status": "unmet"
        },
        {
          "category": "medical",
          "quantity_needed": 1,
          "food_storage_type": null,
          "status": "unmet"
        }
      ]
    }
  ]
}
```

---

### 9.3 Sync Outbox Transitions: `POST /api/responder/sync-outbox`
- **Auth**: Bearer Token
- **Request Body**:
```json
{
  "transitions": [
    {
      "uuid": "d4e5f6a7-b8c9-4012-a3b4-567890abcdef",
      "request_id": 142,
      "from_status": "matched",
      "to_status": "dispatched",
      "reason_code": null,
      "notes": "Departing logistics base with medical kit and water packs.",
      "latitude": 36.7512000,
      "longitude": 3.0565000,
      "gps_accuracy": 4.5,
      "captured_at": "2026-08-28T13:25:00Z"
    }
  ]
}
```
- **Response (200 OK)**:
```json
{
  "success": true,
  "synced_uuids": [
    "d4e5f6a7-b8c9-4012-a3b4-567890abcdef"
  ],
  "conflicts": []
}
```

---

### 9.4 Register Push Token: `POST /api/responder/register-device`
- **Auth**: Bearer Token
- **Request Body**:
```json
{
  "push_token": "ExponentPushToken[AbCdEf1234567890]",
  "platform": "android",
  "device_model": "Samsung Galaxy S22",
  "app_version": "1.0.0"
}
```
- **Response (200 OK)**:
```json
{
  "success": true,
  "registered": true
}
```

---

## 10. UI/UX Surface Architecture & Screen Flows

```
+-----------------------------------------------------------------------------------+
| 1. AUTH SCREEN           2. INCIDENT FEED          3. INCIDENT DETAIL             |
| [ Global Help Net ]      +-----------------------+ +----------------------------+ |
| Organization Code        |  FEED  |  MAP (5km)   | | < Back     REQ/2026/00142  | |
| [ DZ-RC-01        ]      +-----------------------+ | [ CRITICAL 90 ] [1.2 km]   | |
| Email / Phone            | [!] REQ/00142  90 PTS | | -------------------------- | |
| [ responder@ngo.org]     | 4 People (1 Inf, 1 Eld| | Headcount: 4 Affected      | |
| Password                 | 1.2km • 2 mins ago    | | Badges: [INFANT] [ELDERLY] | |
| [ **************** ]     | [ ACKNOWLEDGE ]       | | Needs:                     | |
| [ Login ]                | --------------------- | | - Water (12L) [UNMET]      | |
| [ Fingerprint Unlock ]   | [*] REQ/00139  65 PTS | | - Food (Non-Perish) [UNMET]| |
|                          | 2 People • 3.4km      | | - Medical Aid [UNMET]      | |
|                          | [ EN ROUTE ]          | | Landmark: Blue bldg 2nd Fl | |
|                          |                       | | [ START EN ROUTE ]         | |
|                          |                       | | [ REPORT BLOCKED / FAIL ]  | |
+--------------------------+-----------------------+------------------------------+ |
| 4. MAP VIEW              5. TRANSITION MODAL       6. OUTBOX DRAWER               |
| +----------------------+ | Update Status: BLOCKED  | Offline Outbox (2 Pending)   | |
| | (MapLibre Offline)   | | Reason:                 | ---------------------------- | |
| |  [90] (Critical Pin) | | [*] Road Impassable     | 1. REQ/00142 -> En Route     | |
| |       \              | | [ ] Security Hazard     |    Captured: 13:25:00 UTC    | |
| |        (You)         | | [ ] Victim Relocated    |    Status: [ PENDING ]       | |
| |       /              | | Field Notes:            | 2. REQ/00138 -> Resolved     | |
| |  [45] (Medium Pin)   | | [ Landslide on Ave 5 ]  |    Captured: 13:10:00 UTC    | |
| |                      | | [ SUBMIT STATUS ]       |    Status: [ RETRYING ]      | |
| +----------------------+ +-------------------------+ | [ SYNC NOW ]               | |
+-----------------------------------------------------------------------------------+
```

---

## 11. Edge Cases & Boundary Conditions Matrix

| # | Feature / Subsystem | Edge Case Scenario | Expected System Behavior & Mitigation |
|---|---|---|---|
| **E-01** | Offline Storage | Device rebooted in offline disaster zone with no cell network. | App initializes using local SQLCipher SQLite cache. Prompts biometric PIN. Loads all cached requests and pending outbox queue without network. |
| **E-02** | FSM State Machine | Responder attempts to jump status from `assigned` directly to `resolved`. | FSM validator rejects action with UI alert: "Invalid status transition. You must acknowledge and mark en route first." |
| **E-03** | FSM State Machine | Responder selects `blocked` or `failed` but leaves Reason Code unselected. | Form validation blocks submission; highlights Reason dropdown with "Reason code is required to report blockage or failure." |
| **E-04** | Outbox Sync | Multiple status transitions for same request queued while offline (`ack` $\rightarrow$ `en_route` $\rightarrow$ `on_scene` $\rightarrow$ `resolved`). | Outbox preserves strict chronological ordering (`ORDER BY captured_at ASC`). Sync manager sends all intermediate states in sequence so audit log in backend is complete. |
| **E-05** | Outbox Sync | Server has reassigned request to another team while responder was offline. | Server returns `409 Conflict` on sync. Client marks outbox item as conflict-resolved, updates local status to new server state, and notifies responder with modal: "Ticket #REQ-xxx was reassigned by Dispatch." |
| **E-06** | Outbox Sync | Network drops mid-flight during multi-item outbox synchronization. | Outbox transitions remain marked as `pending` / `in_flight`. Next sync attempt safely re-sends using client `uuid` idempotency keys, avoiding duplicate backend state transitions. |
| **E-07** | Geospatial Engine | GPS sensor disabled, denied permission, or inside deep bunker. | App uses last cached GPS fix, displays a warning badge: "GPS Unavailable (Using Cached Location)", and falls back to sorting primarily by triage score. |
| **E-08** | Clock Skew | Responder's device clock is altered or drifted by +2 hours. | Outbox payload captures both device `captured_at` and monotonicity sequence number; backend normalizes timestamps against server receipt window to prevent audit corruption. |
| **E-09** | Security & PII | Responder loses physical device in disaster area. | Data-at-rest is encrypted with SQLCipher (AES-256). Without device PIN/Biometrics, SQLite file cannot be read. Session token in SecureStore expires automatically. |
| **E-10** | Map Navigation | No internet connection to download live Google Maps or Mapbox vector tiles. | App utilizes pre-bundled/pre-cached offline PMTiles / vector style package. If external navigation app is tapped, passes raw lat/lng coordinates to native navigation (e.g. Apple/Google Maps offline maps). |
| **E-11** | Battery Saver | OS aggressively kills background tasks in Low Power Mode. | NetInfo foreground listener immediately triggers outbox drain as soon as user opens app, ensuring no mutations stay stagnant when foregrounded. |
| **E-12** | Localization | Responder switches language to Arabic (`ar`) in active session. | UI dynamically flips to Right-to-Left (RTL) mode (`I18nManager.forceRTL(true)`), changes typography, and updates all labels without requiring app re-login. |

---

## 12. Security, Privacy & PII Compliance

1. **Data-at-Rest Encryption**:
   - `expo-sqlite` database encrypted via SQLCipher with 256-bit AES-CBC encryption.
   - Encryption key derived and stored exclusively in `expo-secure-store`.
2. **Data-in-Transit Encryption**:
   - Mandatory TLS 1.3 for all REST API endpoints.
3. **PII Minimization**:
   - Victim phone numbers obfuscated on non-essential views (`+213 *** *** 456`).
   - Exact victim coordinates and names subject to backend 30-day anonymization cron policy (`disaster.audit.log`).
4. **Audit Logging**:
   - Every status transition recorded with responder ID, GPS fix, timestamp, and device info.

---

## 13. Test Verification Criteria & Acceptance Plan

| Test ID | Category | Test Scenario | Acceptance Criteria |
|---|---|---|---|
| **TEST-01** | Unit | Haversine Distance Calculation | `calculateHaversineDistance(36.75, 3.05, 36.76, 3.06)` matches expected distance within $\pm 0.01\text{ km}$. |
| **TEST-02** | Unit | Priority Sorting Order | Array with mixed triage scores ($90, 45, 100$) and distances ($10\text{km}, 1\text{km}, 5\text{km}$) correctly sorts Score 100 first in Urgency mode. |
| **TEST-03** | Unit | FSM Transition Rules | Valid transitions (`assigned` $\rightarrow$ `acknowledged`) return `true`; invalid transitions (`assigned` $\rightarrow$ `resolved`) throw `InvalidStateTransitionError`. |
| **TEST-04** | Unit | Reason Code Requirement | FSM transition to `blocked` without `reason_code` throws `MissingReasonCodeError`. |
| **TEST-05** | Storage | SQLCipher Database Encryption | Reading raw SQLite `.db` file without SQLCipher key produces `file is not a database` error. |
| **TEST-06** | Integration | Offline Status Transition & Outbox Queue | In offline mode (`NetInfo` mocked offline), changing status updates local SQLite and creates 1 pending outbox row. |
| **TEST-07** | Integration | Outbox Network Drain & Idempotency | Toggling network online drains all pending outbox transitions via POST `/api/responder/sync-outbox`. Submitting same payload twice results in 0 duplicate records. |
| **TEST-08** | Integration | Conflict Handling (409) | Server returning 409 Conflict triggers local update to server status and displays notification modal. |
| **TEST-09** | E2E | Push Notification Deep-Link | Simulating push notification click with `requestId: 142` directly opens Incident Detail view for #142. |
| **TEST-10** | Localization | RTL Layout Switching | Switching to Arabic (`ar`) renders RTL alignment and Arabic translations across all cards and forms. |

---

*Report compilation verified and authored by Specification Miner for R2: Field Responder Surface.*
