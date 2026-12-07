/* Service worker de Mis Finanzas: guarda la app en el celular para que abra sin internet. */
var CACHE = "mi-dinero-v3";
var ARCHIVOS = [
  "./",
  "./index.html",
  "./manifest.json",
  "./icon-192.png",
  "./icon-512.png",
  "./icon-512-maskable.png"
];

self.addEventListener("install", function (e) {
  e.waitUntil(
    caches.open(CACHE).then(function (c) {
      return c.addAll(ARCHIVOS.map(function (url) {
        return new Request(new URL(url, self.location.href).href, { cache: "reload" });
      }));
    }).then(function () {
      return self.skipWaiting();
    })
  );
});

self.addEventListener("activate", function (e) {
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.map(function (k) {
        if (k !== CACHE) return caches.delete(k);
      }));
    }).then(function () {
      return self.clients.claim();
    })
  );
});

self.addEventListener("message", function (e) {
  if (e.data && e.data.type === "SKIP_WAITING") self.skipWaiting();
});

self.addEventListener("fetch", function (e) {
  if (e.request.method !== "GET") return;

  var url = new URL(e.request.url);
  if (url.origin !== self.location.origin) return;

  var esHTML = e.request.mode === "navigate" ||
    (e.request.headers.get("accept") || "").indexOf("text/html") !== -1;

  // El propio service worker nunca se guarda en caché: así se pueden detectar versiones nuevas.
  if (url.pathname.endsWith("/sw.js")) {
    e.respondWith(
      fetch(e.request, { cache: "no-store" }).catch(function () {
        return caches.match(e.request);
      })
    );
    return;
  }

  // El HTML va primero a la red para que las actualizaciones lleguen.
  // Si no hay internet, se usa la copia guardada.
  if (esHTML) {
    e.respondWith(
      fetch(e.request, { cache: "no-store" }).then(function (res) {
        if (res && res.status === 200) {
          var copia = res.clone();
          caches.open(CACHE).then(function (c) { c.put("./index.html", copia); });
        }
        return res;
      }).catch(function () {
        return caches.match("./index.html");
      })
    );
    return;
  }

  // Los íconos y el manifest se sirven desde caché y se actualizan en segundo plano.
  e.respondWith(
    caches.match(e.request).then(function (hit) {
      if (hit) return hit;
      return fetch(e.request).then(function (res) {
        if (res && res.status === 200) {
          var copia = res.clone();
          caches.open(CACHE).then(function (c) { c.put(e.request, copia); });
        }
        return res;
      }).catch(function () {
        return new Response("", { status: 504, statusText: "Sin conexión" });
      });
    })
  );
});
