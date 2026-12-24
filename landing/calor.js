/* Mapa de calor anônimo: quanto tempo cada parte da página fica no meio da tela e onde se clica.
   Sem cookie, sem guardar nada no navegador e sem código de visita: vão só somas e o tipo de tela. */
(() => {
  if (location.hostname !== 'forja.glamos.online') return;
  const PARTES = ['abertura', 'forjas', 'herois', 'personagens', 'drops', 'fases', 'ceifador', 'jogo', 'novidades', 'final'];
  // a primeira regra que casar vale
  const ALVOS = [['footer a', 'rodape'], ['.som', 'som'], ['a[href="jogar/"]', 'jogar'], ['a[href="design/"]', 'design'],
    ['a[href*="github.com"]', 'github'], ['#final .botao:not(.vazado)', 'comentar'], ['a[href*="youtube.com"]', 'video'], ['.inscrever button', 'inscrever']];
  const PARADO = 30000, ENVIO = 20, CLIQUES = 30;
  const secoes = PARTES.map((id) => document.getElementById(id));
  const rodape = document.querySelector('footer');
  const vistas = new Set(), tempo = new Map();
  // celular deitado também é celular: vale o lado menor da tela de toque
  const toque = matchMedia('(pointer: coarse)').matches, tela = Math.min(innerWidth, innerHeight) < 600 && (toque || innerWidth < 600) ? 'celular' : toque || innerWidth < 1024 ? 'tablet' : 'computador';
  let novas = [], cliques = [], acao = Date.now(), passos = 0;

  // medida na página inteira: inclui a altura que as cenas presas ocupam na rolagem. O rodapé conta como parte do final.
  const caixa = (i) => {
    const s = secoes[i], r = (s.closest('.pin-spacer') || s).getBoundingClientRect();
    return { topo: r.top, base: i === PARTES.length - 1 && rodape ? rodape.getBoundingClientRect().bottom : r.bottom };
  };
  const decimo = (v) => Math.min(9, Math.max(0, Math.floor(v * 10)));

  function contar() {
    if (document.visibilityState !== 'visible' || Date.now() - acao > PARADO) return;
    const meio = innerHeight / 2;
    PARTES.forEach((p, i) => {
      if (!secoes[i]) return;
      const { topo, base } = caixa(i);
      if (topo < innerHeight - 1 && base > 1 && !vistas.has(p)) { vistas.add(p); novas.push(p); }
      if (topo <= meio && base > meio) {
        const chave = `${p} ${decimo((meio - topo) / (base - topo))}`;
        tempo.set(chave, (tempo.get(chave) || 0) + 1);
      }
    });
  }

  function enviar() {
    if (!novas.length && !tempo.size && !cliques.length) return;
    const corpo = JSON.stringify({
      tela,
      vistas: novas,
      tempo: [...tempo].map(([chave, s]) => { const [p, f] = chave.split(' '); return { p, f: Number(f), s }; }),
      cliques,
    });
    // o que saiu não vai de novo; se o envio falhar, perde-se a contagem e o site segue igual
    novas = []; cliques = []; tempo.clear();
    try {
      fetch('/api/calor', { method: 'POST', keepalive: true, credentials: 'omit', referrerPolicy: 'no-referrer',
        headers: { 'Content-Type': 'application/json' }, body: corpo }).catch(() => {});
    } catch { /* navegador sem suporte */ }
  }

  addEventListener('click', (e) => {
    acao = Date.now();
    if (!(e.target instanceof Element) || cliques.length >= CLIQUES) return;
    const alvo = e.target.closest('a, button');
    // pelo teclado não há ponto do clique: vale o meio do que foi acionado
    const r = e.detail === 0 && alvo ? alvo.getBoundingClientRect() : null;
    const x = r ? r.left + r.width / 2 : e.clientX, y = r ? r.top + r.height / 2 : e.clientY;
    const dentro = e.target.closest('section, footer');
    let i = dentro ? (dentro === rodape ? PARTES.length - 1 : secoes.indexOf(dentro)) : -1;
    // botão fixo na tela (som): vale a parte que está embaixo dele
    if (i < 0) i = secoes.findIndex((s, n) => s && caixa(n).topo <= y && caixa(n).base > y);
    if (i < 0) return;
    const { topo, base } = caixa(i);
    cliques.push({ p: PARTES[i], x: decimo(x / document.documentElement.clientWidth), y: decimo((y - topo) / (base - topo)),
      a: (alvo && ALVOS.find(([regra]) => alvo.matches(regra))?.[1]) || null });
  }, true);

  for (const tipo of ['scroll', 'pointermove', 'pointerdown', 'touchstart', 'touchmove', 'keydown', 'wheel']) {
    addEventListener(tipo, () => { acao = Date.now(); }, { passive: true, capture: true });
  }
  setInterval(() => { contar(); if (++passos % ENVIO === 0) enviar(); }, 1000);
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') enviar(); else acao = Date.now(); });
  addEventListener('pagehide', enviar);
})();
