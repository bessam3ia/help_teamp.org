# R3: Backend & Logistics Engine Technical Specification Report
**Project:** Global Disaster Response Coordination Platform ("Global Help Network")  
**Module / Subsystem:** R3 — Odoo 18/19 Custom Module (`disaster_coordination`), FastAPI/Redis Surge Buffer Proxy & Multi-Provider SMS Gateway  
**Date:** 2026-08-28  
**Integrity Mode:** Development  
**Author:** Specification Miner (Teamwork Subagent)

---

## 1. Executive Summary & Architectural Overview

The **R3: Backend & Logistics Engine** serves as the central orchestration, data storage, dispatch intelligence, and inventory management backbone for the Global Disaster Response Coordination Platform. It addresses the critical challenge of managing catastrophic surges in emergency assistance requests from victims worldwide while providing robust coordination tools for NGOs, field volunteers, and emergency agencies.

```
                              +-------------------------------------------------------------+
                              |                   INGESTION SURGE BOUNDARY                  |
                              +-------------------------------------------------------------+
                                       |                                           |
                         [PWA / Mobile REST API Traffic]              [Telecom SMS Gateway / Webhook]
                         (High-concurrency JSON requests)             (Twilio / SMPP / Direct HTTP / Mock)
                                       |                                           |
                                       +--------------------+----------------------+
                                                            |
                                                            v
                                            +--------------------------------+
                                            |   FastAPI Surge Proxy (ASGI)   |
                                            |   - Rate Limiter (Token Bucket)|
                                            |   - libphonenumber E.164 parser|
                                            |   - Payload Pydantic Validator |
                                            +--------------------------------+
                                                            |
                                                            v
                                            +--------------------------------+
                                            |      Redis Ingestion Buffer    |
                                            |    (Stream: disaster_stream)   |
                                            |    (DLQ: disaster_dlq)         |
                                            +--------------------------------+
                                                            |
                                                  (Async Consumer Worker)
                                                            |
                                                            v
+---------------------------------------------------------------------------------------------------------+
|                                    ODOO 18/19 ERP BACKEND CORE ENGINE                                   |
|                                       (Module: disaster_coordination)                                   |
+---------------------------------------------------------------------------------------------------------+
|                                                                                                         |
|  +-----------------------------+   +-----------------------------+   +-------------------------------+  |
|  |    Core Data Models         |   |    Automated Triage Engine  |   | Spatial/Temporal Cluster      |  |
|  | - disaster.request          |   | - 0-100 Priority Scoring    |   | - 150m Radius Haversine       |  |
|  | - disaster.request.need     |   | - +50 Life Threat Danger    |   | - 3-Hour Time Window          |  |
|  | - disaster.incident         |   | - Vulnerable Member Weights |   | - Auto Centroid Recalculation |  |
|  | - disaster.responder        |   | - Need Category Urgencies   |   +-------------------------------+  |
|  | - disaster.organization     |   | - Stale Check-in Penalty    |                                      |
|  | - disaster.resource         |   +-----------------------------+   +-------------------------------+  |
|  | - disaster.audit.log        |                                     | Privacy & Multi-Tenancy       |  |
|  +-----------------------------+   +-----------------------------+   | - Multi-Org Record Rules      |  |
|                                    | Coordinator Dashboards      |   | - 30-Day PII Auto-Anonymize   |  |
|                                    | - Priority Kanban Board     |   |   (SHA256 Hash + 2-dec Fuzz)  |  |
|                                    | - Incident Cluster Map      |   +-------------------------------+  |
|                                    | - Supply / Demand Analytics |                                      |
|                                    +-----------------------------+                                      |
+---------------------------------------------------------------------------------------------------------+
                                       ^                                           ^
                                       |                                           |
                         [Field Responder SQLite Sync]               [Public Information Layer]
                         (Assigned Queues & Status Outbox)           (Shelters, Water Points, Hazards)
```

---

## 2. Features Discovered

