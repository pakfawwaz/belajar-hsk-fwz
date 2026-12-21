// Service worker: aplikasi tetap terbuka saat sinyal hilang.
// Network-first untuk file statis (selalu versi terbaru bila online), cache sebagai cadangan.
// /api/* tidak pernah di-cache.
const CACHE = "hsk-v3";
const AUDIO = "hsk-audio";
const CORE = ["/", "/hsk1/", "/kalender/", "/catat/", "/manifest.webmanifest", "/icons/icon-192.png", "/icons/icon-512.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(CORE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE && k !== AUDIO).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== location.origin || url.pathname.startsWith("/api/")) return;
  // MP3 bernama hash (tidak pernah berubah): ambil dari cache dulu; unduh utuh (tanpa Range) supaya bisa disimpan
  if (url.pathname.startsWith("/audio/") && url.pathname.endsWith(".mp3")) {
    e.respondWith(
      caches.open(AUDIO).then((c) => c.match(url.pathname).then((hit) => hit || fetch(url.pathname).then((res) => {
        if (res.status === 200) c.put(url.pathname, res.clone());
        return res;
      })))
    );
    return;
  }
  // tiap halaman punya kunci cache sendiri (Beranda, /hsk1/, /kalender/)
  const key = req.mode === "navigate" ? url.pathname : req;
  e.respondWith(
    fetch(req)
      .then((res) => {
        if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(key, copy)); }
        return res;
      })
      .catch(() => caches.match(key).then((r) => r || Response.error()))
  );
});
