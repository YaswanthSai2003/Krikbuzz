const cacheName = '__CACHE__'
const shell = __FILES__
self.addEventListener('install', (e) =>
  e.waitUntil(
    caches
      .open(cacheName)
      .then((c) => c.addAll(shell))
      .then(() => self.skipWaiting()),
  ),
)
self.addEventListener('activate', (e) =>
  e.waitUntil(
    (async () => {
      for (const key of await caches.keys())
        if (key.startsWith('krikbuzz-') && key !== cacheName) await caches.delete(key)
      await self.clients.claim()
    })(),
  ),
)
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url)
  if (url.origin !== location.origin || e.request.method !== 'GET' || !shell.includes(url.pathname))
    return
  e.respondWith(fetch(e.request).catch(() => caches.match(url.pathname)))
})

self.addEventListener('push', (event) => {
  if (!event.data) return
  const b = event.data.json()
  event.waitUntil(
    self.registration.showNotification('Wicket! ' + b.team + ' ' + b.totalRuns + '/' + b.wickets, {
      body: b.batter + ' is out to ' + b.bowler + ' at ' + b.overs + ' overs.',
      icon: '/mark.svg',
      tag: 'wicket-' + b.seq,
    }),
  )
})
self.addEventListener('notificationclick', (e) => {
  e.notification.close()
  e.waitUntil(self.clients.openWindow('/'))
})
