// Mede a dificuldade: roda a lógica real de turnos.js e tatico.js sem tela, com a camada visual (interface.js e combate.js) trocada
// por funções vazias. Uso: node jogo/testes/medir.mjs [lutas por caso] [começo do nome do caso] [facil|padrao|dificil]
// GRUPO=warrior,mage muda quem está em campo (sem isto, os primeiros da lista de classes).
// ELITE=1 troca um monstro de cada luta por turnos pelo elite dele; ELITE=0 mede sem, com os mesmos casos (inclui as "Solta").
// RUNAS=gelo,gelo,gelo põe essas pedras na arma de todos.
// CAPITAO=1|2|3 põe toda luta solta contra um capitão com essas vitórias. ROUPA=inicial|c5|c5r|raro troca a roupa dos casos "Inf" (sem ela, a rara).
// FERIDOS=1 põe toda luta solta contra o grupo que os soldados já enfrentavam (a briga da ronda, no mapa).
// INFESTA=n mede só a Infestação (casos "Inf") com n níveis a mais em tudo, a Mina incluída; 0 é sem ela.
// POCOES=pocao-vida:10,brasa-vida:2 dá essas poções a cada luta contra chefe; o atento as usa. MODOS=atento,distraído escolhe os jogadores.
// LIVROS=redemoinho:0,meteoro:2 dá essas magias dos livros, com o degrau da cidade; o atento passa a escolher a de dano que mais rende por ação.
import { registerHooks } from 'node:module';
import { readFileSync } from 'node:fs';

const N = Number(process.argv[2]) || 150;
const VISUAL = `
import { danoEm } from '${new URL('../js/dados.js', import.meta.url).href}';
const q = globalThis.qualquer;
export const texto = q, painel = q, fundo = q, botao = q, trocarCena = q, entrar = q, barraVida = q, barraMp = q, efeito = q;
export const antes = {}; // conta.js se inscreve aqui; sem conta, nada muda
export const espera = async () => {}, tween = async () => {}, projetil = async () => {};
export const aDistancia = (c) => c === 'mage' || c === 'rogue';
const spr = (x, y) => new Proxy({ x, y }, { get: (o, k) => (k in o ? o[k] : q) });
export const criarHeroi = (s, cls, x, y, alt = 1) => ({ cls, heroi: true, vivo: true, spr: spr(x, y), alt });
export const criarInimigo = (s, tex, x, y, alt = 1) => ({ tex, heroi: false, vivo: true, spr: spr(x, y), alt });
export const pular = async (s, u, x, y) => { u.spr.x = x; u.spr.y = y; };
export const ferir = async (s, u, d, critico, golpe) => { if (!u.vivo || (s.esquiva && u.heroi)) return; u.vida = Math.max(0, u.vida - danoEm(u, d * (u.sofre?.mult ?? 1) * (1 - (u.barreira ?? 0)), golpe)); u.vivo = u.vida > 0; if (!u.vivo) u.favor = null; u.estrutura?.(); };
export const pararRespiro = q, sumir = q;
export const dispensar = (u) => { u.favor = null; };
export const numero = q, auraDeItem = q, PROJETEIS = q, FX_MAGIA = {};
export const posar = q;
export const adagar = async (s, u, a, f) => { await f(a); };
export const golpear = async (s, u, alvos, f) => { for (const a of alvos) await f(a); };
`;
// golpes dos monstros: o desenho não importa, mas o que o golpe guarda no monstro (`arma`, `base`) a luta lê, e os dublês guardam igual a golpes.js
const GOLPES = `
const bate = async (s, u, alvo, f) => { await f(alvo); }, nada = async () => {};
const arma = (base) => async (s, u) => { u.arma = true; u.base = base; };
const solta = (u) => { u.arma = u.base = null; };
const desce = async (s, u, alvo, f) => { solta(u); await f(alvo); };
const pose = (base) => async (s, u) => { u.base = base; };
export const cuspir = bate, chicotear = bate, martelar = desce, digerir = bate;
export const engolir = async (s, u, alvo, f) => { u.base = 'cheio'; await f(alvo); };
export const facada = bate, saltar = desce, duplo = async (s, u, alvo, f) => { await f(alvo); await f(alvo); };
export const agachar = arma('agachar'), moedas = nada, erguerCajado = pose('erguer'), atirarFogo = pose(null);
export const erguerMartelo = arma('armar'), desfazerMartelo = (s, u) => { if (u.arma) solta(u); }, devolver = pose(null), fundir = nada, desviar = nada, punho = nada, respingar = nada, chover = pose(null), soprar = nada;
export const montante = desce, varrida = async (s, u, alvo, outro, f) => { await f(alvo); if (outro) await f(outro); };
export const erguerEscudo = nada, erguerDoChao = pose(null), girar = pose(null), correr = pose(null), convocar = pose('armar'), pisar = pose(null);
export const machadada = bate, machados = async (s, u, alvo, f) => { await f(alvo); await f(alvo); }, socar = desce, enredar = bate, esquecerCorpos = nada;
export const tremer = async (s, u, alvo, outro, f) => { await f(alvo); if (outro) await f(outro); }, gritar = nada, brotar = nada;
export const explodir = async (s, u, alvos, f) => { solta(u); for (const a of alvos) await f(a); };
export const sumirNaSombra = nada, soltarAlma = nada;
export const fogoDe = () => ({});
`;
// objeto que aceita qualquer chamada ou propriedade e não faz nada
globalThis.qualquer = new Proxy(function () {}, { get: (o, k) => (k === 'then' ? undefined : k === Symbol.toPrimitive ? () => 0 : qualquer), apply: () => qualquer, set: () => true });
globalThis.localStorage = { getItem: () => null, setItem() {} };
globalThis.Phaser = {
  Scene: class { constructor() { this.add = this.input = this.tweens = this.cameras = this.load = this.textures = this.anims = this.events = qualquer; this.time = { delayedCall: (ms, f) => setImmediate(f) }; } },
  Utils: { Array: { GetRandom: (a) => a[Math.floor(Math.random() * a.length)] } },
};
registerHooks({ resolve(alvo, ctx, prox) {
  if (alvo.endsWith('/pecas.js')) return { url: 'data:text/javascript,const q = globalThis.qualquer; export const casaItem = q, caber = q;', shortCircuit: true };
  if (/\/(interface|combate)\.js$/.test(alvo)) return { url: `data:text/javascript,${encodeURIComponent(VISUAL)}`, shortCircuit: true };
  if (alvo.endsWith('/comando.js')) return { url: 'data:text/javascript,const q = globalThis.qualquer; export const prepararPalco = q, comando = q, emLeque = q, ordemDaLuta = q, anelDoGolpe = q;', shortCircuit: true };
  if (alvo.endsWith('/capitao.js')) return { url: 'data:text/javascript,export const enfeitar = globalThis.qualquer;', shortCircuit: true };
  if (alvo.endsWith('/golpes.js')) return { url: `data:text/javascript,${encodeURIComponent(GOLPES)}`, shortCircuit: true };
  // quem leva as brasas: PORTADOR=warrior|mage|rogue|dwarf; sem isto, o primeiro em campo
  if (alvo.endsWith('/brasas.js')) return { url: 'data:text/javascript,export const escolherPortador = async (s, g) => (g.includes(process.env.PORTADOR) ? process.env.PORTADOR : g[0]);', shortCircuit: true };
  if (alvo.endsWith('/som.js')) return { url: 'data:text/javascript,const q = globalThis.qualquer; export const clima = q, tocar = q, tocarMagia = q, botaoSom = q, musicaFinal = q, temMusica = q;', shortCircuit: true };
  return prox(alvo, ctx);
} });
const { Turnos } = await import('../js/cenas/turnos.js');
const { Tatico } = await import('../js/cenas/tatico.js');
const { jogo } = await import('../js/progresso.js');
const { MAGIAS, acoesDe, INFESTACAO, CLASSES, NO_CAMPO, HEROIS, PARTES, XP_NIVEL, DIFICULDADES, INIMIGOS, LUTAS, lutaSolta, ataquesDe, daTempo, ETAPAS, GOLPES: GOLPES_DO_JOGO, REGIOES, EMBOSCADA } = await import('../js/dados.js');
const ERGUEM = ['martelo', 'montante', 'soco', 'congelar', 'explosao']; // os pesados que o golpe no peito cancela
const { ITENS, LUGARES_EM_USO } = await import('../js/itens.js');
const { CIDADES } = await import('../js/cidades.js');
const respiro = () => new Promise((r) => { setImmediate(r); });
const elites = process.env.ELITE === '1' ? await import('../js/elites.js') : null;
const { sorteio, lutaDaqui } = await import('../js/progresso.js');
const INFESTA = process.env.INFESTA === undefined ? null : +process.env.INFESTA;
if (INFESTA !== null) Object.assign(INFESTACAO, { resto: INFESTA, mina: INFESTA, chefe: { facil: INFESTA, padrao: INFESTA, dificil: INFESTA } });
sorteio.elite = () => 1; // o elite entra só por ELITE=1
const { runicoPronto } = await import('../js/runas.js');