| # | Category | Feature | Description | Inputs | Outputs | Error Behavior | Discovered Via |
|---|----------|---------|-------------|--------|---------|----------------|----------------|
| 1 | Odoo Model | `disaster.request` Data Model | Core model storing individual disaster emergency reports with triage scores, geo-coordinates, household headcount, vulnerability indicators, and assignment lifecycle status. | Phone, Lat/Lng, Landmark, Danger flag, Headcount, Vulnerability booleans, Needs relation | Record ID, Reference Sequence (`REQ/YYYY/XXXXX`), Triage Score | Rejects missing phone/lat/lng; raises ValidationError on invalid coordinates | `disaster_request.py`, `ORIGINAL_REQUEST.md` |
| 2 | Odoo Model | `disaster.request.need` Data Model | Child model categorizing specific aid items requested (Water, Food, Shelter, Clothing, Medical) with storage specifics (Non-perishable, Daily, Refrigerated cold-chain). | `request_id`, `category`, `food_storage_type`, `quantity_needed` | Need line record linked to parent request | Cascade deletes with request; defaults food storage to `non_perishable` | `disaster_need.py`, `ORIGINAL_REQUEST.md` |
| 3 | Odoo Model | `disaster.incident` Cluster Model | Groups co-located, concurrent emergency requests into a single operational incident zone to prevent redundant responder dispatches. | Center Lat/Lng, Landmark, One2many `request_ids` | Incident Code (`INC/YYYY/XXXXX`), aggregate headcount, request count, peak triage score | Auto-generates sequence; recomputes stats on child change | `disaster_incident.py`, `ORIGINAL_REQUEST.md` |
| 4 | Odoo Model | `disaster.responder` Data Model | Tracks field relief workers, volunteers, contact information, vehicle/capability specializations, deployment status, and assigned cases. | Name, Phone, `employee_id`, `organization_id`, `availability_status`, `capabilities` | Responder profile, assigned request queue | Required organization; validates phone formatting | `disaster_responder.py`, `ORIGINAL_REQUEST.md` |
| 5 | Odoo Model | `disaster.organization` Data Model | Represents participating relief NGOs, Red Cross/Crescent chapters, governmental agencies, and mutual aid networks. | Name, Code, Contact email/phone, `company_id` | Organization entity linked to responders & resources | Unique code constraint; multi-company binding | `disaster_organization.py`, `ORIGINAL_REQUEST.md` |
| 6 | Odoo Model | `disaster.resource` Inventory Model | Tracks real-time emergency supply stockpiles (water liters, cold-chain packs, tents, trauma kits) per organization and depot location. | Name, `organization_id`, `category`, `quantity_on_hand`, `quantity_allocated`, `has_cold_chain_capacity` | Available quantity (`on_hand - allocated`), inventory balance | Prevents negative stock allocations; raises warning on stock exhaustion | `disaster_resource.py`, `ORIGINAL_REQUEST.md` |
| 7 | Odoo Model | `disaster.audit.log` & Privacy Model | Audit trail for operational tracking, compliance, and PII anonymization lifecycle events. | `request_id`, `action`, `performed_by`, `timestamp` | Immutable audit entry | System-only create permissions; prevents unlinking | `disaster_audit_log.py`, `ORIGINAL_REQUEST.md` |
| 8 | Intelligence | Automated Triage Scoring Engine | Mathematical scoring function computing a 0-100 priority score prioritizing immediate life threats (+50), vulnerable family members (+10 each), categorized needs, headcount, and unconfirmed elapsed time (+5/hr). | `immediate_danger`, `vulnerable` flags, `household_size`, `needs`, `last_checkin_time` | Integer `triage_score` clamped strictly between 0 and 100 | Handles null timestamps gracefully; defaults to 0 on empty input | `disaster_request.py:53-75`, `ORIGINAL_REQUEST.md` |
| 9 | Intelligence | Spatiotemporal Clustering Algorithm | Auto-groups incoming requests within 150 meters and 3 hours into existing incident zones using Haversine distance, recalculating centroid coordinates dynamically. | Request `latitude`, `longitude`, `create_date` | Assigned `incident_id`, updated incident centroid & aggregate headcount | Creates new incident if no active cluster matches within 150m / 3h | `disaster_request.py:76-107`, `ORIGINAL_REQUEST.md` |
| 10 | Security | Multi-Organization Segregation | Odoo `ir.rule` security record rules restricting NGO personnel to viewing and managing only their assigned organization/company cases, with manager global view. | User company/organization context, request `organization_id` | Filtered recordsets in ORM queries | AccessError raised on cross-organization unauthorized access attempts | `disaster_organization.py`, `ORIGINAL_REQUEST.md` |
| 11 | Compliance | 30-Day PII Auto-Anonymization Cron | Scheduled cron job running daily to anonymize phone numbers with SHA256 hashes, fuzz coordinates to 2 decimals (~1.1km), and redact landmarks for requests resolved >30 days ago. | Scheduled trigger (`ir.cron`), `status == 'resolved'`, `write_date <= now() - 30d` | Obfuscated phone, rounded coordinates, `is_anonymized = True`, audit log | Idempotent; skips already-anonymized records | `disaster_audit_log.py:16-40`, `ORIGINAL_REQUEST.md` |
| 12 | UI / UX | Coordinator Kanban Board | Interactive Kanban view grouped by status (`reported`, `matched`, `dispatched`, `resolved`, `stale`) with high-priority danger visual badges and quick dispatch controls. | `disaster.request` records | Kanban interface with status columns and triage cards | Highlights `immediate_danger` cards in red (`bg-danger`) | `views/disaster_request_views.xml:66-91` |
| 13 | UI / UX | Spatial Incident Map View | Interactive geographic view displaying request pins and incident cluster zones color-coded by triage severity. | Request coordinates, incident centroids | Map interface with clickable markers and popup info | Falls back to Plus Code / text coordinates if map layer fails | `views/menu_views.xml`, `README.md` |
| 14 | UI / UX | Demand & Logistics Analytics | Aggregated pivot and graph dashboards displaying need categories (water, food, medical) vs regional availability to identify supply deficits. | Need items, resource quantities, incident locations | Demand vs Inventory deficit pivot charts | Renders empty data gracefully when no requests exist | `views/menu_views.xml`, `ORIGINAL_REQUEST.md` |
| 15 | Proxy / Buffer | FastAPI Ingestion Gateway | Asynchronous high-throughput ASGI microservice receiving REST JSON emergency submissions and buffering them into Redis streams at up to 50,000 req/sec. | REST `POST /api/v1/request/submit` JSON payload | HTTP 202 Queued response with tracking UUID and queue position | Returns HTTP 422 on schema violation; HTTP 429 on rate limit exceeded | `README.md:27-29,49`, `ORIGINAL_REQUEST.md` |
| 16 | Proxy / Buffer | Redis Surge Buffer & Rate Limiter | In-memory Redis stream (`disaster_stream`) and sliding-window rate limiter protecting downstream Odoo ERP from traffic surges. | Inbound validated JSON payloads, client IP / phone | Stream message ID, Redis queue metrics | Drops or queues excessive requests; routes malformed data to DLQ | `README.md:27-29`, `ORIGINAL_REQUEST.md` |
| 17 | Proxy / Buffer | Async Batch Sync Worker | Background consumer daemon draining Redis buffer in configurable batches (e.g. 50-100 records) and upserting into Odoo via XML-RPC / JSON-RPC / REST. | Redis stream entries | Created Odoo `disaster.request` records and reference codes | Retries with exponential backoff on Odoo connection failure; routes to DLQ | `api_controller.py`, `ORIGINAL_REQUEST.md` |
| 18 | API | Field Responder Outbox Sync Endpoint | Authenticated REST/JSON endpoint (`/api/responder/assigned` and `/api/responder/status-update`) for mobile app offline queue synchronization. | Bearer Token, User ID, mutation payload `[request_id, new_status, timestamp]` | Success confirmation, updated request queue | HTTP 401 Unauthorized for invalid token; HTTP 404 for invalid request ID | `api_controller.py:108-138`, `syncService.ts` |
| 19 | Telecom / SMS | Multi-Country SMS Ingestion Webhook | Inbound telecom webhook (`POST /api/sms/webhook`) parsing compact `HELP|LOC:...` payloads from GSM SMS/USSD networks. | SMS body string (`HELP|LOC:lat,lng|DANGER:1|...`), Sender MSISDN | Created `disaster.request`, HTTP 200 JSON with reference code | Returns HTTP 400 `INVALID_FORMAT` if `HELP|` delimiter is missing | `api_controller.py:64-106`, `smsFallback.js` |
| 20 | Telecom / SMS | `libphonenumber` International Normalizer | Multi-country E.164 phone number parser, formatter, and carrier validator supporting +1, +33, +213, +34, +20, +90, etc. | Raw phone string, optional default country ISO code | Standardized E.164 string (e.g. `+213661123456`), validity boolean | Catches `NumberParseException` and marks phone as unverified raw | `ORIGINAL_REQUEST.md:39`, `api_controller.py` |
| 21 | Telecom / SMS | Multi-Provider SMS Adapters (Strategy Pattern) | Extensible SMS provider interface supporting Twilio, SMPP (direct telecom binary link), Generic HTTP webhooks, and Mock simulator. | Target phone, outbound message text, provider credentials | Provider message SID / delivery receipt | Falls back to secondary provider or logs failure on carrier reject | `ORIGINAL_REQUEST.md:24`, `smsFallback.js` |
| 22 | Telecom / SMS | Outbound Automated SMS Dispatcher | Generates automated transactional SMS confirmations (Receipt acknowledgement with Ref/Score, Responder En Route notification). | Request record, responder contact, status transition event | Sent SMS message via configured provider adapter | Non-blocking background dispatch; logs failures without failing request | `ORIGINAL_REQUEST.md:24`, `api_controller.py` |

