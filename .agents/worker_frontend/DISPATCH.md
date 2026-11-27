# DISPATCH — 2026-08-28T14:34:48Z

## Task Assignment
Implement, verify, and test all components for R1 (Reporter PWA), R2 (Field Responder App), and R4 (Public Map):
1. R1: Reporter Surface (Zero-Install Web PWA) (reporter-pwa/):
   - Bundle size < 1MB (<50KB target for shell)
   - public/index.html, public/sw.js, src/app.js, src/storage/outbox.js, src/fallback/smsFallback.js, src/maps/mapHelper.js, src/i18n/*.json, src/styles/main.css
2. R2: Field Responder Surface (React Native + Expo App) (responder-app/):
   - App.tsx, app.json, package.json, src/db/schema.ts, src/db/database.ts, src/services/syncService.ts, src/screens/AssignedListScreen.tsx, RequestDetailScreen.tsx, status transition FSM, src/services/notificationService.ts
3. R4: Public Information Layer & Maps (public-map/ or PWA integration):
   - MapLibre GL with PMTiles vector tile caching showing open shelters, water points, danger zones.
