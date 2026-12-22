// Com internet, tudo vem do servidor e a cópia é renovada; sem internet, vale a cópia. Assim ninguém fica preso numa versão antiga.
const COPIA = 'a-ultima-forja';

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));

self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET' || !e.request.url.startsWith(self.registration.scope)) return;
  e.respondWith((async () => {
    try {
      const r = await fetch(e.request);
      if (r.status === 200) {
        const copia = r.clone();
        e.waitUntil(caches.open(COPIA).then((c) => c.put(e.request, copia)).catch(() => {}));
      }
      return r;
    } catch (erro) {
      const guardado = await caches.match(e.request, { ignoreSearch: true });
      if (guardado) return guardado;
      throw erro;
    }
  })());
});

// Lista do que o jogo usa (js/aparelho.js): guarda o que falta e solta o que saiu de uso.
self.addEventListener('message', (e) => {
  if (!Array.isArray(e.data)) return;
  const lista = e.data.filter((u) => typeof u === 'string' && u.startsWith(self.registration.scope));
  e.waitUntil((async () => {
    const c = await caches.open(COPIA), tem = new Set((await c.keys()).map((r) => r.url));
    await Promise.allSettled(lista.filter((u) => !tem.has(u)).map((u) => c.add(u)));
    await Promise.all([...tem].filter((u) => !lista.includes(u)).map((u) => c.delete(u)));
  })());
});