---

## 3. Detailed Data Schemas

### 3.1. `disaster.request` (Emergency Request)
| Field Name | Type | Constraints / Attributes | Description |
|------------|------|--------------------------|-------------|
| `id` | Integer | Primary Key | Odoo internal unique identifier |
| `name` | Char | Required, Readonly, Sequence `REQ/%(year)s/%(month)s/%(day)s/` | Human-readable tracking reference (e.g. `REQ/2026/08/00042`) |
| `phone` | Char | Required, Index | Reporter contact phone number (E.164 standardized) |
| `phone_hash` | Char | Readonly, Index | SHA-256 masked hash generated on 30-day anonymization |
| `latitude` | Float | Required, Digits=(10, 7) | Latitude in decimal degrees (-90.0 to +90.0) |
| `longitude` | Float | Required, Digits=(10, 7) | Longitude in decimal degrees (-180.0 to +180.0) |
| `plus_code` | Char | Optional | Open Location Code / Plus Code (e.g. `7GXHX222+XX`) |
| `landmark_desc` | Text | Optional | Text description of surroundings, building name, or cross street |
| `immediate_danger`| Boolean| Default=False, Index | High-priority life threat flag (entrapment, flood water rising, severe bleeding) |
| `household_size` | Integer| Default=1 | Number of affected people in the immediate household |
| `has_elderly` | Boolean| Default=False | Vulnerable indicator: elderly individuals (age 65+) |
| `has_infants` | Boolean| Default=False | Vulnerable indicator: infants / toddlers (age 0-2) |
| `has_pregnant` | Boolean| Default=False | Vulnerable indicator: pregnant women |
| `has_disabled` | Boolean| Default=False | Vulnerable indicator: mobility impaired / chronic medical dependency |
| `need_ids` | One2many -> `disaster.request.need` | `ondelete='cascade'` | Categorized supply and assistance needs lines |
| `incident_id` | Many2one -> `disaster.incident` | Index | Clustered parent incident zone within 150m & 3h |
| `responder_id` | Many2one -> `disaster.responder`| Index | Assigned field volunteer / emergency worker |
| `organization_id`| Many2one -> `disaster.organization`| Index, Multi-tenant | Assigned NGO / Relief agency |
| `company_id` | Many2one -> `res.company` | Default=current_company | Odoo multi-company segregation key |
| `status` | Selection | Default='reported', Tracking=True | `['reported', 'triaged', 'matched', 'dispatched', 'en_route', 'delivered', 'resolved', 'failed', 'stale']` |
| `triage_score` | Integer | Computed, Stored, Index | Automated urgency score (0 to 100) |
| `last_checkin_time`| Datetime | Default=now | Timestamp of last confirmed victim status heartbeat |
| `is_anonymized` | Boolean | Default=False, Index | PII data protection compliance flag |
| `resolution_notes`| Text | Optional | Notes recorded by responder upon delivery or resolution |
| `create_date` | Datetime | Readonly, System | Initial submission timestamp |
| `write_date` | Datetime | Readonly, System | Last update timestamp |

### 3.2. `disaster.request.need` (Categorized Aid Item)
| Field Name | Type | Constraints / Attributes | Description |
|------------|------|--------------------------|-------------|
| `id` | Integer | Primary Key | Odoo internal unique identifier |
| `request_id` | Many2one -> `disaster.request` | Required, `ondelete='cascade'` | Parent emergency request |
| `category` | Selection | Required, Index | `['water', 'food', 'shelter', 'clothing', 'medical', 'search_rescue']` |
| `food_storage_type`| Selection | Default='non_perishable' | `['non_perishable', 'daily', 'refrigerated']` |
| `quantity_needed` | Integer | Default=1 | Estimated number of kits / rations / liters needed |
| `urgency_weight` | Float | Computed | Category weight applied to triage calculation |
| `status` | Selection | Default='unmet' | `['unmet', 'partially_met', 'fulfilled']` |

