// Mede a dificuldade: roda a lógica real de turnos.js e tatico.js sem tela, com a camada visual (interface.js e combate.js) trocada
// por funções vazias. Uso: node jogo/testes/medir.mjs [lutas por caso] [começo do nome do caso]
import { registerHooks } from 'node:module';

const N = Number(process.argv[2]) || 150;
const VISUAL = `
import { danoEm } from '${new URL('../js/dados.js', import.meta.url).href}';
const q = globalThis.qualquer;
export const texto = q, painel = q, fundo = q, botao = q, trocarCena = q, entrar = q, barraVida = q, barraMp = q, efeito = q;
export const espera = async () => {}, tween = async () => {}, projetil = async () => {};
export const aDistancia = (c) => c === 'mage' || c === 'rogue';
const spr = (x, y) => new Proxy({ x, y }, { get: (o, k) => (k in o ? o[k] : q) });
export const criarHeroi = (s, cls, x, y, alt = 1) => ({ cls, heroi: true, vivo: true, spr: spr(x, y), alt });
export const criarInimigo = (s, tex, x, y, alt = 1) => ({ tex, heroi: false, vivo: true, spr: spr(x, y), alt });
export const pular = async (s, u, x, y) => { u.spr.x = x; u.spr.y = y; };
export const ferir = async (s, u, d) => { if (!u.vivo) return; u.vida = Math.max(0, u.vida - danoEm(u, d * (1 - (u.barreira ?? 0)))); u.vivo = u.vida > 0; };
export const pararRespiro = q, sumir = q;
export const numero = q, auraDeItem = q, PROJETEIS = q;
export const posar = q;
export const adagar = async (s, u, a, f) => { await f(a); };
export const golpear = async (s, u, alvos, f) => { for (const a of alvos) await f(a); };
`;
// golpes dos monstros: só o acerto importa
const GOLPES = `
const bate = async (s, u, alvo, f) => { await f(alvo); }, nada = async () => {};
export const cuspir = bate, chicotear = bate, martelar = bate, engolir = bate, digerir = bate;
export const facada = bate, saltar = bate, duplo = async (s, u, alvo, f) => { await f(alvo); await f(alvo); };
export const agachar = nada, moedas = nada, erguerCajado = nada, atirarFogo = nada;
export const erguerMartelo = nada, desfazerMartelo = nada, devolver = nada, fundir = nada, desviar = nada, punho = nada, respingar = nada, chover = nada, soprar = nada;
export const montante = bate, varrida = async (s, u, alvo, outro, f) => { await f(alvo); if (outro) await f(outro); };
export const erguerEscudo = nada, erguerDoChao = nada, girar = nada, correr = nada, convocar = nada;
export const fogoDe = () => ({});
`;
// objeto que aceita qualquer chamada ou propriedade e não faz nada
globalThis.qualquer = new Proxy(function () {}, { get: (o, k) => (k === 'then' ? undefined : k === Symbol.toPrimitive ? () => 0 : qualquer), apply: () => qualquer, set: () => true });
globalThis.localStorage = { getItem: () => null, setItem() {} };
globalThis.Phaser = {
  Scene: class { constructor() { this.add = this.input = this.tweens = this.cameras = qualquer; this.time = { delayedCall: (ms, f) => setImmediate(f) }; } },
  Utils: { Array: { GetRandom: (a) => a[Math.floor(Math.random() * a.length)] } },
};
registerHooks({ resolve(alvo, ctx, prox) {
  if (alvo.endsWith('/pecas.js')) return { url: 'data:text/javascript,const q = globalThis.qualquer; export const casaItem = q, caber = q;', shortCircuit: true };
  if (/\/(interface|combate)\.js$/.test(alvo)) return { url: `data:text/javascript,${encodeURIComponent(VISUAL)}`, shortCircuit: true };
  if (alvo.endsWith('/comando.js')) return { url: 'data:text/javascript,const q = globalThis.qualquer; export const prepararPalco = q, comando = q, emLeque = q, ordemDaLuta = q, anelDoGolpe = q;', shortCircuit: true };
  if (alvo.endsWith('/golpes.js')) return { url: `data:text/javascript,${encodeURIComponent(GOLPES)}`, shortCircuit: true };
  if (alvo.endsWith('/som.js')) return { url: 'data:text/javascript,const q = globalThis.qualquer; export const clima = q, tocar = q, botaoSom = q, musicaFinal = q, temMusica = q;', shortCircuit: true };
  return prox(alvo, ctx);
} });
const { Turnos } = await import('../js/cenas/turnos.js');
const { Tatico } = await import('../js/cenas/tatico.js');
const { jogo } = await import('../js/progresso.js');
const { CLASSES, HEROIS, PARTES, XP_NIVEL, DIFICULDADES, INIMIGOS, LUTAS, lutaSolta, ataquesDe } = await import('../js/dados.js');
const { ITENS, LUGARES_EM_USO } = await import('../js/itens.js');
const respiro = () => new Promise((r) => { setImmediate(r); });

