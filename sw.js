// Garde la page pour l'ouvrir sans réseau, et affiche les alertes sur les téléphones qui ne le font pas d'eux-mêmes.
const CACHE = 'alertes-2';
const FILES = ['./', 'app.js', 'style.css', 'logo.svg', 'logo-white.svg', 'icon-180.png', 'icon-192.png', 'fr.webmanifest', 'ar.webmanifest', 'en.webmanifest'];

self.addEventListener('install', (e) => {
  self.skipWaiting();
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES)));
});
self.addEventListener('activate', (e) => e.waitUntil((async () => {
  for (const k of await caches.keys()) if (k !== CACHE) await caches.delete(k);
  await self.clients.claim();
})()));

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  e.respondWith((async () => {
    const cache = await caches.open(CACHE);
    const saved = await cache.match(e.request.mode === 'navigate' ? './' : e.request, { ignoreSearch: true });
    // Le réseau d'abord, trois secondes au plus : une urgence n'attend pas.
    const fresh = fetch(e.request).then((r) => {
      if (r.ok) cache.put(e.request.mode === 'navigate' ? './' : e.request, r.clone());
      return r;
    });
    if (!saved) return fresh;
    fresh.catch(() => {});
    return Promise.race([fresh.catch(() => saved), new Promise((r) => setTimeout(() => r(saved), 3000))]);
  })());
});

self.addEventListener('push', (e) => {
  let n = {};
  try { n = e.data.json().notification || {}; } catch { /* message illisible : on prévient quand même */ }
  e.waitUntil(self.registration.showNotification(n.title || 'DerrickSafe', {
    body: n.body || '', lang: n.lang, dir: n.dir, icon: 'icon-192.png', data: n.navigate || './', requireInteraction: !!n.requireInteraction,
  }));
});

self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  const url = new URL(e.notification.data || './', self.registration.scope);
  const target = url.href.startsWith(self.registration.scope) ? url : new URL(self.registration.scope);
  e.waitUntil((async () => {
    const [open] = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    if (!open) return self.clients.openWindow(target.href);
    open.postMessage({ hash: target.hash });
    return open.focus();
  })());
});