### 3.3. `disaster.incident` (Spatiotemporal Cluster)
| Field Name | Type | Constraints / Attributes | Description |
|------------|------|--------------------------|-------------|
| `id` | Integer | Primary Key | Odoo internal unique identifier |
| `name` | Char | Required, Sequence `INC/%(year)s/%(month)s/%(day)s/` | Cluster zone tracking code (e.g. `INC/2026/08/00012`) |
| `latitude` | Float | Required, Digits=(10, 7) | Calculated centroid center latitude |
| `longitude` | Float | Required, Digits=(10, 7) | Calculated centroid center longitude |
| `landmark_desc` | Char | Optional | Primary landmark or district identifier for the cluster zone |
| `request_ids` | One2many -> `disaster.request` | `inverse_name='incident_id'` | Grouped child requests within 150m and 3 hours |
| `request_count` | Integer | Computed, Stored | Total number of individual submissions grouped |
| `total_headcount` | Integer | Computed, Stored | Sum of all `household_size` across member requests |
| `highest_triage_score`| Integer | Computed, Stored | Peak triage score among all grouped member requests |
| `incident_status` | Selection | Default='active' | `['active', 'responding', 'contained', 'closed']` |
| `active` | Boolean | Default=True, Index | Cluster active lifecycle toggle |
| `organization_id`| Many2one -> `disaster.organization` | Optional | Primary coordinating NGO assigned to this zone |

### 3.4. `disaster.responder` (Field Responder / Volunteer)
| Field Name | Type | Constraints / Attributes | Description |
|------------|------|--------------------------|-------------|
| `id` | Integer | Primary Key | Odoo internal unique identifier |
| `name` | Char | Required | Responder full name |
| `phone` | Char | Required | Contact telephone / mobile number |
| `employee_id` | Many2one -> `hr.employee` | Optional | Link to internal HR employee profile |
| `user_id` | Many2one -> `res.users` | Optional | Link to Odoo / Mobile App authentication user |
| `organization_id`| Many2one -> `disaster.organization`| Required | Affiliated NGO / Relief organization |
| `company_id` | Many2one -> `res.company` | Default=current_company | Multi-company segregation key |
| `availability_status`| Selection | Default='available' | `['available', 'deployed', 'en_route', 'rest', 'offline']` |
| `capabilities` | Selection | Default='general' | `['general', 'medical', 'cold_chain', 'search_rescue', 'water_purification']` |
| `current_lat` | Float | Digits=(10, 7) | Telemetry latitude from mobile app GPS |
| `current_lng` | Float | Digits=(10, 7) | Telemetry longitude from mobile app GPS |
| `assigned_request_ids`| One2many -> `disaster.request`| `inverse_name='responder_id'`| Queue of currently assigned emergency requests |

### 3.5. `disaster.organization` (Relief Agency / NGO)
| Field Name | Type | Constraints / Attributes | Description |
|------------|------|--------------------------|-------------|
| `id` | Integer | Primary Key | Odoo internal unique identifier |
| `name` | Char | Required | Organization title (e.g. "Red Cross District 4") |
| `code` | Char | Required, Unique | Short identifier code (e.g. "RC-D4") |
| `company_id` | Many2one -> `res.company` | Required | Link to Odoo legal entity / company |
| `contact_email` | Char | Optional | Primary operations email |
| `contact_phone` | Char | Optional | 24/7 Operations dispatch hotline |
| `responder_ids` | One2many -> `disaster.responder`| `inverse_name='organization_id'`| Roster of active responders |
| `resource_ids` | One2many -> `disaster.resource` | `inverse_name='organization_id'`| Stockpiles and inventory depots |

### 3.6. `disaster.resource` (Relief Inventory Stockpile)
| Field Name | Type | Constraints / Attributes | Description |
|------------|------|--------------------------|-------------|
| `id` | Integer | Primary Key | Odoo internal unique identifier |
| `name` | Char | Required | Resource item title (e.g. "Potable Water Jerrycans 10L") |
| `organization_id`| Many2one -> `disaster.organization`| Required | Owner NGO / agency |
| `company_id` | Many2one -> `res.company` | Default=current_company | Multi-company segregation key |
| `category` | Selection | Required | `['water', 'food_non_perishable', 'food_refrigerated', 'shelter', 'medical', 'clothing', 'rescue_equipment']` |
| `quantity_on_hand`| Integer / Float | Default=0 | Physical stock available in depot |
| `quantity_allocated`| Integer / Float| Default=0 | Stock committed to dispatched cases |
| `quantity_available`| Integer / Float| Computed | `quantity_on_hand - quantity_allocated` |
| `has_cold_chain_capacity`| Boolean| Default=False | Indicates refrigerated food or temperature-sensitive pharma capability |

### 3.7. `disaster.audit.log` (Audit Trail & Anonymization Log)
| Field Name | Type | Constraints / Attributes | Description |
|------------|------|--------------------------|-------------|
| `id` | Integer | Primary Key | Odoo internal unique identifier |
| `request_id` | Many2one -> `disaster.request` | `ondelete='cascade'` | Target request record |
| `action` | Char | Required | Description of action (e.g. "PII Anonymized via 30-Day Cron") |
| `performed_by` | Char | Default='System' | User name or system process identifier |
| `timestamp` | Datetime | Default=now | Execution timestamp |
| `details` | Text | Optional | JSON or text representation of changes |

---

## 4. Mathematical Formulations & Algorithms

### 4.1. Automated Triage Engine Formulation
The triage engine calculates an integer priority score $P \in [0, 100]$ using a multi-factor weighted additive model:

$$P = \text{clamp}\left(0, 100, S_{\text{danger}} + S_{\text{vulnerable}} + S_{\text{needs}} + S_{\text{headcount}} + S_{\text{stale}}\right)$$

#### Component Breakdown:

1. **Immediate Danger Score ($S_{\text{danger}}$)**:
   $$S_{\text{danger}} = \begin{cases} 50, & \text{if } \text{immediate\_danger} = \text{True} \\ 0, & \text{otherwise} \end{cases}$$