// `roupas`: o que cada herói veste, as mãos incluídas; sem ele, só as armas iniciais (e a espada de aço, se `espada`).
const comum = (id) => ({ id, r: 'comum' });
const INICIAL = { warrior: { arma: comum('espada-gasta') }, mage: { arma: comum('cajado-galho') }, rogue: { arma: comum('arco-simples'), apoio: comum('adaga-gasta') }, dwarf: { arma: comum('martelo-pedra') } };
const montar = (etapa, xp, espada, roupas) => {
  Object.assign(jogo, { grupo: [...CLASSES], etapa, xp, abates: {}, vida: {}, mp: {}, moedas: 100 }); // cada luta medida começa cheia, com o que roubar
  for (const c of CLASSES) jogo.veste[c] = roupas?.[c] ?? { ...INICIAL[c] };
  if (espada && !roupas) jogo.veste.warrior.arma = comum('espada-aco');
  jogo.vela = !!process.env.VELA; // com a vela da Coveira acesa
  if (process.env.ARMAS) [['warrior', 'espada-ruinas'], ['mage', 'cajado-jade'], ['rogue', 'arco-negro'], ['dwarf', 'martelo-entalhado']].forEach(([c, id]) => { jogo.veste[c] = { ...jogo.veste[c], arma: { ...comum(id), m: +process.env.ARMAS } }; }); // as da Ferreira, com tantas melhorias
};
// Para cada lugar do corpo, a peça de maior valor entre os conjuntos dados. Nas mãos, a arma nível 5 de sempre (e a adaga de aço do Ladino).
const MELHOR = { warrior: ['espada-aco'], mage: ['cajado-cristal'], rogue: ['arco-reforcado', 'adaga-aco'], dwarf: ['martelo-ferro'] };
const nasMaos = (r, [arma, apoio]) => ({ arma: { id: arma, r }, ...(apoio && { apoio: { id: apoio, r } }) });
const traje = (r, conjuntos, maos = MELHOR) => Object.fromEntries(CLASSES.map((c) => [c, { ...Object.fromEntries(LUGARES_EM_USO.filter((l) => !['arma', 'apoio'].includes(l)).flatMap((l) => {
  const [id] = Object.keys(ITENS).filter((k) => ITENS[k].de === c && ITENS[k].lugar === l && conjuntos.includes(ITENS[k].n)).sort((a, b) => ITENS[b].v - ITENS[a].v);
  return id ? [[l, { id, r }]] : [];
})), ...nasMaos(r, maos[c]) }]));
// As três formas de ocupar as mãos (o Ladino é sempre arco e adaga; o Mago não leva duas armas, e sim varinha e orbe).
const MAOS = {
  escudo: { warrior: ['espada-aco', 'warrior-escudo-10'], mage: ['varinha-cristal', 'mage-escudo-10'], rogue: MELHOR.rogue, dwarf: ['martelo-ferro', 'dwarf-escudo-10'] },
  'duas armas': { warrior: ['espada-aco', 'espada-aco'], mage: ['varinha-cristal', 'orbe'], rogue: MELHOR.rogue, dwarf: ['martelo-ferro', 'martelo-ferro'] },
  'duas maos': { warrior: ['espadao'], mage: ['cajado-cristal'], rogue: MELHOR.rogue, dwarf: ['martelo-guerra'] },
};

