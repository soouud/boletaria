/* Boletaria Studio — Phase 0 PWA Service Worker */
const SHELL_CACHE = "boletaria-shell-v23";
const TILE_CACHE = "boletaria-tiles-v8";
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

function isCacheableResponse(resp) {
  if (!resp || !resp.ok) return false;
  const cc = (resp.headers.get("Cache-Control") || "").toLowerCase();
  if (cc.includes("no-store") || cc.includes("private")) return false;
  return true;
}

function offlineResponse() {
  return new Response("Sin conexión — Boletaria necesita red para cargar este recurso.", {
    status: 503,
    statusText: "Service Unavailable",
    headers: { "Content-Type": "text/plain; charset=utf-8" }
  });
}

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

  // Never cache internal dev console assets or private documents
  if (
    url.pathname === "/static/dev.js" ||
    (url.pathname.startsWith("/static/docs/") &&
      url.pathname !== "/static/docs/boletaria_compromiso_sostenibilidad.pdf")
  ) {
    return;
  }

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
              if (isCacheableResponse(resp)) cache.put(req, resp.clone());
              return resp;
            })
            .catch(() => cached || offlineResponse());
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
            if (isCacheableResponse(resp)) {
              cache.put(req, resp.clone());
              trimCache(TILE_CACHE, MAX_TILE_ENTRIES).catch(() => {});
            }
            return resp;
          })
          .catch(() => cached || offlineResponse());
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
          if (isCacheableResponse(resp)) {
            const copy = resp.clone();
            caches.open(SHELL_CACHE).then((cache) => cache.put(req, copy)).catch(() => {});
          }
          return resp;
        })
        .catch(async () => {
          const cached = await caches.match(req);
          if (cached) return cached;
          if (
            url.pathname === "/studio" ||
            url.pathname === "/mapa" ||
            url.pathname === "/cuenta"
          ) {
            const fallback = await caches.match(req, { ignoreSearch: true });
            if (fallback) return fallback;
          }
          return offlineResponse();
        })
    );
  }
});
