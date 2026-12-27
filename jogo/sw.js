// Com internet, tudo vem do servidor e a cópia é renovada; sem internet, vale a cópia. Cada versão tem a sua, e uma página nunca
// junta arquivos de duas: código novo com desenho antigo dobra o herói de tamanho ao atacar.
const ESTADO = 'forja-estado', copiaDe = (v) => `forja-${v}`;
let lido = null; // { versao, semRede, completa }: o que a página aberta usa e a última versão guardada por inteiro
const estado = () => (lido ??= caches.open(ESTADO).then((c) => c.match('estado')).then((r) => r?.json() ?? {}).catch(() => ({})));
async function mudar(novo) {
  const e = { ...await estado(), ...novo };
  lido = Promise.resolve(e);
  await caches.open(ESTADO).then((c) => c.put('estado', new Response(JSON.stringify(e)))).catch(() => {});
}

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));

async function abrirPagina(e) {
  let r;
  try {
    const [pagina, v] = await Promise.all([fetch(e.request), fetch('js/versao.js', { cache: 'no-cache' })]);
    r = pagina;
    const versao = (await v.text()).match(/VERSAO = '([\d.]+)'/)?.[1];
    if (pagina.ok && versao) {
      await mudar({ versao, semRede: false });
      const copia = pagina.clone();
      e.waitUntil(caches.open(copiaDe(versao)).then((c) => c.put(e.request, copia)).catch(() => {}));
    }
    return pagina;
  } catch (erro) {
    const { completa } = await estado();
    const guardada = completa && await caches.match(e.request, { cacheName: copiaDe(completa), ignoreSearch: true });
    if (guardada) { await mudar({ versao: completa, semRede: true }); return guardada; }
    if (r) return r;
    throw erro;
  }
}

async function buscar(e) {
  const { versao, semRede } = await estado(), copiaCerta = () => (versao ? caches.match(e.request, { cacheName: copiaDe(versao), ignoreSearch: true }) : undefined);
  if (semRede) { const g = await copiaCerta(); if (g) return g; }
  try {
    const r = await fetch(e.request).catch(() => fetch(e.request)); // rede de celular falha à toa: tenta duas vezes
    if (r.status === 200 && versao && !semRede) {
      const copia = r.clone();
      e.waitUntil(caches.open(copiaDe(versao)).then((c) => c.put(e.request, copia)).catch(() => {}));
    }
    return r;
  } catch (erro) {
    const g = await copiaCerta();
    if (g) return g;
    throw erro;
  }
}

self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET' || !e.request.url.startsWith(self.registration.scope) || e.request.url.endsWith('?agora')) return; // `?agora`: a versão que está no servidor, para o jogo aberto se comparar
  e.respondWith(e.request.mode === 'navigate' ? abrirPagina(e) : buscar(e));
});

// Versão e lista do que o jogo usa (js/aparelho.js): guarda o que falta e só então solta as versões antigas.
let recados = Promise.resolve(); // um de cada vez: a segunda lista (com o que veio depois do título) espera a primeira
self.addEventListener('message', (e) => {
  const { versao, lista: pedidos, parcial } = e.data ?? {};
  if (typeof versao !== 'string' || !Array.isArray(pedidos)) return;
  const lista = pedidos.filter((u) => typeof u === 'string' && u.startsWith(self.registration.scope));
  e.waitUntil(recados = recados.catch(() => {}).then(async () => {
    const antes = await estado();
    if (antes.semRede || (antes.versao && antes.versao !== versao)) return;
    const c = await caches.open(copiaDe(versao)), tem = new Set((await c.keys()).map((r) => r.url));
    const feitos = await Promise.allSettled(lista.filter((u) => !tem.has(u)).map((u) => c.add(u)));
    if (feitos.some((f) => f.status === 'rejected')) return;
    if ((await estado()).versao !== antes.versao) return; // enquanto baixava, a página abriu em outra versão
    await mudar({ versao, semRede: false, completa: versao });
    if (!parcial) await Promise.all([...tem].filter((u) => !lista.includes(u)).map((u) => c.delete(u)));
    // 'a-ultima-forja' é a cópia única que existia até a 0.4.0
    await Promise.all((await caches.keys()).filter((k) => k === 'a-ultima-forja' || (k.startsWith('forja-') && k !== ESTADO && k !== copiaDe(versao))).map((k) => caches.delete(k)));
  }));
});