2. **Vulnerability Score ($S_{\text{vulnerable}}$)**:
   $$S_{\text{vulnerable}} = 10 \cdot \left(\mathbb{I}_{\text{elderly}} + \mathbb{I}_{\text{infants}} + \mathbb{I}_{\text{pregnant}} + \mathbb{I}_{\text{disabled}}\right)$$
   Where $\mathbb{I}_x \in \{0, 1\}$ are binary vulnerability flags. Maximum score: $40$ points.

3. **Needs Urgency Score ($S_{\text{needs}}$)**:
   $$S_{\text{needs}} = \min\left(25, \sum_{n \in \text{Needs}} W(n)\right)$$
   Where the weight table $W(n)$ is defined as:
   - $W(\text{medical}) = 15$ points
   - $W(\text{water}) = 10$ points
   - $W(\text{shelter}) = 8$ points
   - $W(\text{food}_{\text{refrigerated}}) = 8$ points
   - $W(\text{food}_{\text{non\_perishable}}) = 5$ points
   - $W(\text{clothing}) = 3$ points

4. **Household Headcount Factor ($S_{\text{headcount}}$)**:
   $$S_{\text{headcount}} = \min(20, 2 \cdot \text{household\_size})$$

5. **Stale Check-in Penalty ($S_{\text{stale}}$)**:
   If $(\text{now} - \text{last\_checkin\_time}) > 2\text{ hours}$:
   $$S_{\text{stale}} = \min\left(20, \left\lfloor 5 \cdot \frac{\Delta t_{\text{seconds}}}{3600}\right\rfloor\right)$$
   Else:
   $$S_{\text{stale}} = 0$$

6. **Clamping & Invariants**:
   $$\text{clamp}(0, 100, x) = \max(0, \min(100, x))$$
   - Invariant 1: Any request with `immediate_danger = True` will receive $P \ge 50$.
   - Invariant 2: A family of 4 with an infant, medical need, and immediate danger will score:
     $$50 (\text{danger}) + 10 (\text{infant}) + 15 (\text{medical}) + 8 (\text{headcount}) = 83/100$$
   - Invariant 3: Score is monotonically non-decreasing with respect to time elapsed without check-in up to $+20$ points.

---

### 4.2. Spatial & Temporal Clustering Algorithm (Haversine + Centroid Update)
The clustering engine evaluates incoming requests to identify co-located, concurrent emergencies within:
- **Spatial Radius Threshold**: $R_{\text{thresh}} = 150 \text{ meters} = 0.15 \text{ km}$
- **Temporal Window**: $T_{\text{thresh}} = 3 \text{ hours} = 10,800 \text{ seconds}$

```
Algorithm 1: Spatiotemporal Incident Clustering on Request Ingestion
Input: Incoming request req with coordinates (lat_req, lng_req), timestamp t_req
Output: Assigned incident_id

1.  t_cutoff <- t_req - 3 hours
2.  candidate_incidents <- Search disaster.incident WHERE active == True AND create_date >= t_cutoff
3.  matched_incident <- NULL
4.  min_distance <- Infinity
5.
6.  FOR EACH inc IN candidate_incidents DO
7.      dist_km <- HaversineDistance(lat_req, lng_req, inc.latitude, inc.longitude)
8.      IF dist_km <= 0.15 AND dist_km < min_distance THEN
9.          min_distance <- dist_km
10.         matched_incident <- inc
11.     END IF
12. END FOR
13.
14. IF matched_incident != NULL THEN
15.     req.incident_id <- matched_incident.id
16.     // Recalculate Incident Centroid (Arithmetic Mean of all member requests)
17.     all_requests <- matched_incident.request_ids UNION {req}
18.     N <- Count(all_requests)
19.     matched_incident.latitude <- (1/N) * SUM(r.latitude for r in all_requests)
20.     matched_incident.longitude <- (1/N) * SUM(r.longitude for r in all_requests)
21.     // Recalculate Aggregates
22.     matched_incident.request_count <- N
23.     matched_incident.total_headcount <- SUM(r.household_size for r in all_requests)
24.     matched_incident.highest_triage_score <- MAX(r.triage_score for r in all_requests)
25.     RETURN matched_incident.id
26. ELSE
27.     // Create New Incident Cluster Zone
28.     new_inc <- Create disaster.incident with:
29.         latitude = req.latitude,
30.         longitude = req.longitude,
31.         landmark_desc = req.landmark_desc OR "Clustered Emergency Zone",
32.         request_count = 1,
33.         total_headcount = req.household_size,
34.         highest_triage_score = req.triage_score,
35.         active = True
36.     req.incident_id <- new_inc.id
37.     RETURN new_inc.id
38. END IF
```

#### Haversine Distance Formula:
$$\Delta \phi = \text{radians}(\text{lat}_2 - \text{lat}_1), \quad \Delta \lambda = \text{radians}(\text{lng}_2 - \text{lng}_1)$$
$$a = \sin^2\left(\frac{\Delta \phi}{2}\right) + \cos(\text{radians}(\text{lat}_1)) \cdot \cos(\text{radians}(\text{lat}_2)) \cdot \sin^2\left(\frac{\Delta \lambda}{2}\right)$$
$$c = 2 \cdot \text{atan2}\left(\sqrt{a}, \sqrt{1 - a}\right)$$
$$d = 6371.0 \cdot c \quad (\text{kilometers})$$

---

## 5. API Endpoints Specification

### 5.1. FastAPI Surge Proxy & REST Ingestion Endpoints

