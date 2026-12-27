// Apoio de testar_atos.py.
// `servidor <semente>`: as regras do servidor, com um acaso que se repete.
// `direto <semente> <quantos> <agora>`: joga direto no progresso.js, como as cenas fazem, e devolve os atos e o jogo salvo do fim.
const [modo, semente, quantos, inicio] = process.argv.slice(2);
let agora = +inicio;
const acaso = (s) => () => { // mulberry32
  s = (s + 0x6d2b79f5) | 0;
  let t = Math.imul(s ^ (s >>> 15), 1 | s);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

if (modo === 'servidor') (await import('./regras.mjs')).servir(acaso(+semente));
else if (modo === 'medir') {
  // Roda, um a um, os atos que chegam pela entrada, e diz quais chamaram o sorteio (o do jogo ou o Math.random).
  const { readFileSync } = await import('node:fs');
  const { responder } = await import('./regras.mjs');
  const { trocarSorte } = await import('../jogo/js/sorte.js');
  let chamadas = 0;
  const fonte = acaso(+semente), contando = () => { chamadas += 1; return fonte(); };
  trocarSorte(contando);
  Math.random = contando;
  let salvo = null, aux = null, agora = +quantos;
  const sorteiam = new Set(), aceitos = new Set();
  for (const o of JSON.parse(readFileSync(0, 'utf8'))) {
    if (o.ato === '_dia') { agora += 86400; continue; }
    agora += 10;
    chamadas = 0;
    const r = responder({ agora, salvo, aux, ops: [o] });
    if (chamadas) sorteiam.add(o.ato);
    if (!r.resultados) continue;
    aceitos.add(o.ato);
    ({ salvo, aux } = JSON.parse(JSON.stringify(r)));
  }
  process.stdout.write(JSON.stringify({ sorteiam: [...sorteiam], aceitos: [...aceitos] }));
} else {
  const guardado = new Map();
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: { getItem: (k) => guardado.get(k) ?? null, setItem: (k, v) => guardado.set(k, v) } });
  const DataReal = Date;
  globalThis.Date = class extends DataReal { constructor(...a) { if (a.length) super(...a); else super(agora * 1000); } };
  const modulo = (m) => import(`../jogo/js/${m}.js`);
  const P = await modulo('progresso');
  const E = await modulo('elites');
  let sorteios = {}; // como o servidor: um sorteio por região, até uma vitória solta nela
  const D = await modulo('dados'), I = await modulo('itens'), C = await modulo('cidades'), M = await modulo('missoes'), F = await modulo('falas'), R = await modulo('runas');
  (await modulo('sorte')).trocarSorte(acaso(+semente));
  const rnd = acaso(+semente + 1); // o das escolhas, à parte do sorteio do jogo
  const n = (min, max) => min + Math.floor(rnd() * (max - min + 1));
  const um = (l) => l[Math.floor(rnd() * l.length)];
  const ops = [];
  // `_dia` não é ato: diz ao teste que o relógio andou um dia, aqui e no servidor (a torre rende por dia)
  const passarDia = () => { agora += 86400; ops.push({ ato: '_dia' }); };
  const J = () => P.jogo;
  const mapa = JSON.parse((await import('node:fs')).readFileSync(new URL('../jogo/dados/mapa.json', import.meta.url), 'utf8'));
  P.gancho.mapa = mapa;
  const regiaoEm = ([x, y]) => mapa.regioes.find((r) => r.terra.reduce((dentro, [a, b], i) => { const [c, d] = r.terra.at(i - 1);
    return (b > y) !== (d > y) && x < ((c - a) * (y - b)) / (d - b) + a ? !dentro : dentro; }, false))?.id;
  // Aplica; o que o jogo não deixou (false ou null) não vira ato, e o estado volta.
  function fazer(ato, dados, f) {
    const antes = JSON.stringify(J()), memoria = P.lerMemoria();
    const r = f();
    if (r === false || r === null) { P.trazer(JSON.parse(antes)); P.reporMemoria(memoria); return false; }
    ops.push({ ato, dados });
    return true;
  }
  const sempre = (ato, dados, f) => fazer(ato, dados, () => { f(); return true; });
  const tudoAberto = () => J().etapa >= D.ETAPA_MINA && J().torre !== 'de-pe';
  const aberta = (c) => P.turmaCompleta() && (c === 'vila' || (J().torre !== 'de-pe' && J().etapa >= (c === 'ruinas' ? D.ETAPA_RUINAS : D.ETAPA_MINA)));
  const loja = (tipos, cidade) => Object.entries(C.LOJAS).some(([q, l]) => tipos.includes(l.tipo) && (!cidade || l.cidade === cidade) && aberta(l.cidade)
    && C.lojaAberta(q, J().brasas) && (l.tipo === 'descanso' || !P.bandosEm(l.cidade).length));

  function luta() {
    const opcoes = ['solta', 'solta', 'solta', 'emboscada'];
    if (J().etapa < D.ETAPA_FIM && !(J().torre === 'de-pe' && J().etapa >= D.ETAPA_RUINAS) && !P.faltaMissao()) opcoes.push('historia', 'historia', 'historia', 'historia');
    if (J().etapa >= D.ETAPA_FLORESTA && ['de-pe', 'aberta'].includes(J().torre)) opcoes.push('torre');
    if (aberta('ruinas') && P.bandosEm('ruinas').length) opcoes.push('bando', 'bando', 'bando');
    if (J().capitaes.length) opcoes.push('capitao', 'capitao', 'capitao');
    let tipo = um(opcoes);
    if (tipo === 'emboscada' && !(J().etapa || Object.keys(J().abates).length)) tipo = 'solta';
    let ref, base, foto = null, cfg;
    if (tipo === 'historia') { const e = D.ETAPAS[J().etapa]; ref = { tipo }; cfg = e.chefe ?? e.luta; if (e.chefe) tipo = 'chefe'; }
    else if (tipo === 'torre') { ref = { tipo }; cfg = D.CHEFES['torre-arco']; }
    else if (tipo === 'bando') {
      const b = um(P.bandosEm('ruinas'));
      ref = { tipo, cidade: 'ruinas', n: b.i, onde: [n(0, 900), n(0, 900)] };
      cfg = { ...P.lutaDaqui(b.grupo, 'ruinas'), bando: { cidade: 'ruinas', n: b.i } };
      foto = { n: b.i, cidade: 'ruinas', onde: ref.onde };
    } else if (tipo === 'capitao') {
      const c = um(J().capitaes);
      ref = { tipo, ...(c.n === undefined ? { id: c.id } : { n: c.n }) };
      base = P.lutaDoCapitao(c, regiaoEm(c.n === undefined ? c.em : mapa.slimes[c.n].em));
      cfg = base;
      foto = { ...(c.n !== undefined && { n: c.n }), capitao: base.capitao };
    } else if (tipo === 'solta') {
      const num = um([0, 1, 2, 3, 4, 5, 6, ...(J().etapa >= 4 ? [7, 8, 9, 10] : []), ...(aberta('ruinas') ? [11, 12, 13, 14] : []), ...(tudoAberto() ? [15, 18, 20, 25] : [])]);
      const grupos = { 0: 'green-slime', 1: 'green-slime green-slime', 2: 'blue-slime', 3: 'green-slime blue-slime', 4: 'green-slime green-slime green-slime',
        5: 'blue-slime blue-slime', 6: 'blue-slime green-slime blue-slime', 7: 'goblin-scout hopper-goblin', 8: 'goblin-scout hopper-goblin goblin-scout',
        9: 'hopper-goblin goblin-scout', 10: 'hopper-goblin goblin-scout hopper-goblin', 11: 'skeleton-warrior skeleton-warrior', 12: 'skeleton-warrior temple-guard',
        13: 'temple-guard temple-guard', 14: 'skeleton-warrior temple-guard skeleton-warrior', 15: 'stone-golem moss-golem', 18: 'orc-warrior orc-berserker',
        20: 'skeleton-warrior temple-guard', 25: 'temple-guard skeleton-warrior temple-guard' };
      if (P.capitaoDe({ n: num })) return;
      ref = { tipo, n: num };
      // a região do grupo no mapa, como o servidor: onde o lugar tem nível, os monstros e a XP sobem
      base = P.lutaDaqui(grupos[num].split(' '), regiaoEm(mapa.slimes[num].em));
      foto = { n: num };
    } else {
      const monstros = [um(['green-slime', 'blue-slime']), um(['green-slime', 'blue-slime'])];
      ref = { tipo, regiao: 'vila', monstros };
      base = { ...P.lutaDaqui(monstros, 'vila'), emboscada: true };
      foto = { emboscada: true, daRegiao: 'vila' };
    }
    const sorteia = tipo === 'solta' || tipo === 'emboscada';
    const regiao = sorteia ? E.regiaoDe(base.inimigos) : -1;
    const sortear = () => { // como sortearDe e lutaDoSorteio de regras.mjs
      let g = sorteios[regiao];
      if (!g) {
        const { elite, mistura } = P.sorteio, vistos = [], misturas = [];
        P.sorteio.elite = () => vistos[vistos.push(elite()) - 1];
        P.sorteio.mistura = () => misturas[misturas.push(mistura()) - 1];
        const luta = P.talvezElite(base);
        Object.assign(P.sorteio, { elite, mistura });
        g = sorteios[regiao] = { surge: !!luta.elite, qual: vistos[1] ?? 0, mistura: misturas };
      }
      let k = 0;
      cfg = P.misturar(g.surge ? E.lutaComElite(base, () => g.qual) : base, () => (g.mistura[k++] ??= P.sorteio.mistura()));
    };
    const abrir = () => {
      if (sorteia) sempre('talvezElite', { luta: ref }, sortear);
      sempre('fotografarLuta', { luta: ref }, () => P.fotografarLuta(foto && { ...foto, grupo: [...cfg.inimigos], ...(cfg.regiao && { regiao: cfg.regiao }),
        ...(cfg.piso && { piso: cfg.piso }), ...(cfg.mais && { mais: cfg.mais }), ...(cfg.visita && { visita: cfg.visita }) }, tipo === 'torre'));
    };
    abrir();
    const monstros = (cfg.inimigos ?? [cfg.tex]).map((t) => D.INIMIGOS[t]);
    if (monstros.some((m) => m.osso) && J().vela) fazer('gastarVela', {}, () => P.gastarVela());
    const pocoes = () => Object.keys(J().pocoes).filter((k) => J().pocoes[k] > 0);
    if (rnd() < 0.3 && pocoes().length) { const id = um(pocoes()); fazer('gastarPocao', { id }, () => P.gastarPocao(id)); }
    if (monstros.some((m) => m.golpes?.includes('roubo')) && rnd() < 0.5) {
      let levado = 0;
      sempre('furtar', {}, () => { levado = P.furtar(D.GOLPES.roubo.moedas); });
      if (levado && rnd() < 0.7) sempre('recuperar', { n: levado }, () => P.recuperar(levado));
    }
    if (rnd() < 0.05) { // jogo fechado no meio: volta à foto e recomeça a mesma luta
      sempre('retomarLuta', {}, () => P.retomarLuta());
      if (sorteia) ops.push({ ato: 'talvezElite', dados: { luta: ref } });
      sempre('fotografarLuta', { luta: ref }, () => P.fotografarLuta(foto && { ...foto, grupo: [...cfg.inimigos], ...(cfg.regiao && { regiao: cfg.regiao }),
        ...(cfg.piso && { piso: cfg.piso }), ...(cfg.mais && { mais: cfg.mais }), ...(cfg.visita && { visita: cfg.visita }) }, tipo === 'torre'));
    }
    const campo = P.emCampo({ historia: !foto, chefe: tipo === 'chefe' || tipo === 'torre' });
    const apoios = campo.flatMap((c) => D.apoiosDe(c, P.nivelDoHeroi(c))).filter((a) => D.DURAM.includes(a.id));
    const herois = campo.map((cls, i) => {
      const max = D.atributos(cls, P.nivelDoHeroi(cls), J().veste[cls]), vivo = i === 0 || rnd() < 0.85;
      const efeitos = apoios.length && rnd() < 0.3 ? { [um(apoios).id]: n(1, 3) } : {};
      return { cls, vivo, vida: vivo ? n(1, max.vida) : 0, mp: n(0, max.mp), efeitos };
    });
    const completos = () => herois.map((u) => ({ ...u, max: D.atributos(u.cls, P.nivelDoHeroi(u.cls), J().veste[u.cls]).vida }));
    const fim = rnd();
    const solta = !!foto;
    if (fim < (solta ? 0.75 : 0.85)) { // as soltas perdem mais, para haver capitão
      const feitos = {};
      if (monstros.some((m) => !m.corpo)) feitos.nucleo = n(0, 3);
      if (monstros.some((m) => m.golpes?.includes('salto'))) feitos.saltos = n(0, 2);
      if (monstros.some((m) => m.osso)) feitos.quebrados = n(0, monstros.filter((m) => m.osso).length);
      feitos.aparos = n(0, 3);
      const chamado = tipo === 'chefe' ? (cfg.reforco ?? cfg.golpes.chamar)?.tex : null; // o Golem de Ferro não chama ninguém
      const invocados = tipo === 'chefe' ? (chamado ? n(0, 2) : 0) : undefined;
      sempre('vencer', { herois, feitos, ...(invocados !== undefined && { invocados }) }, () => {
        const lutadores = completos();
        for (const [k, v] of Object.entries(feitos)) for (let i = 0; i < v; i++) P.marcar(k);
        const derrotados = tipo === 'torre' ? [cfg.tex] : tipo === 'chefe' ? [cfg.tex, ...Array(invocados).fill(chamado)] : undefined;
        P.vencer(cfg, { herois: lutadores, derrotados });
        if (sorteia) delete sorteios[regiao];
        if (cfg.capitao && !sorteios[E.regiaoDe(cfg.inimigos)]?.surge) delete sorteios[E.regiaoDe(cfg.inimigos)];
      });
    } else if (solta && fim < 0.81) sempre('fugir', { herois }, () => P.fugir(completos()));
    else if (fim < 0.96) {
      const antes = J().luta, mapa = J().mapa;
      sempre('perder', {}, () => { P.perder(campo); if (sorteia && cfg.elite) delete sorteios[regiao]; });
      if (!solta && rnd() < 0.7) sempre('repetirLuta', { mapa }, () => P.repetirLuta(antes, mapa));
    } else sempre('apagarLuta', {}, () => P.apagarLuta());
  }

  const bolso = (lista) => { const i = n(0, lista.length - 1); return [i, lista[i]]; };
  const atos = [
    () => sempre('mover', ...(() => { const mapa = rnd() < 0.2 ? null : [n(0, 3712), n(0, 1440)]; return [{ mapa }, () => { J().mapa = mapa; P.salvar(); }]; })()),
    () => { const ms = n(1000, 9000); sempre('passarNoMapa', { ms }, () => P.passarNoMapa(ms)); },
    () => { const d = um(Object.keys(D.DIFICULDADES)); sempre('mudarDificuldade', { dificuldade: d }, () => P.mudarDificuldade(d)); },
    () => { const marca = um(['intro', 'itemContado', ...P.FINS.map((f) => f.marca)]);
      if (J().etapa >= ({ intro: 0, itemContado: 3 }[marca] ?? P.FINS.find((f) => f.marca === marca)?.etapa)) sempre('contar', { marca }, () => { J()[marca] = true; P.salvar(); }); },
    () => { const num = tudoAberto() ? n(0, 11) : 0, tipo = num ? ['bau-madeira', 'bau-madeira', 'bau-ferro', 'bau-forja', 'bau-madeira', 'bau-madeira', 'bau-ferro', 'bau-forja', 'bau-madeira', 'bau-madeira', 'bau-ferro', 'bau-forja'][num] : 'bau-madeira';
      if (P.turmaCompleta()) fazer('abrirBau', { n: num }, () => P.abrirBau(num, tipo)); },
    () => { const nome = um(Object.keys(F.REVELAM)); if (P.aOuvir(nome)) sempre('ouvir', { nome }, () => P.ouvir(nome)); },
    () => { const cls = um(J().liberados); fazer('alternarNoGrupo', { cls }, () => P.alternarNoGrupo(cls)); },
    () => { if (J().etapa >= D.ETAPA_FLORESTA) fazer('erguerTorre', {}, () => P.erguerTorre()); },
    () => { if (J().torre !== 'nossa') return; if (rnd() < 0.5 && ops.filter((o) => o.ato === '_dia').length < 5) passarDia(); fazer('recolherTorre', {}, () => P.recolherTorre()); },
    () => { if (!aberta('vila')) return; const cidade = um(['vila', 'ruinas']); if (!aberta(cidade) || P.bandosEm(cidade).length) return;
      sempre('quadro', { cidade }, () => P.quadro(cidade));
      const id = um(P.listaDe(cidade).quadro); if (id) fazer('aceitar', { id }, () => P.aceitar(id));
      if (!fazer('receber', { cidade }, () => P.receber(cidade)) && rnd() < 0.05) fazer('desistir', { cidade }, () => P.desistir(cidade)); },
    () => { for (const [cidade, c] of Object.entries(C.CIDADES)) {
      if (!aberta(cidade)) continue;
      if (cidade === 'montanha') fazer('infestar', {}, () => P.infestar());
      for (const quem of [...Object.keys(c.moradores), ...(c.chega ? [c.chega.quem] : [])]) {
        const m = P.missaoCom(quem);
        if (m) sempre('tratar', { quem, id: m.id, tipo: m.tipo }, () => P.tratar(m));
      }
    } },
    () => { const id = um(Object.keys(I.POCAO)); if (loja(['pocoes'])) fazer('comprarPocao', { id }, () => P.comprarPocao(id)); },
    () => { const cidade = um(['vila', 'ruinas']); if (!loja(['banca'], cidade)) return;
      sempre('abrirBanca', { cidade }, () => P.abrirBanca(cidade));
      const itens = J()[cidade === 'vila' ? 'banca' : 'bancaRuinas'].itens; if (!itens.length) return;
      const [i, item] = bolso(itens); fazer('comprarPeca', { cidade, i, id: item.id, r: item.r }, () => P.comprarPeca(item, cidade)); },
    () => { const id = um(I.ARMAS_DE_LOJA); if (loja(['armas']) && J().liberados.includes(I.ITENS[id].de)) fazer('comprarArma', { id }, () => P.comprarArma(id)); },
    () => { if (loja(['vela'])) fazer('acenderVela', {}, () => P.acenderVela()); },
    () => { if (!loja(['banca']) || !J().bolsa.length) return; const [i, item] = bolso(J().bolsa); fazer('vender', { i, id: item.id, r: item.r }, () => P.vender(item)); },
    () => { if (!loja(['armas', 'melhorar'])) return; const cls = um(J().liberados), runa = um(Object.keys(R.RUNAS)), pos = n(0, 2);
      um([() => fazer('melhorar', { cls }, () => P.melhorar(cls)), () => fazer('encaixar', { cls, runa }, () => P.encaixar(cls, runa)),
        () => fazer('tirarRuna', { cls, pos }, () => P.tirarRuna(cls, pos)), () => fazer('abrirEncaixe', { cls }, () => P.abrirEncaixe(cls))])(); },
    () => { if (loja(['descanso'])) fazer('descansar', {}, () => P.descansar()); },
    () => { if (loja(['pocoes'], 'vila')) fazer('comprarLugar', {}, () => P.comprarLugar()); },
    () => { if (!J().bolsa.length) return; const [i, item] = bolso(J().bolsa), mao = rnd() < 0.2 ? 'apoio' : undefined;
      fazer('equipar', { i, id: item.id, r: item.r, ...(mao && { mao }) }, () => P.equipar(item, mao)); },
    () => { const cls = um(D.CLASSES), lugar = um(I.LUGARES_EM_USO); if (J().veste[cls][lugar]) fazer('desequipar', { cls, lugar }, () => P.desequipar(cls, lugar)); },
    () => { const cls = um(J().liberados), id = um(Object.keys(I.POCAO)); fazer('usarPocao', { cls, id }, () => P.usarPocao(cls, id)); },
  ];
  atos.push(...atos.slice(-1), ...atos.slice(-1), ...atos.filter((f) => f.toString().includes('tirarRuna')));


  P.trazer(P.lerArquivo('{"versao":5}'));
  for (const cls of ['mage', 'rogue', 'dwarf']) sempre('liberar', { cls }, () => P.liberar(cls));
  let recomecou = false;
  while (ops.filter((o) => o.ato !== '_dia').length < +quantos) {
    if (!recomecou && ops.length > quantos * 0.85) { // um jogo novo no meio do caminho também é ato
      recomecou = true;
      sempre('comecarNovo', {}, () => P.comecarNovo());
      sorteios = {};
      for (const cls of ['mage', 'rogue', 'dwarf']) sempre('liberar', { cls }, () => P.liberar(cls));
    }
    if (rnd() < 0.3) luta(); else um(atos)();
  }
  process.stdout.write(JSON.stringify({ ops, salvo: P.jogo }));
}