const LIVROS = (process.env.LIVROS ?? '').split(',').filter(Boolean).map((p) => p.split(':'));
// os livros de cada herói, como o jogo salva: { classe: { livros: { id: degrau }, uso: [] } }
const magiasDoLivro = () => LIVROS.reduce((m, [id, degrau]) => {
  if (!Object.hasOwn(MAGIAS, id)) throw new Error(`LIVROS: magia desconhecida: ${id}`);
  ((m[MAGIAS[id].cls] ??= { livros: {}, uso: [] }).livros)[id] = Number(degrau) || 0;
  return m;
}, {});
// `roupas`: o que cada herói veste, as mãos incluídas; sem ele, só as armas iniciais (e a espada de aço, se `espada`).
const comum = (id) => ({ id, r: 'comum' });
const INICIAL = { warrior: { arma: comum('espada-gasta') }, mage: { arma: comum('cajado-galho') }, rogue: { arma: comum('arco-simples'), apoio: comum('adaga-gasta') }, dwarf: { arma: comum('martelo-pedra') }, priestess: { arma: comum('cetro-ferro') }, necromancer: { arma: comum('lanterna-mina') }, paladin: { arma: comum('espada-gasta') } };
// quem vai a campo: os quatro de hoje, ou GRUPO=warrior,rogue,dwarf,priestess
const EM_CAMPO = process.env.GRUPO?.split(',') ?? CLASSES.slice(0, 4);
const montar = (etapa, xp, espada, roupas) => {
  Object.assign(jogo, { liberados: [...CLASSES], grupo: [...EM_CAMPO], efeitos: {}, etapa, xp: Object.fromEntries(CLASSES.map((c) => [c, xp])), abates: {}, vida: {}, mp: {}, moedas: 100, infesta: INFESTA ? 'ligada' : '', ...(LIVROS.length && { magias: magiasDoLivro() }) }); // cada luta medida começa cheia, com o que roubar
  delete jogo.luta; // a anterior não passa o nível nem o grupo para esta
  for (const c of CLASSES) jogo.veste[c] = roupas?.[c] ?? { ...INICIAL[c] };
  if (espada && !roupas) jogo.veste.warrior.arma = comum('espada-aco');
  if (process.env.RUNAS) for (const c of CLASSES) jogo.veste[c] = { ...jogo.veste[c], arma: { ...jogo.veste[c].arma, runas: process.env.RUNAS.split(',') } };
  jogo.vela = !!process.env.VELA; // com a vela da Coveira acesa
  if (process.env.ARMAS) [['warrior', 'espada-ruinas'], ['mage', 'cajado-jade'], ['rogue', 'arco-negro'], ['dwarf', 'martelo-entalhado'], ['priestess', 'cetro-sol'], ['necromancer', 'lanterna-prata'], ['paladin', 'espada-ruinas']].forEach(([c, id]) => { jogo.veste[c] = { ...jogo.veste[c], arma: { ...comum(id), m: +process.env.ARMAS } }; }); // as da Ferreira, com tantas melhorias
};
// Para cada lugar do corpo, a peça de maior valor entre os conjuntos dados. Nas mãos, a arma nível 5 de sempre (e a adaga de aço do Ladino).
const MELHOR = { warrior: ['espada-aco'], mage: ['cajado-cristal'], rogue: ['arco-reforcado', 'adaga-aco'], dwarf: ['martelo-ferro'], priestess: ['cetro-bronze'], necromancer: ['lanterna-bronze'], paladin: ['espada-aco'] };
const nasMaos = (r, [arma, apoio]) => ({ arma: { id: arma, r }, ...(apoio && { apoio: { id: apoio, r } }) });
const traje = (r, conjuntos, maos = MELHOR) => Object.fromEntries(CLASSES.map((c) => [c, { ...Object.fromEntries(LUGARES_EM_USO.filter((l) => !['arma', 'apoio'].includes(l)).flatMap((l) => {
  const [id] = Object.keys(ITENS).filter((k) => ITENS[k].de === c && ITENS[k].lugar === l && conjuntos.includes(ITENS[k].n)).sort((a, b) => ITENS[b].v - ITENS[a].v);
  return id ? [[l, { id, r }]] : [];
})), ...nasMaos(r, maos[c]) }]));
// As três formas de ocupar as mãos (o Ladino é sempre arco e adaga; o Mago não leva duas armas, e sim varinha e orbe).
const MAOS = {
  escudo: { warrior: ['espada-aco', 'warrior-escudo-10'], mage: ['varinha-cristal', 'mage-escudo-10'], rogue: MELHOR.rogue, dwarf: ['martelo-ferro', 'dwarf-escudo-10'], priestess: MELHOR.priestess, necromancer: MELHOR.necromancer, paladin: ['espada-aco', 'warrior-escudo-10'] },
  'duas armas': { warrior: ['espada-aco', 'espada-aco'], mage: ['varinha-cristal', 'orbe'], rogue: MELHOR.rogue, dwarf: ['martelo-ferro', 'martelo-ferro'], priestess: MELHOR.priestess, necromancer: MELHOR.necromancer, paladin: ['espada-aco', 'espada-aco'] },
  'duas maos': { warrior: ['espadao'], mage: ['cajado-cristal'], rogue: MELHOR.rogue, dwarf: ['martelo-guerra'], priestess: MELHOR.priestess, necromancer: MELHOR.necromancer, paladin: ['espadao'] },
};

