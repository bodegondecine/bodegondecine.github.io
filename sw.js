// Bodegón de Cine — guarda la página y la carta para que abra rápido (y sin internet).
const V = 'bodegon-v1';
const BASE = ['./', 'index.html', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(V).then(c => c.addAll(BASE)));
  self.skipWaiting();
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))));
  self.clients.claim();
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return; // afiches: los maneja el navegador

  if (url.pathname.endsWith('/data/movies.json')) {
    // La carta: se muestra la guardada al instante y se actualiza por detrás
    e.respondWith(caches.open(V).then(async c => {
      const guardada = await c.match(req);
      const nueva = fetch(req).then(r => { if (r.ok) c.put(req, r.clone()); return r; }).catch(() => guardada);
      return guardada || nueva;
    }));
    return;
  }

  // Resto de la página: primero internet, si no hay, lo guardado
  e.respondWith(
    fetch(req).then(r => {
      if (r.ok) { const copia = r.clone(); caches.open(V).then(c => c.put(req, copia)); }
      return r;
    }).catch(() => caches.match(req).then(r => r || caches.match('index.html')))
  );
});