// atento, por turnos: interrompe martelo, fusão e engolido, defende-se do golpe pesado, confunde quem mira o mais fraco e foca um por vez.
// atento: usa habilidades e foca o mais fraco. distraído: só ataca, em alvo qualquer, e não sai do fogo.
async function turnos(atento, apoio, solta = null) {
  const s = new Turnos();
  let vezes = 0;
  s.menu = () => {
    const v = s.vivos(false).sort((a, b) => a.vida - b.vida), u = s.ativo;
    if (u.cargas === u.cargasMax) vezes += 1;
    const lista = ataquesDe(u.cls), tem = u.mp >= HEROIS[u.cls].hab.custo;
    if (atento) {
      const aberta = (e, p) => !e.fechadas.has(p), nucleo = v.find((e) => aberta(e, 'nucleo') && ((['martelo', 'montante'].includes(e.golpe?.id) && e.golpe.erguido) || e.dentro || e.golpe?.id === 'fusao'));
      const armado = v.find((e) => aberta(e, 'base') && e.golpe?.id === 'salto' && e.golpe.erguido && !e.firme), urgente = nucleo ?? armado;
      const alvejado = v.filter((e) => e.golpe?.alvo === u && !e.tonto && e.golpe.id !== 'chicote' && (!['martelo', 'montante', 'salto'].includes(e.golpe.id) || e.golpe.erguido));
      if (!urgente && u.cargas === 1 && alvejado.length && (alvejado.length > 1 || u.vida < u.max * 0.45)) { s.defender(); return; }
      if (!urgente && apoio && u.apoios.length) { // Muralha com três golpes à vista; Provocar quando um amigo fraco está na mira e o Guerreiro aguenta
        const [muralha, provocar] = u.apoios, mirados = v.filter((e) => e.golpe?.alvo && e.golpe.alvo !== u);
        const a = provocar && u.mp >= provocar.custo && u.vida > u.max * 0.6 && mirados.some((e) => e.golpe.alvo.vida < e.golpe.alvo.max * 0.4) ? provocar : u.mp >= muralha.custo && !u.armadura && v.length > 1 ? muralha : null;
        if (a) { s.apoiar(a); return; }
      }
      if (!urgente && u.cls === 'mage' && tem && v.length > 1) { s.mirar(HEROIS.mage.hab); return; }
      const alvo = urgente ?? v[0], ordem = urgente ? [nucleo ? 'nucleo' : 'base'] : alvo.escudo ? ['base', 'nucleo', 'cabeca'] : alvo.tonto ? ['nucleo', 'base', 'cabeca'] : ['cabeca', 'nucleo', 'base'];
      s.mirar(tem && u.cls !== 'mage' ? HEROIS[u.cls].hab : lista.at(-1));
      s.aoEscolher(alvo);
      s.escolherParte(ordem.find((p) => aberta(alvo, p)) ?? 'nucleo');
      return;
    }
    s.mirar(lista[Math.floor(Math.random() * lista.length)]);
    s.aoEscolher?.(Phaser.Utils.Array.GetRandom(v));
    s.escolherParte?.(Phaser.Utils.Array.GetRandom(Object.keys(PARTES).filter((p) => !s.alvo.fechadas.has(p) || s.alvo.fechadas.size === 3)));
  };
  s.create({ solta });
  while (!s.fim) await respiro();
  return [s, vezes / 4];
}
// `apoio`: o Guerreiro protege quando não tem em quem bater, e provoca quando um amigo está fraco e ele aguenta.
async function tatico(atento, apoio = atento) {
  const s = new Tatico();
  s.create();
  const d = (n, e) => { let m = 99; for (let i = 0; i < e.tam; i++) for (let j = 0; j < e.tam; j++) m = Math.min(m, Math.abs(n.c - e.c - i) + Math.abs(n.r - e.r - j)); return m; };
  while (!s.fim) {
    await respiro();
    if (s.ocupado || s.fim) continue;
    const h = s.sel;
    if (h && apoio && h.apoios.length) {
      const [muralha, provocar] = h.apoios, fraco = s.vivos(true).some((x) => x !== h && x.vida < x.max * 0.45);
      const livre = s.moveu && !s.alvos.length;
      const a = s.podeApoio(h, provocar) && h.vida > h.max * 0.5 && (fraco || (livre && h.armadura)) ? provocar : s.podeApoio(h, muralha) && livre ? muralha : null;
      if (a) { s.mirarApoio(a); s.confirmar(); continue; }
    }
    if (h && atento && s.podeHab(h) && !(s.naMarca(h.c, h.r) && !s.moveu)) { // usa a habilidade se não pegar nenhum amigo
      if (!HEROIS[h.cls].hab.tatico) { s.mirarHab(); s.usarHab([s.alvos[0]]); continue; }
      const bom = s.centros(h).find((p) => { const a = s.naArea(h, p); return a.some((o) => !o.heroi) && a.every((o) => !o.heroi); });
      if (bom) { s.mirarHab(); s.mira.centro = bom; s.confirmar(); continue; }
    }
    if (!h) { const x = s.vivos(true).find((u) => !u.agiu); if (x) s.tocar(x.c, x.r); continue; }
    if (s.alvos.length && !(atento && !s.moveu && s.naMarca(h.c, h.r))) { const a = s.alvos.sort((x, y) => x.vida - y.vida)[0]; s.tocar(...[[0, 0], [1, 0], [0, 1], [1, 1]].map(([i, j]) => [a.c + i, a.r + j])[0]); continue; }
    if (s.moveu) { s.tocar(h.c, h.r); continue; }
    const nota = (n) => (atento && s.naMarca(n.c, n.r) ? -50 : 0) - Math.abs(Math.min(...s.vivos(false).map((e) => d(n, e))) - h.alc) * 2 - n.d * 0.1;
    const n = [...s.alcance.values()].reduce((a, b) => (nota(b) > nota(a) ? b : a));
    if (n.d) s.tocar(n.c, n.r); else s.gastar(h);
  }
  return [s, s.rodada];
}

