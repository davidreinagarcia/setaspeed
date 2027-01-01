// Abre al instante con lo guardado y se pone al dia por detras. La API nunca pasa por aqui (api.js guarda su ultimo dato bueno).
const C = 'reino-v1', DAY = 864e5, OLD = u => u.pathname.startsWith('/img/') || u.pathname.startsWith('/fonts/');
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x !== C && x !== 'reino-next').map(x => caches.delete(x)))).then(() => self.clients.claim())));
const good = r => r.ok && r.type === 'basic' && !r.redirected;
/** Lo nuevo se guarda aparte y completo (NEXT, con la marca al final). Nunca se toca lo que esta usando una pagina abierta */
const NEXT = 'reino-next', MARK = '/lista';
async function download(cache) {
  const keys = (await cache.keys()).filter(k => { const u = new URL(k.url); return !OLD(u) && !u.search; }), got = await Promise.all(keys.map(k => fetch(k.url, { cache: 'no-cache', redirect: 'manual' })));
  if (!got.every(good)) return;
  const tag = r => r?.headers.get('etag') || r?.headers.get('last-modified'), old = await Promise.all(keys.map(k => cache.match(k)));
  if (got.every((r, i) => tag(r) && tag(r) === tag(old[i]))) return void await caches.delete(NEXT);
  await caches.delete(NEXT); const next = await caches.open(NEXT);
  await Promise.all(keys.map((k, i) => next.put(k.url, got[i]))); await next.put(MARK, new Response('ok'));
  (await self.clients.matchAll()).forEach(c => c.postMessage('nuevo'));
}
let busy = null;
const update = cache => busy ||= download(cache).finally(() => { busy = null; });
/** Solo al abrir una pagina, antes de servirle nada, entra la version nueva entera */
async function promote(cache) {
  if (busy || !(await caches.has(NEXT))) return;
  const next = await caches.open(NEXT); if (!(await next.match(MARK))) return;
  const keys = (await next.keys()).filter(k => new URL(k.url).pathname !== MARK);
  await Promise.all(keys.map(async k => cache.put(k.url, await next.match(k)))); await caches.delete(NEXT);
}
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url), nav = e.request.mode === 'navigate';
  if (e.request.method !== 'GET' || u.origin !== location.origin || u.pathname.startsWith('/api/') || u.pathname === '/widget/plan.json' || u.search.includes('entrar')) return; // ?entrar: a la red, para que Authelia pida la clave
  const key = nav && u.pathname === '/' ? u.origin + '/' : e.request;
  e.respondWith((async () => {
    const cache = await caches.open(C); if (nav) await promote(cache).catch(() => {}); const hit = await cache.match(key);
    if (hit) {
      if (nav) e.waitUntil(update(cache).catch(() => {}));
      else if (OLD(u) && !(Date.now() - Date.parse(hit.headers.get('date')) < DAY)) e.waitUntil(fetch(e.request).then(r => good(r) && cache.put(e.request, r)).catch(() => {}));
      return hit;
    }
    const r = await fetch(e.request);
    if (good(r)) await cache.put(key, r.clone());
    return r;
  })());
});