#### 1. `POST /api/v1/request/submit`
- **Authentication**: None (Public rate-limited)
- **Description**: High-throughput ingestion endpoint for Web PWA and external incident feeds.
- **Request Headers**: `Content-Type: application/json`, `X-Forwarded-For: <ip>`
- **Request Body (JSON)**:
```json
{
  "phone": "+15550199",
  "location": {
    "lat": 36.7538,
    "lng": 3.0588
  },
  "plus_code": "7GXHX222+XX",
  "landmark": "Near Central Hospital Gate",
  "immediateDanger": true,
  "householdSize": 4,
  "vulnerable": ["elderly", "infants"],
  "needs": {
    "water": true,
    "food": true,
    "shelter": false,
    "clothing": false,
    "medical": true
  },
  "foodStorage": "refrigerated",
  "timestamp": "2026-08-28T13:30:00Z"
}
```
- **Response 202 Accepted (Queued in Redis)**:
```json
{
  "success": true,
  "status": "queued",
  "tracking_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "queue_position": 14,
  "estimated_triage_score": 83
}
```
- **Error Responses**:
  - `400 Bad Request`: Missing mandatory fields (`phone`, `location.lat`, `location.lng`).
  - `422 Unprocessable Entity`: Invalid latitude/longitude bounds or malformed phone number.
  - `429 Too Many Requests`: Exceeded 10 requests per minute per IP.

---

#### 2. `GET /api/v1/request/status/{reference_or_id}`
- **Authentication**: None (Public sanitized)
- **Description**: Query status of an emergency request without leaking full victim PII.
- **Response 200 OK**:
```json
{
  "success": true,
  "reference": "REQ/2026/08/00042",
  "status": "dispatched",
  "triage_score": 83,
  "masked_phone": "+1555****99",
  "last_update": "2026-08-28T13:45:00Z"
}
```

---

#### 3. `POST /api/v1/responder/assigned`
- **Authentication**: Bearer JWT Token or Odoo Session Cookie
- **Description**: Fetches the list of active/assigned emergency cases for the authenticated responder.
- **Request Body**: `{}`
- **Response 200 OK**:
```json
{
  "success": true,
  "responder_name": "Sarah Connor",
  "organization": "Red Cross District 4",
  "requests": [
    {
      "id": 101,
      "reference": "REQ/2026/08/00042",
      "phone": "+15550199",
      "lat": 36.7538,
      "lng": 3.0588,
      "triage_score": 83,
      "immediate_danger": true,
      "landmark": "Near Central Hospital Gate",
      "status": "dispatched",
      "household_size": 4,
      "needs": [
        { "category": "water", "quantity": 1 },
        { "category": "food", "food_storage": "refrigerated", "quantity": 1 },
        { "category": "medical", "quantity": 1 }
      ]
    }
  ]
}
```

---

#### 4. `POST /api/v1/responder/status-update`
- **Authentication**: Bearer JWT Token
- **Description**: Ingests offline outbox mutations from mobile app when network resumes.
- **Request Body**:
```json
{
  "mutations": [
    {
      "request_id": 101,
      "new_status": "en_route",
      "reason": "",
      "timestamp": "2026-08-28T14:10:00Z"
    },
    {
      "request_id": 101,
      "new_status": "delivered",
      "reason": "Delivered 2 water jerrycans and 1 insulin cold pack",
      "timestamp": "2026-08-28T14:35:00Z"
    }
  ]
}
```
- **Response 200 OK**:
```json
{
  "success": true,
  "applied_count": 2,
  "synced_at": "2026-08-28T14:35:05Z"
}
```

---

### 5.2. SMS Gateway Webhook Endpoints & Provider Protocol

#### 1. `POST /api/sms/webhook` & `POST /api/sms/twilio/webhook`
- **Authentication**: Telecom IP Whitelist / Twilio Signature HMAC Verification
- **Description**: Parses native SMS body payloads generated by the zero-data fallback mechanism.
- **Inbound Parameters**:
  - `from` or `msisdn`: Sender international phone string
  - `body` or `text`: Compact string adhering to `HELP|...` protocol
- **Compact SMS Format**:
  ```
  HELP|LOC:36.7538,3.0588|DANGER:1|NEEDS:WATER,FOOD-REFRIGERATED,MEDIC|HC:4|TEL:+15550199|LND:Near Central Hospital Gate
  ```
- **SMS Parsing Grammar**:
  | Token Tag | Format | Description | Example |
  |-----------|--------|-------------|---------|
  | `HELP` | Prefix | Mandatory message start delimiter | `HELP` |
  | `LOC:` | `<lat>,<lng>` | Decimal GPS latitude, longitude | `LOC:36.7538,3.0588` |
  | `DANGER:`| `1` or `0` | Immediate life threat indicator | `DANGER:1` |
  | `NEEDS:` | `<item1>,<item2>`| Comma-separated categories | `NEEDS:WATER,FOOD-REFRIGERATED` |
  | `HC:` | `<integer>` | Household headcount | `HC:4` |
  | `TEL:` | `<phone>` | Alternate callback telephone | `TEL:+15550199` |
  | `LND:` | `<string>` | Landmark description | `LND:Near Central Hospital` |

---

## 6. Multi-Country Phone Parsing (`libphonenumber`) & SMS Adapters

### 6.1. Phone Number Normalization Pipeline
All inbound phone numbers (from web forms, mobile apps, or SMS carrier webhooks) pass through the `PhoneNumberNormalizer` before database persistence:

```python
import phonenumbers
from phonenumbers import PhoneNumberFormat, NumberParseException

def normalize_phone(raw_phone: str, default_region: str = "US") -> dict:
    try:
        parsed = phonenumbers.parse(raw_phone, default_region)
        if not phonenumbers.is_valid_number(parsed):
            return {"valid": False, "e164": raw_phone, "country_code": None}
        return {
            "valid": True,
            "e164": phonenumbers.format_number(parsed, PhoneNumberFormat.E164),
            "country_code": phonenumbers.region_code_for_number(parsed),
            "national": phonenumbers.format_number(parsed, PhoneNumberFormat.NATIONAL)
        }
    except NumberParseException:
        return {"valid": False, "e164": raw_phone, "country_code": None}
```

### 6.2. SMS Provider Adapter Architecture
The SMS gateway utilizes a modular **Strategy Pattern**:

```
           +---------------------------------+
           |       BaseSmsAdapter (ABC)      |
           | + send_sms(to, message) -> bool |
           | + parse_inbound(payload) -> dict|
           +---------------------------------+
               /            |            \
              /             |             \
   +----------------+ +---------------+ +---------------+
   | TwilioAdapter  | |  SMPPAdapter  | | MockSmsAdapter|
   | (Twilio REST)  | |  (SMPP 3.4)   | | (Local In-Mem)|
   +----------------+ +---------------+ +---------------+
```

