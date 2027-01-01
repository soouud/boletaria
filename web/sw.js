/* Boletaria Studio — Phase 0 PWA Service Worker */
const SHELL_CACHE = "boletaria-shell-v20";
const TILE_CACHE = "boletaria-tiles-v6";
const MAX_TILE_ENTRIES = 220;

const SHELL_URLS = [
  "/studio",
  "/manifest.webmanifest",
  "/static/vendor/maplibre-gl-4.7.1/maplibre-gl.js",
  "/static/vendor/maplibre-gl-4.7.1/maplibre-gl.css",
  "/static/images/favicon.svg",
  "/static/images/icons/icon-192.png",
  "/static/images/icons/icon-512.png"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(SHELL_CACHE).then((cache) => cache.addAll(SHELL_URLS)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((k) => k !== SHELL_CACHE && k !== TILE_CACHE)
          .map((k) => caches.delete(k))
      )
    )
  );
  self.clients.claim();
});

async function trimCache(cacheName, maxEntries) {
  const cache = await caches.open(cacheName);
  const keys = await cache.keys();
  if (keys.length > maxEntries) {
    const excess = keys.slice(0, keys.length - maxEntries);
    await Promise.all(excess.map((req) => cache.delete(req)));
  }
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // Never cache dynamic mutations or Recolector+/account API calls
  if (url.pathname.startsWith("/api/")) {
    if (
      url.pathname === "/api/zones" ||
      url.pathname === "/api/cotos" ||
      url.pathname === "/api/contours" ||
      url.pathname === "/api/parkings"
    ) {
      // Stale-while-revalidate for semi-static geospatial overlays
      event.respondWith(
        caches.open(TILE_CACHE).then(async (cache) => {
          const cached = await cache.match(req);
          const networkPromise = fetch(req)
            .then((resp) => {
              if (resp && resp.ok) cache.put(req, resp.clone());
              return resp;
            })
            .catch(() => cached);
          return cached || networkPromise;
        })
      );
    }
    return;
  }

  // Tiles: stale-while-revalidate with bounded LRU size
  if (url.pathname.startsWith("/tiles/")) {
    // Tiles with your own findings: do not leave a copy on a device others may use
    if (url.searchParams.has("pm")) return;
    event.respondWith(
      caches.open(TILE_CACHE).then(async (cache) => {
        const cached = await cache.match(req);
        const networkPromise = fetch(req)
          .then((resp) => {
            if (resp && resp.ok) {
              cache.put(req, resp.clone());
              trimCache(TILE_CACHE, MAX_TILE_ENTRIES).catch(() => {});
            }
            return resp;
          })
          .catch(() => cached);
        return cached || networkPromise;
      })
    );
    return;
  }

  // App shell & static assets: network-first with cache fallback so updates arrive immediately
  if (
    url.pathname === "/studio" ||
    url.pathname === "/mapa" ||
    url.pathname === "/cuenta" ||
    url.pathname.startsWith("/static/")
  ) {
    event.respondWith(
      fetch(req)
        .then((resp) => {
          if (resp && resp.ok) {
            const copy = resp.clone();
            caches.open(SHELL_CACHE).then((cache) => cache.put(req, copy)).catch(() => {});
          }
          return resp;
        })
        .catch(() => caches.match(req))
    );
  }
});