// atento, por turnos: interrompe martelo, fusão e engolido, defende-se do golpe pesado, confunde quem mira o mais fraco e foca um por vez.
// atento: usa habilidades e foca o mais fraco. distraído: só ataca, em alvo qualquer, e não sai do fogo.
// A Sacerdotisa, na ordem: levanta quem caiu, cura o mais ferido (todos, com a Bênção), e devolve MP a quem está sem. Devolve [magia, alvo].
function curar(s, u) {
  if (u.cls !== 'priestess') return null;
  const de = (id) => u.apoios.find((a) => a.id === id && u.mp >= a.custo && daTempo(u, a)), vivos = s.vivos(true).filter((h) => !h.preso);
  const caido = s.todos.find((h) => h.heroi && !h.vivo);
  if (de('levantar') && caido && !s.levantou) return [de('levantar'), caido];
  if (de('bencao') && vivos.filter((h) => h.vida < h.max * 0.6 && !h.efeitos.bencao).length > 2) return [de('bencao')];
  const ferido = vivos.filter((h) => h.vida < h.max * 0.65 && !h.efeitos.cura).sort((a, b) => a.vida / a.max - b.vida / b.max)[0];
  if (de('cura') && ferido) return [de('cura'), ferido];
  const seco = vivos.find((h) => h !== u && h.mp < h.mpMax * 0.3 && !h.efeitos.fonte);
  return de('fonte') && seco ? [de('fonte'), seco] : null;
}
// O Necromante chama o esqueleto quando há luta para ao menos dois golpes dele (os monstros aguentam uma rodada do grupo), e usa o Dreno também quando está machucado.
const favor = (s, u) => { if (s.vivos(false).reduce((t, e) => t + e.vida, 0) < 2 * s.vivos(true).reduce((t, h) => t + HEROIS[h.cls].atk, 0)) return null; const a = u.apoios.find((x) => x.id === 'favor'); return a && !u.favor && u.mp >= a.custo && daTempo(u, a) ? [a] : null; };
const drena = (u) => !!HEROIS[u.cls].hab?.dreno && u.vida < u.max * 0.75;
// Com LIVROS: o que a magia rende por ação, em ataques comuns, acertando `n`. Só vale a que passa de 1.
const porAcao = (u, m, n, mult = m.mult) => (mult * (m.golpes ?? 1) * (m.todos ? n : 1) + (m.respinga ?? 0) * (n - 1) + (m.veneno ? m.veneno.mult * m.veneno.vezes : 0))
  * (m.perto ? (u.atkPerto ?? u.atk) / u.atk : 1) / acoesDe(m);