jogo.dificuldade = process.argv[4] ?? 'facil'; // facil, padrao ou dificil
if (process.env.FORCA) [DIFICULDADES[jogo.dificuldade].vida, DIFICULDADES[jogo.dificuldade].atk] = process.env.FORCA.split(',').map(Number); // para experimentar números
if (process.env.LUTA) { const [i, vida, atk] = process.env.LUTA.split(',').map(Number); Object.assign(LUTAS[i], { vida, atk }); } // idem, numa luta só: índice em LUTAS, vida, atk
if (process.env.CHEFE) { const [tex, vida, atk] = process.env.CHEFE.split(','); Object.assign(INIMIGOS[tex], { vida: +vida, atk: +atk }); } // idem, num chefe
const SO = process.argv[3]; // opcional: só os casos cujo nome começa assim
// floresta: conjunto 5 comum (e a arma nível 5), o que dá para ter depois do Slime Vermelho
const C5 = traje('comum', [5]), RARO = traje('raro', [5, 10]); // RARO: o que se junta farmando
const floresta = [4, 5, 6].flatMap((etapa, i) => [4, 5].map((nv) => [`Floresta ${i + 1} no nível ${nv}`, turnos, etapa, XP_NIVEL[nv - 1], false, C5]));
// Ruínas (fase 3) no nível 6 e 7 com o conjunto 5 raro; templo (fase 4) no 8 e 9 com o 5 e o 10 raros
const NV = (nv) => XP_NIVEL[nv - 1], C5R = traje('raro', [5]);
const ruinas = [['Ruinas', [8, 9, 10], [6, 7], C5R], ['Templo', [12, 13, 14], [8, 9], RARO]].flatMap(([onde, etapas, niveis, roupa]) => etapas.flatMap((etapa, i) => niveis.map((nv) => [`${onde} ${i + 1} no nível ${nv}`, turnos, etapa, NV(nv), false, roupa])));
const guardioes = [[6, 11, C5R, 'Duas Maos'], [7, 11, C5R, 'Duas Maos'], [8, 15, RARO, 'Esq Mago'], [9, 15, RARO, 'Esq Mago']].map(([nv, etapa, roupa, quem]) => [`${quem} no nível ${nv}`, tatico, etapa, NV(nv), false, roupa]);
for (const [nome, f, ...estado] of [...ruinas, ...guardioes, ['Luta 1', turnos, 0, 0], ['Luta 2', turnos, 1, 30], ['Luta 3', turnos, 2, 70], ...[[0, ['green-slime', 'green-slime']], [30, ['blue-slime', 'green-slime', 'blue-slime']], [330, ['blue-slime', 'green-slime', 'blue-slime']]].map(([xp, g]) => [`Mapa xp ${xp}: ${g.length}`, (a, b) => turnos(a, b, lutaSolta(g)), 1, xp]),
  ['Chefe', tatico, 3, 130, true], ['Chefe sem a espada', tatico, 3, 130], ['Chefe no nível 4', tatico, 3, 330, true], ['Chefe no nível 5', tatico, 3, 600, true],
  ['Chefe nv3 conj5 raro', tatico, 3, 130, true, traje('raro', [5])], ['Chefe nv5 lendário', tatico, 3, 600, true, traje('lendario', [5, 10])],
  ['Slime nv5 conj5 comum', tatico, 3, 600, false, C5], ['Slime nv6 conj5 comum', tatico, 3, 950, false, C5],
  ...floresta, ['Mago no nível 5', tatico, 7, 600, false, C5], ['Mago no nível 6', tatico, 7, 950, false, C5], ['Nível 10 Mago raro', tatico, 7, 3400, false, RARO], ['Nível 10 Slime raro', tatico, 3, 3400, false, RARO],
  ['Vila inicial', tatico, 3, 130], ['Mago inicial', tatico, 7, 600], ...Object.entries(MAOS).flatMap(([nome, m]) => [['vila', 3], ['Mago', 7]].map(([onde, e]) => [`N6 ${nome} ${onde}`, tatico, e, 950, false, traje('raro', [5, 10], m)])), ...[4, 5, 6].map((e, i) => [`Farm ${i + 1} nv6 raro`, turnos, e, 950, false, RARO]), ['Farm chefe nv5 raro', tatico, 3, 600, false, traje('raro', [5])], ['Farm Mago nv6 raro', tatico, 7, 950, false, RARO]].filter(([n]) => !SO || n.startsWith(SO))) {
  for (const [modo, atento, apoio] of [['atento', true, true], ['sem apoio', true, false], ['distraído', false, false]]) {
    let v = 0, vida = 0, pe = 0, rod = 0;
    for (let i = 0; i < N; i++) {
      montar(...estado);
      const [s, r] = await f(atento, apoio), h = s.todos.filter((u) => u.heroi), vivos = h.filter((u) => u.vivo);
      rod += r;
      if (vivos.length) { v++; pe += vivos.length; vida += vivos.reduce((a, u) => a + u.vida, 0) / h.reduce((a, u) => a + u.max, 0); }
    }
    const pct = (x) => `${Math.round(x * 100)}%`;
    console.log(`${nome.padEnd(21)} ${modo.padEnd(10)} vitórias ${pct(v / N)}, vida restante ${pct(vida / v || 0)}, de pé ${(pe / v || 0).toFixed(1)}, rodadas ${(rod / N).toFixed(1)}`);
  }
}
