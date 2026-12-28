// Versioned shell. Run tools/sync-version.py after release.json changes. Bump this revision, the shell marker and the icon/manifest
// revision together before replacing cached application files.
const REVISION = 'r33.1';
const scope = new URL(self.registration.scope);
const namespace = 'phsr-bonus-shell:' + scope.href + ':';
const cacheName = namespace + REVISION;
const page = new URL('index.html', scope);
const manifest = 'manifest.webmanifest?v=' + REVISION;
const updateNotice = new URL('__phsr_update_notice__', scope).href;

// Only same-scope versioned calculator shell files enter CacheStorage.
// Unknown URLs, auth/login documents, analytics, cross-site requests, and
// user-entered values are never cached. New CSS/font imports go in this list.
const assets = new Map([
  ['index.html', /^text\/html\b/i],
  [manifest, /^(application\/manifest\+json|application\/json)\b/i],
  ...['mineral-lens','nixie-motion','ui-motion','ios-native','scale-contour','fields-r4','island','threshold-r5','toast','grain','optics','folio-motion','brand','touch-motion']
    .map(name => ['assets/' + name + '.css', /^text\/css\b/i]),
  ...['calculator.mjs','assets/instrument.mjs','assets/nixie-motion.mjs','assets/ui-motion.mjs','assets/ios-native.mjs','assets/pwa.mjs','assets/toast.mjs','assets/theme.mjs','assets/touch-motion.mjs']
    .map(name => [name, /^(text|application)\/(javascript|ecmascript)\b/i]),
  ...['exo2-variable','ibm-plex-mono-medium','ibm-plex-sans-bold','ibm-plex-sans-regular','nixie-wire']
    .map(name => ['assets/fonts/' + name + '.ttf', /^(font\/ttf|application\/(octet-stream|x-font-ttf|font-sfnt))\b/i]),
  ...['grain-film-light','grain-ceramic-dark']
    .map(name => ['assets/' + name + '.png', /^image\/png\b/i]),
  ...['apple-touch-180','icon-192','icon-512','icon-maskable-512']
    .map(name => ['assets/icons/' + name + '.png?v=' + REVISION, /^image\/png\b/i])
].map(([relative,type]) => [new URL(relative, scope).href, type]));

async function shellResponse(url, type) {
  const response = await fetch(url, {
    cache: 'reload', credentials: 'same-origin', redirect: 'error'
  });
  if (!response.ok || response.redirected || response.url !== url ||
      !type.test(response.headers.get('content-type') || '') ||
      response.headers.get('vary')?.trim() === '*') {
    throw new Error('Incomplete or invalid offline shell');
  }
  if (url === page.href) {
    const control = response.headers.get('cache-control') || '';
    const html = await response.clone().text();
    // Private staging hosts may explicitly disallow storing even the shell.
    if (/\b(?:no-store|private)\b/i.test(control) ||
        !html.includes('<meta name="phsr-pwa-shell" content="' + REVISION + '">')) {
      throw new Error('Uncacheable application document');
    }
  }
  return response;
}

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const entries = await Promise.all([...assets].map(async ([url, type]) =>
      [url, await shellResponse(url, type)]));
    try {
      const cache = await caches.open(cacheName);
      await Promise.all(entries.map(([url, response]) => cache.put(url, response)));
    } catch (error) {
      await caches.delete(cacheName);
      throw error;
    }
    // No skipWaiting: never replace CSS/scripts in an open calculator.
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    let previousShell = false;
    for (const key of await caches.keys()) {
      if (!key.startsWith(namespace) || key === cacheName) continue;
      // Only a previously installed app shell counts as an update, never a
      // first visit, mere detection of a build, or another application's cache.
      try {
        const old = await (await caches.open(key)).match(page.href);
        if (old && (await old.text()).includes('<meta name="phsr-pwa-shell"')) previousShell = true;
      } catch {}
      await caches.delete(key);
    }
    if (previousShell) {
      // App metadata only, not a draft or user history. Not exposed as a URL.
      await (await caches.open(cacheName)).put(updateNotice, new Response(REVISION));
    }
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', event => {
  if (event.request.method !== 'GET') return;
  const url = new URL(event.request.url);
  if (url.origin !== scope.origin || !url.pathname.startsWith(scope.pathname)) return;
  let key = url.href;
  if (event.request.mode === 'navigate' &&
      (url.pathname === scope.pathname || url.pathname === page.pathname)) {
    key = page.href;
  }
  if (!assets.has(key)) return;
  event.respondWith((async () => {
    const fromShell = await (await caches.open(cacheName)).match(key);
    return fromShell || fetch(event.request);
  })());
});

// The matching document consumes the notice exactly once, after activation.
// Serialized consumption avoids competing tabs duplicating the toast.
let noticeQueue = Promise.resolve();
self.addEventListener('message', event => {
  const port = event.ports[0];
  if (event.data?.type !== 'PHARMA_BONUS_SHELL' || !port || !event.source?.url) return;
  let caller;
  try { caller = new URL(event.source.url); } catch { return; }
  if (caller.origin !== scope.origin || ![scope.pathname, page.pathname].includes(caller.pathname)) return;
  noticeQueue = noticeQueue.catch(() => {}).then(async () => {
    let updated = false;
    if (event.data.revision === REVISION) {
      const cache = await caches.open(cacheName);
      updated = await cache.delete(updateNotice);
    }
    port.postMessage({revision: REVISION, updated});
  });
  event.waitUntil(noticeQueue);
});
