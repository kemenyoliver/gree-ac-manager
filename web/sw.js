// Service worker: az app héját cache-eli (gyors indulás, telepíthetőség),
// az /api/ hívások mindig hálózatról mennek (élő állapot, vezérlés).
const CACHE = "klimak-v32";
const SHELL = ["/", "/style.css?v=32", "/app.js?v=32", "/manifest.webmanifest", "/favicon.svg?v=2", "/icons/favicon-32.png?v=2", "/icons/icon-192.png?v=2", "/icons/apple-touch-icon.png?v=2"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin || url.pathname.startsWith("/api/")) return;
  // hálózat elsőként, offline esetén cache
  e.respondWith(
    fetch(e.request)
      .then((r) => {
        const copy = r.clone();
        caches.open(CACHE).then((c) => c.put(e.request, copy));
        return r;
      })
      .catch(() => caches.match(e.request).then((r) => r || caches.match("/")))
  );
});
