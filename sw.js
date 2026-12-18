const CACHE_NAME = "jemputin-shell-v6";
const SHELL_ASSETS = [
  "/",
  "/index.html",
  "/login.html",
  "/register.html",
  "/pickup.html",
  "/locations.html",
  "/dashboard.html",
  "/edukasi.html",
  "/profile.html",
  "/courier.html",
  "/admin.html",
  "/manifest.json",
  "/assets/css/main.css",
  "/assets/js/utils.js",
  "/assets/js/api.js",
  "/assets/js/layout.js"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.pathname.startsWith("/api/") || url.pathname.startsWith("/uploads/")) {
    return;
  }
  event.respondWith(
    fetch(event.request)
      .then((res) => {
        if (res && res.status === 200 && url.origin === self.location.origin) {
          const clone = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(event.request))
  );
});
