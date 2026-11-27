# Global Disaster Response Coordination Platform ("Global Help Network")

A lightweight, cross-platform disaster response coordination platform designed to connect disaster victims with emergency responders, NGOs, and dispatch coordinators worldwide.

## System Architecture

```
                                  +-------------------------------------------------------+
                                  |              REPORTERS (Victims Worldwide)            |
                                  +-------------------------------------------------------+
                                    /                         |                         \
                                   /                          |                          \
                         (Web Link / PWA)             (No Internet/Data)            (Basic Phone)
                                 /                            |                            \
                                v                             v                             v
                   +------------------------+    +--------------------------+    +--------------------+
                   | Zero-Install Web PWA   |    | Direct native `sms:`     |    | Direct SMS / USSD  |
                   | (<1MB, SW Cache Shell, |    | Deep-Link Fallback       |    | Multi-Country      |
                   |  IndexedDB Outbox Queue|    | (Cellular Voice Network) |    | Telecom Gateway    |
                   +------------------------+    +--------------------------+    +--------------------+
                                 \                            |                            /
                                  \                           |                           /
                                   +--------------------------+--------------------------+
                                                              |
                                                              v
                                                +----------------------------+
                                                |  FastAPI Surge Buffer      |
                                                |  (Redis Queue API Proxy)   |
                                                +----------------------------+
                                                              |
                                                              v
+------------------------------------+          +----------------------------+
|  FIELD RESPONDERS (NGO Volunteers) |          |  ODOO 18/19 ERP BACKEND    |
+------------------------------------+          +----------------------------+
| Expo React Native App              |          | - Core Disaster Module     |
| - Expo SQLite Local Cache          | <======> | - Automated Triage Engine  |
| - Priority List & Map              |  REST/   | - Spatial Clustering Engine|
| - Offline Status Outbox            |  JSON    | - Coordinator Kanban/Map   |
| - Push Notifications & Camera      |          | - Inventory Matching       |
+------------------------------------+          | - PII Auto-Anonymization   |
                                                +----------------------------+
```

## Directory Layout

- `reporter-pwa/`: Zero-install, ultra-light PWA shell (<1MB) with Service Worker offline caching, IndexedDB outbox queue, i18n support, MapLibre GL vector map pin drop, Plus Codes fallback, and native `sms:` deep-link fallback.
- `responder-app/`: Cross-platform Expo React Native app for field responders with encrypted local SQLite storage, priority queueing, offline status sync, and push notifications.
- `odoo-backend/disaster_coordination/`: Custom Odoo 18/19 module containing data models (`disaster.request`, `disaster.incident`, `disaster.need`, `disaster.responder`, `disaster.resource`), automated triage engine, spatial incident clustering, kanban views, and security record rules.
- `surge-proxy/`: FastAPI + Redis API gateway proxy to handle high-concurrency surge traffic ($50,000\text{ req/sec}$) and buffer submissions to Odoo.

## Key Features

1. **Global i18n Support**: Multilingual support (English, French, Arabic, Spanish, Berber, etc.).
2. **Zero-Data Fallback**: Seamless transition from Web PWA to pre-filled native SMS (`sms:` protocol) when cellular internet fails.
3. **Automated Triage Matrix**: Prioritizes life threats, vulnerable members (elderly, infants, pregnant, disabled), and stale check-in timeouts automatically.
4. **Spatial/Temporal Incident Clustering**: Groups requests within 150m and 3 hours into a single parent incident to eliminate duplicate dispatches.
5. **Vector Map PMTiles Caching**: Ultra-compact offline vector map rendering.
