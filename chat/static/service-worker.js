const CACHE_NAME = 'rey-chat-v1';
const urlsToCache = [
  '/',
  '/static/manifest.json',
  // Сюда можно добавить CSS и JS файлы, если они статические
];

self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => {
        return cache.addAll(urlsToCache);
      })
  );
});

self.addEventListener('fetch', event => {
  event.respondWith(
    fetch(event.request).catch(() => {
      return caches.match(event.request);
    })
  );
});