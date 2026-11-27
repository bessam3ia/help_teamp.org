const CACHE_NAME = 'disaster-help-v2';
const STATIC_ASSETS = [
  '/',
  '/index.html',
  '/map.html',
  '/manifest.json',
  '/src/styles/main.css',
  '/src/app.js',
  '/src/storage/outbox.js',
  '/src/fallback/smsFallback.js',
  '/src/maps/mapHelper.js',
  '/src/i18n/en.json',
  '/src/i18n/fr.json',
  '/src/i18n/ar.json',
  '/src/i18n/es.json'
];

// Install Event - Pre-cache Static Application Shell
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      console.log('[SW] Pre-caching static app shell assets');
      return cache.addAll(STATIC_ASSETS).catch((err) => {
        console.warn('[SW] Some assets failed to pre-cache:', err);
      });
    }).then(() => self.skipWaiting())
  );
});

// Activate Event - Clean old caches
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))
      );
    }).then(() => self.clients.claim())
  );
});

// Fetch Event - Cache-First Strategy for Shell, Network-First for API
self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);

  // API Requests: try network, fallback to offline response
  if (url.pathname.startsWith('/api/')) {
    event.respondWith(
      fetch(event.request).catch(() => {
        return new Response(
          JSON.stringify({ 
            offline: true, 
            success: false, 
            message: 'Network offline. Request saved to local IndexedDB outbox.' 
          }),
          { 
            status: 200, 
            headers: { 'Content-Type': 'application/json' } 
          }
        );
      })
    );
    return;
  }

  // Range requests (e.g. for PMTiles or media): pass to network or handle partial cache
  if (event.request.headers.get('range')) {
    event.respondWith(
      fetch(event.request).catch(() => {
        return caches.match(event.request);
      })
    );
    return;
  }

  // Static Assets: Cache-First Strategy
  event.respondWith(
    caches.match(event.request).then((cachedResponse) => {
      if (cachedResponse) {
        return cachedResponse;
      }
      return fetch(event.request).then((networkResponse) => {
        if (networkResponse && networkResponse.status === 200 && event.request.method === 'GET') {
          const responseClone = networkResponse.clone();
          caches.open(CACHE_NAME).then((cache) => {
            cache.put(event.request, responseClone);
          });
        }
        return networkResponse;
      }).catch(() => {
        // Fallback for HTML page navigation
        if (event.request.mode === 'navigate') {
          return caches.match('/index.html');
        }
      });
    })
  );
});

// Background Sync Event - Flush IndexedDB queue on reconnect
self.addEventListener('sync', (event) => {
  if (event.tag === 'sync-disaster-requests') {
    console.log('[SW] Background sync triggered: Flushing local IndexedDB outbox queue');
    event.waitUntil(flushOutboxQueue());
  }
});

async function flushOutboxQueue() {
  const clients = await self.clients.matchAll();
  clients.forEach((client) => {
    client.postMessage({ action: 'FLUSH_OUTBOX' });
  });
}