1. **`TwilioAdapter`**: Connects via Twilio Python SDK; validates `X-Twilio-Signature`.
2. **`SMPPAdapter`**: Binds directly to cellular telecom SMSC centers over TCP/IP using SMPP protocol for emergency prioritized routing.
3. **`GenericHttpAdapter`**: Configurable POST webhook for regional telcos (Infobip, Orange, Africa's Talking).
4. **`MockSmsAdapter`**: Used in test suites to record all sent/received messages in an in-memory test queue without external telecom charges.

---

## 7. Security, Multi-Organization & Anonymization Architecture

### 7.1. Odoo Security Groups & Access Matrix (`ir.model.access.csv`)
| Model | Group | Read | Write | Create | Unlink |
|-------|-------|:----:|:-----:|:------:|:------:|
| `disaster.request` | `group_disaster_public` (Intake) | 0 | 0 | 1 | 0 |
| `disaster.request` | `group_disaster_responder` | 1 | 1 | 0 | 0 |
| `disaster.request` | `group_disaster_coordinator` | 1 | 1 | 1 | 0 |
| `disaster.request` | `group_disaster_manager` (Admin) | 1 | 1 | 1 | 1 |
| `disaster.incident`| `group_disaster_responder` | 1 | 0 | 0 | 0 |
| `disaster.incident`| `group_disaster_coordinator` | 1 | 1 | 1 | 0 |
| `disaster.resource`| `group_disaster_coordinator` | 1 | 1 | 1 | 0 |
| `disaster.audit.log`| `group_disaster_coordinator` | 1 | 0 | 0 | 0 |
| `disaster.audit.log`| `base.group_system` | 1 | 0 | 1 | 0 |

### 7.2. Multi-Organization Record Rules (`ir.rule`)
1. **Multi-Company Isolation Rule**:
   - `domain_force = ['|', ('company_id', '=', False), ('company_id', 'in', company_ids)]`
2. **Field Responder Case Isolation**:
   - `domain_force = ['|', ('responder_id.user_id', '=', user.id), ('organization_id.company_id', 'in', company_ids)]`

### 7.3. 30-Day PII Auto-Anonymization Cron Specification
- **Cron Identifier**: `ir_cron_auto_anonymize_disaster_pii`
- **Schedule**: Daily at `02:00:00 UTC`, Interval: 1 day, Priority: 5
- **Filter**: `[('status', '=', 'resolved'), ('write_date', '<=', now() - timedelta(days=30)), ('is_anonymized', '=', False)]`
- **Transformation Steps**:
  1. Hash phone number: `phone_hash = hashlib.sha256(rec.phone.encode('utf-8')).hexdigest()[:16]`
  2. Overwrite phone: `rec.phone = "ANONYMIZED-" + phone_hash`
  3. Fuzz coordinates to 2 decimal places ($\approx 1.1\text{ km}$ macro-grid):
     $$\text{lat}_{\text{fuzzed}} = \text{round}(\text{lat}, 2), \quad \text{lng}_{\text{fuzzed}} = \text{round}(\text{lng}, 2)$$
  4. Redact landmark: `rec.landmark_desc = "Anonymized post-disaster PII record"`
  5. Set flag: `rec.is_anonymized = True`
  6. Insert audit log record: `disaster.audit.log(action="PII Auto-Anonymized via 30-day Retention Cron Policy", performed_by="System Cron")`

---

## 8. Edge Cases & Boundary Conditions

| # | Feature | Input / Condition | Observed Behavior & Handling |
|---|---------|-------------------|------------------------------|
| 1 | Triage Engine | All vulnerability booleans checked + immediate danger + large headcount (household=20) + 10 hours stale check-in | Score summation ($50 + 40 + 25 + 20 + 20 = 155$) is strictly clamped to max $100$. |
| 2 | Triage Engine | Empty request with only phone and location (no danger, household=1, no needs) | Score calculates to base value: $0 + 0 + 0 + 2 (\text{headcount}) + 0 = 2/100$. |
| 3 | Triage Engine | Missing `last_checkin_time` field (null in database) | Defaults to `create_date` or current timestamp; skips stale penalty without throwing `TypeError`. |
| 4 | Spatial Clustering | Two requests submitted at exact same GPS coordinate $(36.7538, 3.0588)$ within 10 minutes | Haversine distance is $0.0\text{ km} \le 0.15\text{ km}$; second request is merged into first request's incident; incident `request_count` increments to 2, headcount sums. |
| 5 | Spatial Clustering | Request submitted $140\text{ meters}$ away from incident, but created $4\text{ hours}$ later | Distance condition ($140\text{m} \le 150\text{m}$) passes, but time window ($4\text{h} > 3\text{h}$) fails; creates a fresh new `disaster.incident`. |
| 6 | Spatial Clustering | Sequential chain of requests spaced $100\text{m}$ apart in a line (A at $0\text{m}$, B at $100\text{m}$, C at $200\text{m}$) | A creates Incident 1. B joins Incident 1 (dist=100m) and shifts center to $50\text{m}$. C arrives at $200\text{m}$ (dist from new center $50\text{m}$ is $150\text{m}$); C joins Incident 1; centroid shifts to $100\text{m}$. |
| 7 | Phone Normalization | Inbound phone with missing country code `"0661123456"` from Algerian IP/carrier | Normalizer uses fallback region `"DZ"` to resolve to E.164 `"+213661123456"`. |
| 8 | Phone Normalization | Completely invalid phone string `"abc-emergency-999"` | Flags `valid=False`, retains string in `phone` field with prefix `RAW:`, logs warning for coordinator manual review. |
| 9 | SMS Webhook | Inbound SMS with missing coordinates: `"HELP|DANGER:1|HC:2"` | Parses available fields, sets lat/lng to $(0.0, 0.0)$, sets landmark to `"[SMS Gateway Intake - Coordinates Missing]"`, sets status to `reported` with high triage score. |
| 10 | SMS Webhook | Inbound SMS payload containing non-ASCII / Arabic text in landmark: `"HELP|LOC:36.75,3.05|DANGER:1|LND:قرب المستشفى المركزي"` | Correctly parses UTF-8 byte stream without truncation or encoding corruption. |
| 11 | PII Anonymization | Cron runs on a request marked `status == 'resolved'` only 5 days ago | Filter condition `write_date <= now() - 30d` evaluates to False; record is skipped; PII preserved for active operations. |
| 12 | PII Anonymization | Cron runs on an unresolved request (`status == 'dispatched'`) that has been open for 45 days | Filter condition `status == 'resolved'` evaluates to False; record is skipped to prevent redacting data from active rescue cases. |
| 13 | Redis Ingestion Buffer | Redis connection drops or server is unreachable during traffic surge | FastAPI fallback switches to local SQLite buffer or direct synchronous Odoo RPC fallback before returning 503. |
| 14 | Multi-Tenancy | Coordinator from NGO "Alpha" attempts to view/modify request assigned to NGO "Beta" | Odoo record rule `ir.rule` blocks query at ORM layer, raising `odoo.exceptions.AccessError`. |
| 15 | Inventory Allocation | Coordinator attempts to allocate 100 water packs when only 20 are `quantity_on_hand` | System raises `ValidationError("Insufficient inventory available in selected depot")`. |

---

## 9. Verification & Test Plan Matrix

| Test Suite | Test Case | Command / Method | Expected Result | Pass/Fail Criteria |
|------------|-----------|------------------|-----------------|--------------------|
| Unit / Model | Triage Score Calculation | `python -m pytest tests/test_triage.py` | Score matches exact formula across 10 boundary cases (+50 danger, vuln, headcount, clamp 100). | $100\%$ assertions pass |
| Unit / Model | Spatiotemporal Clustering | `python -m pytest tests/test_clustering.py` | Requests $<150\text{m}$ / $<3\text{h}$ cluster; requests $>150\text{m}$ or $>3\text{h}$ split. | Haversine distance accuracy $\le 0.1\text{m}$ |
| Unit / Telecom | `libphonenumber` Parsing | `python -m pytest tests/test_phone.py` | E.164 normalization for US, UK, FR, DZ, ES, EG numbers. | All international fixtures valid |
| Unit / Privacy | 30-Day Anonymization Cron | `python -m pytest tests/test_anonymization.py` | Hash format `ANONYMIZED-[16 hex]`, lat/lng rounded to 2 decimals, audit log created. | Sensitive PII wiped on resolved >30d |
| Integration | REST Request Ingestion API | `curl -X POST http://localhost:8000/api/v1/request/submit -H "Content-Type: application/json" -d @payload.json` | Returns HTTP 202 `{ "success": true, "status": "queued" }`. | Response code 202 within 50ms |
| Integration | SMS Gateway Inbound Webhook | `curl -X POST http://localhost:8000/api/sms/webhook -d "from=+15550199&body=HELP|LOC:36.75,3.05|DANGER:1|HC:2"` | Returns HTTP 200 `{ "status": "OK", "ref": "REQ/..." }`. | Request record created in DB |
| Integration | Mobile Responder Queue Sync | `curl -X POST http://localhost:8000/api/responder/assigned -H "Authorization: Bearer <token>"` | Returns assigned requests filtered by responder ID. | Only authorized requests returned |
| Performance | Surge Buffer Ingestion Load | `locust -f load_test.py --headless -u 1000 -r 100 --run-time 1m` | Ingestion throughput $\ge 10,000 \text{ req/sec}$ with $p_{99} < 100\text{ms}$. | Zero dropped requests; Redis stream populated |
| Odoo Module | Manifest & Schema Check | `odoo-bin -c odoo.conf -d test_disaster -i disaster_coordination --stop-after-init` | Clean initialization without XML / ORM / Python syntax errors. | Exit code 0 |

---

## 10. Summary of Required Code Targets for Implementation Phase

1. **`odoo-backend/disaster_coordination/`**:
   - `__manifest__.py`: Complete manifest with dependencies (`base`, `hr`, `stock`, `web`) and data views.
   - `models/disaster_request.py`: Full model with triage computation, auto-clustering, sequences, and lifecycle methods.
   - `models/disaster_incident.py`: Cluster model with centroid updates and aggregations.
   - `models/disaster_need.py`: Aid item lines with storage classification.
   - `models/disaster_responder.py`: Field responder roster with capabilities and geolocation telemetry.
   - `models/disaster_organization.py`: Multi-organization entity definitions.
   - `models/disaster_resource.py`: Inventory tracking linked to Odoo stock.
   - `models/disaster_audit.log.py`: Audit logging and 30-day cron anonymization.
   - `controllers/api_controller.py`: Odoo HTTP/JSON controllers.
   - `security/ir.model.access.csv` & `security/disaster_security.xml`: Role-based security and multi-org record rules.
   - `views/`: Form, Kanban, Tree, Map, and Analytics views.
   - `data/ir_cron_data.xml`: Scheduled action definition for PII anonymization.
   - `data/ir_sequence_data.xml`: Auto-numbering sequences for requests and incidents.

2. **`surge-proxy/` (FastAPI + Redis Buffer)**:
   - `main.py`: FastAPI application setup with CORS, routing, and lifespan handlers.
   - `config.py`: Environment configuration (Redis URLs, Odoo connection params, rate limits).
   - `schemas/`: Pydantic models for incoming JSON submissions, SMS payloads, and responder mutations.
   - `services/rate_limiter.py`: Redis sliding-window token bucket limiter.
   - `services/phone_normalizer.py`: `phonenumbers` E.164 parser.
   - `services/sms_adapters.py`: Twilio, SMPP, Generic HTTP, and Mock SMS adapters.
   - `worker.py`: Background Redis stream consumer syncing batches to Odoo backend.

---
*End of Technical Specification Report.*
