// Babi Transit : service worker (F9, hors ligne).
// - Fichiers statiques de Next (/_next/static, versionnés) : cache d'abord.
// - Pages et API : réseau d'abord, copie en cache ; hors ligne, la dernière copie vue.
// - Tuiles de carte : cache d'abord, 300 tuiles au plus.
const VERSION = "v2";
const STATIC = `static-${VERSION}`;
const PAGES = `pages-${VERSION}`;
const TILES = `tuiles-${VERSION}`;
const MAX_TILES = 300;

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(PAGES).then((c) => c.addAll(["/", "/lignes", "/hors-ligne"])).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  const keep = [STATIC, PAGES, TILES];
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => !keep.includes(k)).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

async function cacheFirst(request, name, max) {
  const cache = await caches.open(name);
  const hit = await cache.match(request);
  if (hit) return hit;
  const res = await fetch(request);
  if (res.ok || res.type === "opaque") {
    await cache.put(request, res.clone());
    if (max) {
      const keys = await cache.keys();
      for (const k of keys.slice(0, Math.max(0, keys.length - max))) await cache.delete(k);
    }
  }
  return res;
}

async function networkFirst(request, isPage) {
  const cache = await caches.open(PAGES);
  try {
    const res = await fetch(request);
    if (res.ok) await cache.put(request, res.clone());
    return res;
  } catch {
    const hit = await cache.match(request, { ignoreVary: true });
    if (hit) return hit;
    if (isPage) return (await cache.match("/hors-ligne")) ?? Response.error();
    return new Response(JSON.stringify({ erreurs: { reseau: "hors ligne" } }), {
      status: 503,
      headers: { "Content-Type": "application/json" },
    });
  }
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.hostname === "tile.openstreetmap.org") {
    event.respondWith(cacheFirst(request, TILES, MAX_TILES));
    return;
  }
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/_next/static/") || url.pathname.match(/\.(png|svg|ico|woff2)$/)) {
    event.respondWith(cacheFirst(request, STATIC));
    return;
  }
  if (request.mode === "navigate") {
    event.respondWith(networkFirst(request, true));
    return;
  }
  // Le worker MapLibre n'est pas versionné dans son nom : réseau d'abord, comme l'API.
  if (url.pathname.startsWith("/api/") || url.pathname.endsWith(".mjs") || request.headers.get("RSC")) {
    event.respondWith(networkFirst(request, false));
  }
});
