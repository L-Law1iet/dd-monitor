// Lets browsers offer "Install" / "Add to Home Screen". It caches nothing and has no fetch handler,
// so every request, API calls included, goes straight to the network and always gets fresh data.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));
