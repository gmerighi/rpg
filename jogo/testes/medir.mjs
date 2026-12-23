// Mede a dificuldade: roda a lógica real de turnos.js e tatico.js sem tela, com a camada visual (interface.js e combate.js) trocada
// por funções vazias. Uso: node jogo/testes/medir.mjs [lutas por caso] [começo do nome do caso]
import { registerHooks } from 'node:module';

const N = Number(process.argv[2]) || 150;
const VISUAL = `
import { danoEm } from '${new URL('../js/dados.js', import.meta.url).href}';
const q = globalThis.qualquer;
export const texto = q, painel = q, fundo = q, botao = q, trocarCena = q, entrar = q, barraVida = q, efeito = q;
export const espera = async () => {}, tween = async () => {}, projetil = async () => {};
export const aDistancia = (c) => c === 'mage' || c === 'rogue';
const spr = (x, y) => new Proxy({ x, y }, { get: (o, k) => (k in o ? o[k] : q) });
export const criarHeroi = (s, cls, x, y, alt = 1) => ({ cls, heroi: true, vivo: true, spr: spr(x, y), alt });
export const criarInimigo = (s, tex, x, y, alt = 1) => ({ tex, heroi: false, vivo: true, spr: spr(x, y), alt });
export const pular = async (s, u, x, y) => { u.spr.x = x; u.spr.y = y; };
export const ferir = async (s, u, d) => { if (!u.vivo) return; u.vida = Math.max(0, u.vida - danoEm(u, d)); u.vivo = u.vida > 0; };
export const numero = q, auraDeItem = q;
export const adagar = async (s, u, a, f) => { await f(a); };
export const golpear = async (s, u, alvos, f) => { for (const a of alvos) await f(a); };
`;
// golpes dos monstros: só o acerto importa
const GOLPES = `
const bate = async (s, u, alvo, f) => { await f(alvo); }, nada = async () => {};
export const cuspir = bate, chicotear = bate, martelar = bate, engolir = bate, digerir = bate;
export const erguerMartelo = nada, desfazerMartelo = nada, devolver = nada, fundir = nada, desviar = nada, punho = nada, respingar = nada, chover = nada, soprar = nada;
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
  if (alvo.endsWith('/som.js')) return { url: 'data:text/javascript,const q = globalThis.qualquer; export const clima = q, tocar = q, botaoSom = q, musicaFinal = q;', shortCircuit: true };
  return prox(alvo, ctx);
} });
const { Turnos } = await import('../js/cenas/turnos.js');
const { Tatico } = await import('../js/cenas/tatico.js');
const { jogo } = await import('../js/progresso.js');
const { CLASSES, HEROIS, PARTES, INIMIGOS, lutaSolta, ataquesDe } = await import('../js/dados.js');
const { ITENS, LUGARES_EM_USO } = await import('../js/itens.js');
const respiro = () => new Promise((r) => { setImmediate(r); });

// `roupas`: o que cada herói veste além da arma; sem ele, só a arma inicial (e a espada de aço, se `espada`).
const montar = (etapa, xp, espada, roupas) => {
  Object.assign(jogo, { grupo: [...CLASSES], etapa, xp, abates: {} });
  for (const c of CLASSES) jogo.veste[c] = roupas?.[c] ?? { arma: { id: Object.keys(ITENS).find((k) => ITENS[k].de === c && ITENS[k].lugar === 'arma' && (!ITENS[k].v || (espada && c === 'warrior'))), r: 'comum' } };
  if (espada && !roupas) jogo.veste.warrior.arma = { id: 'espada-aco', r: 'comum' };
};
// Para cada lugar do corpo, a peça de maior valor entre os conjuntos dados (a arma nível 5 é a melhor que existe).
const traje = (r, conjuntos) => Object.fromEntries(CLASSES.map((c) => [c, Object.fromEntries(LUGARES_EM_USO.flatMap((l) => {
  const [id] = Object.keys(ITENS).filter((k) => ITENS[k].de === c && ITENS[k].lugar === l && (l === 'arma' ? ITENS[k].v > 0 : conjuntos.includes(ITENS[k].n))).sort((a, b) => ITENS[b].v - ITENS[a].v);
  return id ? [[l, { id, r }]] : [];
}))]));

// atento, por turnos: interrompe martelo, fusão e engolido, defende-se do golpe pesado, confunde quem mira o mais fraco e foca um por vez.
// atento: usa habilidades e foca o mais fraco. distraído: só ataca, em alvo qualquer, e não sai do fogo.
async function turnos(atento, apoio, solta = null) {
  const s = new Turnos();
  let vezes = 0;
  s.menu = () => {
    vezes += 1;
    const v = s.vivos(false).sort((a, b) => a.vida - b.vida), u = s.ativo;
    const lista = ataquesDe(u.cls);
    if (atento) {
      const aberta = (e, p) => !e.fechadas.has(p), urgente = v.find((e) => aberta(e, 'nucleo') && (e.golpe?.erguido || e.dentro || e.golpe?.id === 'fusao'));
      const alvejado = v.filter((e) => e.golpe?.alvo === u && !e.tonto && e.golpe.id !== 'chicote' && (e.golpe.id !== 'martelo' || e.golpe.erguido));
      if (!urgente && alvejado.length && (alvejado.length > 1 || u.vida < u.max * 0.45)) { s.defender(); return; }
      if (!urgente && u.cls === 'mage' && u.usos && v.length > 1) { s.mirar(HEROIS.mage.hab); return; }
      const alvo = urgente ?? v[0], ordem = urgente ? ['nucleo'] : alvo.tonto ? ['nucleo', 'base', 'cabeca'] : ['cabeca', 'nucleo', 'base'];
      s.mirar(u.usos && u.cls !== 'mage' ? HEROIS[u.cls].hab : lista.at(-1));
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

const SO = process.argv[3]; // opcional: só os casos cujo nome começa assim
for (const [nome, f, ...estado] of [['Luta 1', turnos, 0, 0], ['Luta 2', turnos, 1, 30], ['Luta 3', turnos, 2, 70], ...[[0, ['green-slime', 'green-slime']], [30, ['blue-slime', 'green-slime', 'blue-slime']], [330, ['blue-slime', 'green-slime', 'blue-slime']]].map(([xp, g]) => [`Mapa xp ${xp}: ${g.length}`, (a, b) => turnos(a, b, lutaSolta(g)), 1, xp]),
  ['Chefe', tatico, 3, 130, true], ['Chefe sem a espada', tatico, 3, 130], ['Chefe no nível 4', tatico, 3, 330, true], ['Chefe no nível 5', tatico, 3, 600, true],
  ['Chefe nv3 conj5 raro', tatico, 3, 130, true, traje('raro', [5])], ['Chefe nv5 lendário', tatico, 3, 600, true, traje('lendario', [5, 10])]].filter(([n]) => !SO || n.startsWith(SO))) {
  for (const [modo, atento, apoio] of [['atento', true, true], ...(f === tatico ? [['sem apoio', true, false]] : []), ['distraído', false, false]]) {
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