const deDano = (u) => u.magias.filter((m) => !m.em && u.mp >= m.custo && daTempo(u, m));
// As de apoio dos livros, com um critério simples cada. Devolve [magia, alvo] ou null. `mirado`: há golpe vindo nele.
function doLivro(s, u, mirado) {
  if (!LIVROS.length) return null;
  const de = (id) => u.apoios.find((a) => a.id === id && u.mp >= a.custo && daTempo(u, a)), monstros = s.vivos(false);
  if (de('casca') && !u.efeitos.casca && u.vida < u.max * 0.7 && mirado) return [de('casca')];
  if (de('fumaca') && monstros.length > 1 && !monstros.some((e) => e.fumaca)) return [de('fumaca')];
  const forte = monstros.filter((e) => !e.estrutura).sort((a, b) => b.vida - a.vida)[0];
  if (de('marcar') && forte && !forte.sofre && forte.vida > u.atk * 6) return [de('marcar'), forte];
  const amigo = s.vivos(true).filter((h) => h !== u && !h.preso && !h.efeitos.reforjar && !h.efeitos.furia && h.cls !== 'priestess').sort((a, b) => b.atk - a.atk)[0];
  return de('reforjar') && monstros.length > 1 && amigo ? [de('reforjar'), amigo] : null;
}
// Se a habilidade rende mais que os ataques comuns que ela custa, acertando `n`: com duas ações, a de um alvo só perde para atacar duas vezes.
const vale = (hab, n, mult = hab.mult) => (hab.acoes ?? 1) === 1 || mult * (hab.golpes ?? 1) * (hab.todos || hab.tatico ? n : 1) + (hab.respinga ?? 0) * (n - 1) > hab.acoes || !!process.env.SEMPRE; // SEMPRE: o robô antigo, que usa a habilidade sempre que pode
// O Paladino guarda o amigo ferido (o que está na mira, na luta por turnos), se ele próprio aguenta. Devolve [magia, alvo].
function guardar(s, u) {
  const a = u.apoios.find((x) => x.id === 'guardar' && u.mp >= x.custo && daTempo(u, x));
  if (!a || u.vida < u.max * 0.5 || s.vivos(true).some((h) => h.guarda?.por === u)) return null;
  const mira = s.vivos(false).map((e) => e.golpe?.alvo).filter(Boolean);
  const [fraco] = s.alvosApoio(a).filter((h) => (mira.length ? mira.includes(h) && h.vida < h.max * 0.6 : h.vida < h.max * 0.5)).sort((x, y) => x.vida / x.max - y.vida / y.max);
  return fraco ? [a, fraco] : null;
}
async function turnos(atento, apoio, solta = null) {
  const s = new Turnos();
  let vezes = 0;
  s.menu = () => {
    const v = s.vivos(false).sort((a, b) => a.vida - b.vida), u = s.ativo;
    if (u.cargas === u.cargasMax) vezes += 1;
    const lista = ataquesDe(u.cls), hab = HEROIS[u.cls].hab, tem = !!hab && u.mp >= hab.custo && daTempo(u, hab);
    if (u.runico && runicoPronto(u.carga)) { s.mirarRunico(); s.aoEscolher?.(v[0]); return; }
    if (atento) {
      const aberta = (e, p) => !e.fechadas.has(p), nucleo = v.find((e) => aberta(e, 'nucleo') && ((ERGUEM.includes(e.golpe?.id) && e.golpe.erguido) || e.dentro || e.golpe?.id === 'fusao'));
      const armado = v.find((e) => aberta(e, 'base') && e.golpe?.id === 'salto' && e.golpe.erguido && !e.firme), urgente = nucleo ?? armado;
      const alvejado = v.filter((e) => e.golpe?.alvo === u && !e.tonto && !GOLPES_DO_JOGO[e.golpe.id].quebraDefesa && (![...ERGUEM, 'salto'].includes(e.golpe.id) || e.golpe.erguido));
      if (!urgente && u.cargas === 1 && alvejado.length && (alvejado.length > 1 || u.vida < u.max * 0.45)) { s.defender(); return; }
      const cura = apoio && !urgente && (favor(s, u) ?? curar(s, u) ?? guardar(s, u) ?? doLivro(s, u, alvejado.length));
      if (cura) { s.apoiar(...cura); return; }
      if (!urgente && apoio && u.cls === 'mage') { // Manto contra dois ou mais monstros, depois a Fúria
        const a = v.length > 1 && ['manto', 'furia'].map((id) => u.apoios.find((x) => x.id === id)).find((x) => x && u.mp >= x.custo && daTempo(u, x) && !u.efeitos[x.id]);
        if (a) { s.apoiar(a); return; }
      }
      if (!urgente && apoio && u.cls === 'warrior' && u.apoios.length) { // Muralha com três golpes à vista; Provocar quando um amigo fraco está na mira e o Guerreiro aguenta
        const muralha = u.apoios.find((x) => x.id === 'muralha'), provocar = u.apoios.find((x) => x.id === 'provocar'), mirados = v.filter((e) => e.golpe?.alvo && e.golpe.alvo !== u);
        const a = provocar && u.mp >= provocar.custo && daTempo(u, provocar) && u.vida > u.max * 0.6 && mirados.some((e) => e.golpe.alvo.vida < e.golpe.alvo.max * 0.4) ? provocar : muralha && u.mp >= muralha.custo && daTempo(u, muralha) && !u.armadura && v.length > 1 ? muralha : null;
        if (a) { s.apoiar(a); return; }
      }
      const melhor = LIVROS.length && deDano(u).sort((a, b) => porAcao(u, b, v.length) - porAcao(u, a, v.length))[0];
      const usa = melhor && (porAcao(u, melhor, v.length) > 1 || (melhor.dreno && u.vida < u.max * 0.75));
      if (LIVROS.length) {
        if (usa && !urgente && melhor.todos) { s.mirar(melhor); return; }
      } else if (!urgente && u.cls === 'mage' && tem && v.length > 1) { s.mirar(HEROIS.mage.hab); return; }
      const alvo = urgente ?? v[0], ordem = urgente ? [nucleo ? 'nucleo' : 'base'] : alvo.sombra ? ['cabeca', 'base', 'nucleo'] : alvo.escudo ? ['base', 'nucleo', 'cabeca'] : alvo.tonto ? ['nucleo', 'base', 'cabeca'] : ['cabeca', 'nucleo', 'base'];
      if (LIVROS.length) s.mirar(usa && !melhor.todos ? melhor : lista.at(-1));
      else s.mirar(tem && u.cls !== 'mage' && (vale(hab, v.length) || drena(u)) ? hab : lista.at(-1));
      s.aoEscolher(alvo);
      s.escolherParte(ordem.find((p) => aberta(alvo, p)) ?? 'nucleo');
      return;
    }
    s.mirar(lista[Math.floor(Math.random() * lista.length)]);
    s.aoEscolher?.(Phaser.Utils.Array.GetRandom(v));
    s.escolherParte?.(Phaser.Utils.Array.GetRandom(Object.keys(PARTES).filter((p) => !s.alvo.fechadas.has(p) || s.alvo.fechadas.size === 3)));
  };
  // com elite, a luta da história é trocada só enquanto a cena é montada
  const etapa = ETAPAS[jogo.etapa], luta = etapa?.luta; // depois da história não há etapa
  if (elites) { if (solta) solta = elites.lutaComElite(solta); else etapa.luta = elites.lutaComElite(luta); }
  if (solta && process.env.CAPITAO) solta = lutaSolta(solta.inimigos, solta.regiao, { ...solta, capitao: { v: +process.env.CAPITAO, id: 1 } });
  if (solta && process.env.FERIDOS) solta = lutaSolta(solta.inimigos, solta.regiao, { ...solta, feridos: true });
  s.init({ solta }); // a luta se decide antes de a cena abrir
  s.create({ solta });
  while (!s.fim) await respiro();
  return [s, vezes / s.herois.length];
}
// As poções na luta contra chefe, na ordem: ergue quem caiu, cura o grupo, cura o ferido ao alcance e repõe o MP. Devolve [poção, quem recebe].
const BOLSA = Object.fromEntries((process.env.POCOES ?? '').split(',').filter(Boolean).map((p) => p.split(':')).map(([id, n]) => [id, +n]));
function frasco(s, h) {
  const tem = (id) => jogo.pocoes[id] > 0 && s.amigosPara(id), menor = (l, f) => [...l].sort((a, b) => f(a) - f(b))[0];
  const parte = (o) => o.vida / o.max, mp = (o) => o.mp / o.mpMax;
  if (tem('brasa-vida')?.length) return ['brasa-vida', s.amigosPara('brasa-vida')[0]];
  if (tem('elixir-grupo')?.length && s.vivos(true).filter((o) => parte(o) < 0.6).length > 2) return ['elixir-grupo', h];
  const ferido = menor((tem('pocao-vida') || []).filter((o) => parte(o) < 0.5), parte);
  if (ferido) return ['pocao-vida', ferido];
  const seco = menor((tem('pocao-mana') || []).filter((o) => mp(o) < 0.25), mp);
  return seco ? ['pocao-mana', seco] : null;
}
// `apoio`: o Guerreiro protege quando não tem em quem bater, e provoca quando um amigo está fraco e ele aguenta.
async function tatico(atento, apoio = atento, chefe, dados = { chefe }) {
  const s = new Tatico();
  Object.assign(jogo.pocoes, Object.fromEntries(Object.keys(jogo.pocoes).map((k) => [k, BOLSA[k] ?? 0])));
  s.create(dados);
  const d = (n, e) => { let m = 99; for (let i = 0; i < e.tam; i++) for (let j = 0; j < e.tam; j++) m = Math.min(m, Math.abs(n.c - e.c - i) + Math.abs(n.r - e.r - j)); return m; };
  while (!s.fim) {
    await respiro();
    if (s.rodada > 80) throw new Error(`luta sem fim: ${JSON.stringify(dados)}`);
    if (s.ocupado || s.fim) continue;
    const h = s.sel;
    if (h?.runico && runicoPronto(h.carga) && !s.mira) { s.mirarRunico(); if (s.mira?.runico) s.runico(h, s.alvos[0]); continue; }
    const bebe = h && atento && !s.mira && !(s.naMarca(h.c, h.r) && !s.moveu) && frasco(s, h); // antes, sai da marca
    if (bebe) { await s.beberPocao(...bebe); continue; }
    const cura = h && apoio && (favor(s, h) ?? curar(s, h) ?? guardar(s, h) ?? (s.naMarca(h.c, h.r) && !s.moveu ? null : doLivro(s, h, s.moveu && !s.alvos.length)));
    if (cura) { s.mirarApoio(cura[0]); if (s.mira?.um) s.tocarMira(cura[1].c, cura[1].r); else if (s.mira) s.confirmar(); continue; } // a Bênção pede a confirmação
    if (h && apoio && h.cls === 'mage' && !s.naMarca(h.c, h.r)) {
      const a = ['manto', 'furia'].map((id) => h.apoios.find((x) => x.id === id)).find((x) => x && s.podeApoio(h, x) && !h.efeitos[x.id]);
      if (a) { s.mirarApoio(a); s.confirmar(); continue; }
    }
    if (h && apoio && h.cls === 'warrior' && h.apoios.length) {
      const muralha = h.apoios.find((x) => x.id === 'muralha'), provocar = h.apoios.find((x) => x.id === 'provocar'), fraco = s.vivos(true).some((x) => x !== h && x.vida < x.max * 0.45);
      const livre = s.moveu && !s.alvos.length;
      const a = provocar && s.podeApoio(h, provocar) && h.vida > h.max * 0.5 && (fraco || (livre && h.armadura)) ? provocar : muralha && s.podeApoio(h, muralha) && livre ? muralha : null;
      if (a) { s.mirarApoio(a); s.confirmar(); continue; }
    }
    if (LIVROS.length && h && atento && !(s.naMarca(h.c, h.r) && !s.moveu)) {
      // a que mais rende por ação, contando os da área; a área só sai sem amigo dentro
      let melhor = null;
      for (const m of deDano(h).filter((x) => s.podeHab(h, x))) {
        if (!m.tatico) { const v = porAcao(h, m, 1); if (v > (melhor?.v ?? 1) || (!melhor && m.dreno && drena(h))) melhor = { m, v }; continue; }
        for (const p of m.tatico.area === 'si' ? [[h.c, h.r]] : s.centros(h)) {
          const a = s.naArea(h, p, m), v = porAcao(h, m, a.length, m.tatico.mult);
          if (a.length && a.every((o) => !o.heroi) && v > (melhor?.v ?? 1)) melhor = { m, v, p };
        }
      }
      if (melhor) {
        s.mirarHab(melhor.m);
        if (!melhor.p) s.usarHab([s.alvos.sort((x, y) => x.vida - y.vida)[0]]); else { s.mira.centro = melhor.p; s.confirmar(); }
        continue;
      }
    }
    if (!LIVROS.length && h && atento && s.podeHab(h) && !(s.naMarca(h.c, h.r) && !s.moveu)) { // usa a habilidade se não pegar nenhum amigo
      const hab = HEROIS[h.cls].hab;
      if (!hab.tatico && (vale(hab, 1) || drena(h))) { s.mirarHab(); s.usarHab([s.alvos[0]]); continue; }
      const bom = hab.tatico && s.centros(h).find((p) => { const a = s.naArea(h, p); return a.some((o) => !o.heroi) && a.every((o) => !o.heroi) && vale(hab, a.length, hab.tatico.mult); });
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

// Quem bateu na defesa: monstro que aparece e termina a medição inteira sem nunca ferir ninguém é dublê errado, e a medição não vale.
const bateu = new Set(), presentes = new Set(), bater = Tatico.prototype.bater;
Tatico.prototype.bater = async function (e, alvo) {
  const antes = alvo.vida;
  await bater.call(this, e, alvo);
  if (alvo.vida < antes) bateu.add(e.tex);
};
// A defesa do posto (casos "Posto"): a serraria atacada, com as torres e os soldados de pé do caso e um dos dois elites ao acaso.
const { DEFESA, POSTOS } = await import('../js/postos.js');
const TIME = ['guerreiro', 'arqueiro', 'anao', 'mago'];
const defender = (torres, soldados) => (atento, apoio) => {
  jogo.postos = { floresta: { madeira: 0, torres, obras: { 4: { tipo: 'serraria', nivel: 1, desde: 0, junto: 0 }, ...(soldados && { 5: { tipo: 'quartel', nivel: 2 } }) }, time: TIME.slice(0, soldados).map((tipo) => ({ tipo, dePe: true })), lutas: 0, ataque: { lugar: 4, elite: DEFESA.elites[Math.floor(Math.random() * DEFESA.elites.length)] } } };
  return tatico(atento, apoio, undefined, { defesa: 'floresta' });
};

// Nos Campos (casos "Campos"), a Fazenda atacada; havendo soldados, também o Quartel, que é o que os põe na defesa. CAMPOS=forca,obra,torre experimenta números.
const defenderNosCampos = (torres, soldados, grande = false) => (atento, apoio) => {
  const obras = { 1: { tipo: 'fazenda', nivel: 1, desde: 0, junto: 0 }, ...(soldados && { 2: { tipo: 'quartel', nivel: 2 } }) };
  jogo.postos = { vila: { comida: 0, torres, obras, time: TIME.slice(0, soldados).map((tipo) => ({ tipo, dePe: true })), lutas: 0, ataque: { lugar: 1, elite: POSTOS.vila.defesa.elites[Math.floor(Math.random() * 2)], ...(grande && { grande }) } } };
  return tatico(atento, apoio, undefined, { defesa: 'vila' });
};
if (process.env.CAMPOS) { const [forca, obra, torre] = process.env.CAMPOS.split(',').map(Number); Object.assign(POSTOS.vila.defesa, { forca: { padrao: forca }, obra, torre }); }

// Nas Ruínas (casos "Ruinas t"), a Pedreira atacada, do mesmo jeito. RUINAS=forca,obra,torre experimenta números, na dificuldade do caso.
const defenderNasRuinas = (torres, soldados) => (atento, apoio) => {
  const obras = { 8: { tipo: 'pedreira', nivel: 1, desde: 0, junto: 0 }, ...(soldados && { 9: { tipo: 'quartel', nivel: 2 } }) };
  jogo.postos = { ruinas: { pedra: 0, torres, obras, time: TIME.slice(0, soldados).map((tipo) => ({ tipo, dePe: true })), lutas: 0, ataque: { lugar: 8, elite: POSTOS.ruinas.defesa.elites[Math.floor(Math.random() * 2)] } } };
  return tatico(atento, apoio, undefined, { defesa: 'ruinas' });
};

jogo.dificuldade = process.argv[4] ?? 'facil'; // facil, padrao ou dificil
if (process.env.RUINAS) { const [forca, obra, torre] = process.env.RUINAS.split(',').map(Number); Object.assign(POSTOS.ruinas.defesa, { forca: { ...POSTOS.ruinas.defesa.forca, [jogo.dificuldade]: forca }, obra, torre }); }
if (process.env.FORCA) [DIFICULDADES[jogo.dificuldade].vida, DIFICULDADES[jogo.dificuldade].atk] = process.env.FORCA.split(',').map(Number); // para experimentar números
if (process.env.LUTA) { const [i, vida, atk] = process.env.LUTA.split(',').map(Number); Object.assign(LUTAS[i], { vida, atk }); } // idem, numa luta só: índice em LUTAS, vida, atk
if (process.env.HIST) { const [de, vida, atk] = process.env.HIST.split(',').map(Number); for (const l of LUTAS.slice(de)) Object.assign(l, { vida: l.vida * vida, atk: l.atk * atk }); } // idem, em todas as da história a partir de uma: índice, e os dois fatores
if (process.env.CHEFE) for (const c of process.env.CHEFE.split(';')) { const [tex, vida, atk] = c.split(','); Object.assign(INIMIGOS[tex], { vida: +vida, atk: +atk }); } // idem, num chefe ou em vários monstros (separados por ;)
// para comparar o custo em ações: ACOES=1 é como era (tudo 1); ACOES=ataque deixa só as habilidades de ataque em 2
if (process.env.ACOES) for (const h of Object.values(HEROIS)) {
  if (process.env.ACOES === '1' && h.hab) delete h.hab.acoes;
  for (const a of h.apoio ?? []) delete a.acoes;
}
// para experimentar a força das habilidades: HAB=warrior,dwarf,rogue,mage,mageNoChefe (multiplicadores)
if (process.env.HAB) {
  const [g, a, l, m, c] = process.env.HAB.split(',').map(Number);
  Object.assign(HEROIS.warrior.hab, { mult: g }); Object.assign(HEROIS.dwarf.hab, { mult: a }); Object.assign(HEROIS.rogue.hab, { mult: l });
  Object.assign(HEROIS.mage.hab, { mult: m, tatico: { ...HEROIS.mage.hab.tatico, mult: c } });
}
const SO = process.argv[3]; // opcional: só os casos cujo nome começa assim
// floresta: conjunto 5 comum (e a arma nível 5), o que dá para ter depois do Slime Vermelho
const C5 = traje('comum', [5]), RARO = traje('raro', [5, 10]); // RARO: o que se junta farmando
const floresta = [4, 5, 6].flatMap((etapa, i) => [4, 5].map((nv) => [`Floresta ${i + 1} no nível ${nv}`, turnos, etapa, XP_NIVEL[nv - 1], false, C5]));
// Ruínas (fase 3) no nível 6 e 7 com o conjunto 5 raro; templo (fase 4) no 8 e 9 com o 5 e o 10 raros
const NV = (nv) => XP_NIVEL[nv - 1], C5R = traje('raro', [5]);
const ruinas = [['Ruinas', [8, 9, 10], [6, 7], C5R], ['Templo', [12, 13, 14], [8, 9], RARO]].flatMap(([onde, etapas, niveis, roupa]) => etapas.flatMap((etapa, i) => niveis.map((nv) => [`${onde} ${i + 1} no nível ${nv}`, turnos, etapa, NV(nv), false, roupa])));
const guardioes = [[6, 11, C5R, 'Duas Maos'], [7, 11, C5R, 'Duas Maos'], [8, 15, RARO, 'Esq Mago'], [9, 15, RARO, 'Esq Mago']].map(([nv, etapa, roupa, quem]) => [`${quem} no nível ${nv}`, tatico, etapa, NV(nv), false, roupa]);
// os chefes da Mina, abertos pelo nome (como a torre)
const chefesMina = [[13, 'iron-golem', 'Golem de Ferro'], [14, 'iron-golem', 'Golem de Ferro'], [14, 'orc-shaman', 'Orc Xama'], [15, 'orc-shaman', 'Orc Xama']]
  .map(([nv, chefe, quem]) => [`${quem} no nível ${nv}`, (a, b) => tatico(a, b, chefe), 15, NV(nv), false, RARO]);
// lutas soltas das regiões depois da vila (os grupos de mapa.json), no nível e com a roupa das da história
const soltas = process.env.ELITE === undefined ? [] : [['floresta', 4, 4, C5, [['goblin-scout', 'hopper-goblin'], ['goblin-scout', 'hopper-goblin', 'goblin-scout'], ['hopper-goblin', 'goblin-scout', 'hopper-goblin']]],
  ['ruinas', 8, 6, C5R, [['skeleton-warrior', 'skeleton-warrior'], ['skeleton-warrior', 'temple-guard']]], ['templo', 12, 8, RARO, [['temple-guard', 'temple-guard'], ['skeleton-warrior', 'temple-guard', 'skeleton-warrior']]]]
  .flatMap(([onde, etapa, nv, roupa, grupos]) => grupos.map((g, i) => [`Solta ${onde} ${i + 1} nv${nv}`, (a, b) => turnos(a, b, lutaSolta(g)), etapa, NV(nv), false, roupa]));
// Emboscada: de 2 a 4 monstros sorteados entre os da região, e na primeira rodada eles agem antes. `pior`: quatro do mais forte.
const sortear = (lista, n) => Array.from({ length: n }, () => lista[Math.floor(Math.random() * lista.length)]);
const emboscadas = [['vila', 2, 3, undefined, ['green-slime', 'blue-slime']], ['floresta', 4, 4, C5, ['goblin-scout', 'hopper-goblin']], ['floresta', 6, 5, C5, ['goblin-scout', 'hopper-goblin']],
  ['ruinas', 8, 6, C5R, ['skeleton-warrior', 'temple-guard']], ['ruinas', 10, 7, C5R, ['skeleton-warrior', 'temple-guard']], ['templo', 12, 8, RARO, ['skeleton-warrior', 'temple-guard']], ['templo', 14, 10, RARO, ['skeleton-warrior', 'temple-guard']]]
  .flatMap(([onde, etapa, nv, roupa, quem]) => [2, 3, 4, 'pior'].map((n) => [`Emb ${onde} x${n} nv${nv}`, (a, b) => turnos(a, b, { ...lutaSolta(n === 'pior' ? Array(4).fill(quem[1]) : sortear(quem, n)), emboscada: true }), etapa, NV(nv), false, roupa]));
// Mina: os cinco grupos de mapa.json e emboscadas de 2, 3 e 4, no nível 10 e 12, com o que se junta farmando
const MINA = ['orc-warrior', 'orc-berserker', 'stone-golem', 'moss-golem'];
const { slimes } = JSON.parse(readFileSync(new URL('../dados/mapa.json', import.meta.url)));
const mina = [10, 12].flatMap((nv) => [
  ...slimes.filter((s) => s.grupo.every((t) => MINA.includes(t))).map((s, i) => [`Mina ${i + 1} nv${nv}`, (a, b) => turnos(a, b, lutaSolta(s.grupo)), 16, NV(nv), false, RARO]),
  ...[2, 3, 4].map((n) => [`Mina emb x${n} nv${nv}`, (a, b) => turnos(a, b, { ...lutaSolta(sortear(MINA, n)), emboscada: true }), 16, NV(nv), false, RARO])]);
// lutas soltas da Mina com o elite (ELITE=1) ou sem (ELITE=0), no nível das fases 5 e 6
const soltasMina = process.env.ELITE === undefined ? [] : [12, 14].flatMap((nv) => slimes.filter((s) => s.grupo.every((t) => MINA.includes(t)))
  .map((s, i) => [`Solta Mina ${i + 1} nv${nv}`, (a, b) => turnos(a, b, lutaSolta(s.grupo)), 16, NV(nv), false, RARO]));
// Regiões com nível do lugar: três monstros das Ruínas, com o que se junta farmando. Ficam no fim, para não mudar o acaso dos outros casos.
const niveis = [['Montanha', 'montanha', [16, 18]], ['Arcana', 'arcana', [21, 23]], ['Vulcao', 'vulcao', [26, 28]]].flatMap(([onde, id, herois]) => herois.map((nv) =>
  [`Regiao ${onde} nv${nv}`, (a, b) => turnos(a, b, lutaSolta(['skeleton-warrior', 'temple-guard', 'skeleton-warrior'], id)), 16, NV(nv), false, RARO]));
// A Mina na história: fase 5 (golens) do nível 11 ao 13 e fase 6 (orcs) do 13 ao 15, com o que se junta farmando
const fases = [['Fase5', 16, [11, 12, 13]], ['Fase6', 20, [13, 14, 15]]].flatMap(([onde, de, herois]) => [0, 1, 2].flatMap((i) => herois.map((nv) => [`${onde} ${i + 1} no nível ${nv}`, turnos, de + i, NV(nv), false, RARO])));
// Infestação: os dois chefes da Mina, três grupos soltos dela e uma luta típica de cada outra região, com heróis 14 e 16.
const TIPICAS = [['vila', ['green-slime', 'blue-slime', 'green-slime']], ['floresta', ['goblin-scout', 'hopper-goblin', 'goblin-scout']],
  ...['ruinas', 'montanha', 'arcana', 'vulcao'].map((r) => [r, ['skeleton-warrior', 'temple-guard', 'skeleton-warrior']]),
  ['mina golens', ['stone-golem', 'moss-golem', 'stone-golem']], ['mina orcs 2', ['orc-warrior', 'orc-berserker']], ['mina orcs 3', ['orc-warrior', 'orc-berserker', 'orc-warrior']]];
const roupaInf = { inicial: undefined, c5: C5, c5r: C5R, raro: RARO }, ROUPA = process.env.ROUPA || 'raro';
if (!Object.hasOwn(roupaInf, ROUPA)) throw new Error(`ROUPA desconhecida: ${ROUPA}`); // um nome errado media o time sem roupa nenhuma
const vestir = roupaInf[ROUPA];
const infesta = INFESTA === null ? [] : (process.env.NIVEIS?.split(',').map(Number) ?? [14, 16]).flatMap((nv) => [['Golem', 19], ['Xama', 23]].map(([quem, etapa]) => [`Inf ${quem} nv${nv}`, tatico, etapa, NV(nv), false, RARO])
  .concat(TIPICAS.map(([onde, g]) => [`Inf ${onde} nv${nv}`, (a, b) => turnos(a, b, lutaDaqui(g, onde.split(' ')[0])), 16, NV(nv), false, vestir])));
// A defesa no nível do lugar (6, o piso), com o conjunto 5 comum da Floresta; POSTO=9 mede outro nível.
const nvPosto = +process.env.POSTO || 6;
const postos = [0, 1, 2].flatMap((t) => [0, 2, 4].map((sold) => [`Posto t${t} s${sold} nv${nvPosto}`, defender(t, sold), 8, NV(nvPosto), false, C5]));
// Os Campos: nível 3 (o piso), com o que a história dá até o Slime Vermelho (a espada de aço e a roupa inicial).
const campos = [0, 1, 2].flatMap((t) => [0, 2, 4].map((sold) => [`Campos t${t} s${sold} nv3`, defenderNosCampos(t, sold), 4, NV(3), true]));
const grandes = [0, 1, 2].flatMap((t) => [1, 2, 4].map((sold) => [`Grande t${t} s${sold} nv3`, defenderNosCampos(t, sold, true), 4, NV(3), true])); // o ataque grande
// As Ruínas: nível 8 (o piso), com o que a história dá até o templo (o conjunto 5 raro e a arma nível 5).
const defesaRuinas = [0, 1, 2].flatMap((t) => [0, 2, 4].map((sold) => [`Ruinas t${t} s${sold} nv8`, defenderNasRuinas(t, sold), 12, NV(8), false, C5R]));
// Montanha, Cidade Arcana e Vulcão (casos "Novo"): os grupos de mapa.json e emboscadas de 2, 3 e 4, com roupa e arma raras do degrau 15, 20 e 25
// (não há roupa 20: vale a 15), no nível do lugar e no seguinte. Ficam no fim, para não mudar o acaso dos outros casos.
const degrau = (conjuntos, [g, m, l, a, s, n]) => // o Paladino leva a espada do Guerreiro
  traje('raro', conjuntos, { warrior: [g], mage: [m], rogue: [l, 'adaga-aco'], dwarf: [a], priestess: [s], necromancer: [n], paladin: [g] });
const novos = [
  ['Montanha', 'montanha', [17, 18], degrau([5, 10, 15], ['espada-geada', 'cajado-runico', 'arco-vento', 'martelo-trovao', 'cetro-prata', 'lanterna-cristal'])],
  ['Arcana', 'arcana', [22, 23], degrau([5, 10, 15], ['espada-sol', 'cajado-fogo-vivo', 'arco-noite', 'martelo-magma', 'cetro-lua', 'lanterna-ouro'])],
  ['Vulcao', 'vulcao', [27, 28], degrau([5, 10, 15, 25], ['lamina-osso', 'cajado-estrelas', 'arco-penas', 'martelo-colosso', 'cetro-marfim', 'lanterna-osso'])],
].flatMap(([onde, id, herois, roupa]) => {
  const monstros = REGIOES[EMBOSCADA.regiao[id]].monstros;
  return herois.flatMap((nv) => [
    ...slimes.filter((s) => s.grupo.every((t) => monstros.includes(t))).map((s, i) => [`Novo ${onde} ${i + 1} nv${nv}`, (a, b) => turnos(a, b, lutaDaqui(s.grupo, id)), 16, NV(nv), false, roupa]),
    ...[2, 3, 4].map((n) => [`Novo ${onde} emb x${n} nv${nv}`, (a, b) => turnos(a, b, { ...lutaDaqui(sortear(monstros, n), id), emboscada: true }), 16, NV(nv), false, roupa])]);
});
// A Montanha na história (casos "Fase7" e "Golem Glacial"): o grupo como chega, e um nível abaixo e acima, com roupa e arma raras do degrau 15.
const NEVE = degrau([5, 10, 15], ['espada-geada', 'cajado-runico', 'arco-vento', 'martelo-trovao', 'cetro-prata', 'lanterna-cristal']);
const fase7 = [0, 1, 2].flatMap((i) => [16, 17, 18].map((nv) => [`Fase7 ${i + 1} no nível ${nv}`, turnos, 24 + i, NV(nv), false, NEVE]));
const golemGlacial = [17, 18, 19].map((nv) => [`Golem Glacial no nível ${nv}`, (a, b) => tatico(a, b, 'glacial-golem'), 27, NV(nv), false, NEVE]);
// GOLPES_CHEFE=1: no fim, quantas vezes cada golpe marcado saiu e quantas o reforço entrou, para nenhum ficar sem ser medido
const golpesDoChefe = {};
if (process.env.GOLPES_CHEFE) for (const [metodo, qual] of [['cuspir', (s) => s.marca?.tipo], ['reforcar', () => 'reforço'], ['arder', () => 'queimou no chão']]) {
  const antes = Tatico.prototype[metodo];
  Tatico.prototype[metodo] = function (...args) { const k = qual(this); if (k) golpesDoChefe[k] = (golpesDoChefe[k] ?? 0) + 1; return antes.apply(this, args); };
}
for (const [nome, f, ...estado] of [...infesta, ...mina, ...emboscadas, ...soltas, ...soltasMina, ...ruinas, ...guardioes, ...chefesMina, ['Luta 1', turnos, 0, 0], ['Luta 2', turnos, 1, 30], ['Luta 3', turnos, 2, 70], ...[[0, ['green-slime', 'green-slime']], [30, ['blue-slime', 'green-slime', 'blue-slime']], [330, ['blue-slime', 'green-slime', 'blue-slime']]].map(([xp, g]) => [`Mapa xp ${xp}: ${g.length}`, (a, b) => turnos(a, b, lutaSolta(g)), 1, xp]),
  ...[5, 6, 8].flatMap((nv) => CIDADES.ruinas.bandos.map((b, i) => [`Bando ${i + 1} nv${nv}`, (a, c) => turnos(a, c, lutaSolta(b.grupo)), 8, XP_NIVEL[nv - 1], false, C5])),
  ['Chefe', tatico, 3, 130, true], ['Chefe sem a espada', tatico, 3, 130], ['Chefe no nível 4', tatico, 3, 330, true], ['Chefe no nível 5', tatico, 3, 600, true],
  ['Chefe nv3 conj5 raro', tatico, 3, 130, true, traje('raro', [5])], ['Chefe nv5 lendário', tatico, 3, 600, true, traje('lendario', [5, 10])],
  ['Slime nv5 conj5 comum', tatico, 3, 600, false, C5], ['Slime nv6 conj5 comum', tatico, 3, 950, false, C5],
  ...floresta, ['Mago no nível 5', tatico, 7, 600, false, C5], ['Mago no nível 6', tatico, 7, 950, false, C5], ['Nível 10 Mago raro', tatico, 7, 3400, false, RARO], ['Nível 10 Slime raro', tatico, 3, 3400, false, RARO],
  ['torre', tatico, 8, XP_NIVEL[5], false, C5, 'torre-arco'], ['Vila inicial', tatico, 3, 130], ['Mago inicial', tatico, 7, 600], ...Object.entries(MAOS).flatMap(([nome, m]) => [['vila', 3], ['Mago', 7]].map(([onde, e]) => [`N6 ${nome} ${onde}`, tatico, e, 950, false, traje('raro', [5, 10], m)])), ...[4, 5, 6].map((e, i) => [`Farm ${i + 1} nv6 raro`, turnos, e, 950, false, RARO]), ['Farm chefe nv5 raro', tatico, 3, 600, false, traje('raro', [5])], ['Farm Mago nv6 raro', tatico, 7, 950, false, RARO], ...niveis, ...fases, ...postos, ...campos, ...grandes, ...novos, ...defesaRuinas, ...fase7, ...golemGlacial].filter(([n]) => !SO || n.startsWith(SO))) {
  for (const [modo, atento, apoio] of [['atento', true, true], ['sem apoio', true, false], ['distraído', false, false]].filter(([m]) => !process.env.MODOS || process.env.MODOS.split(',').includes(m))) {
    let v = 0, vida = 0, pe = 0, rod = 0, obra = 0, perdeuObra = 0;
    for (let i = 0; i < N; i++) {
      montar(...estado);
      const [s, r] = await f(atento, apoio, estado[4]), h = s.todos.filter((u) => u.heroi), vivos = h.filter((u) => u.vivo);
      if (s.obra) for (const u of s.todos) if (!u.heroi && !u.estrutura) presentes.add(u.tex);
      rod += r;
      if (s.obra) { obra += s.obra.vida / s.obra.max; if (!s.obra.vivo) perdeuObra++; }
      if (vivos.length && s.obra?.vivo !== false) { v++; pe += vivos.length; vida += vivos.reduce((a, u) => a + u.vida, 0) / h.reduce((a, u) => a + u.max, 0); }
    }
    const pct = (x) => `${Math.round(x * 100)}%`;
    console.log(`${nome.padEnd(21)} ${modo.padEnd(10)} vitórias ${pct(v / N)}, vida restante ${pct(vida / v || 0)}, de pé ${(pe / v || 0).toFixed(1)}, rodadas ${(rod / N).toFixed(1)}${obra || perdeuObra ? `, obra ${pct(obra / N)}, obra no chão ${pct(perdeuObra / N)}` : ''}`);
  }
}
if (process.env.GOLPES_CHEFE) console.log('golpes do chefe:', JSON.stringify(golpesDoChefe));
const mudos = [...presentes].filter((t) => !bateu.has(t));
if (mudos.length) { console.error(`SEM DANO na medição inteira: ${mudos.join(', ')}`); process.exitCode = 1; }
