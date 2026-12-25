// Progresso salvo no próprio navegador (localStorage). O que for lido é conferido campo a campo:
// um registro estragado vira jogo novo em vez de quebrar a tela.
import { CLASSES, INIMIGOS, DIFICULDADES, ETAPAS, ETAPA_FLORESTA, ETAPA_RUINAS, ETAPA_TEMPLO, ETAPA_FIM, VIDA_CAIDO, VIDA_DERROTA, atributos, reveladas, mestres, rendimento, nivelDe } from './dados.js';
import { ITENS, ARMA_INICIAL, LUGARES_EM_USO, POCAO, BAU, DROP, PRECO, MAX_MELHORIA, BANCA, itemValido, cabeEm, aoVestir, fixo, sortearItem, sortearPocao, sortearBau,
  sortearBanca } from './itens.js';
import { REVELAM } from './falas.js';
import { MISSOES, LISTA, NO_QUADRO, cumprida, somar, progressoValido, feitoDe, totalDe } from './missoes.js';

// As antigas (até a 0.5.0) só são lidas: uma versão velha aberta sem internet não grava por cima do progresso novo.
const CHAVE = 'a-ultima-forja-4', ANTIGAS = ['a-ultima-forja-3', 'a-ultima-forja'];
const ALARGOU = 1.45; // quanto o mapa cresceu na largura depois da 0.7.0
const MAX_BOLSA = 300;
const FOLGA = 8; // na leitura, o que a conversão ou o conserto manda para a bolsa cheia não se perde
const BANCAS = { vila: 'banca', ruinas: 'bancaRuinas' }; // onde fica salva a banca de cada cidade
const comum = (id) => ({ id, r: 'comum' });
// O fim de cada fase: a etapa em que se chega, a conversa (falas.js), a marca salva de que já foi contada e o lugar onde se conta.
export const FINS = [
  { etapa: ETAPA_FLORESTA, chave: 'fim', marca: 'fimContado', lugar: 'fim' },
  { etapa: ETAPA_RUINAS, chave: 'f2-fim', marca: 'fim2Contado', lugar: ETAPA_RUINAS - 1 },
  { etapa: ETAPA_TEMPLO, chave: 'f3-fim', marca: 'fim3Contado', lugar: ETAPA_TEMPLO - 1 },
  { etapa: ETAPA_FIM, chave: 'f4-fim', marca: 'fim4Contado', lugar: ETAPA_FIM - 1 },
];
const novo = () => ({
  versao: 4, dificuldade: 'padrao', intro: false, grupo: ['warrior'], xp: 0,
  vida: {}, mp: {}, // como cada herói saiu da última luta, { classe: número }; sem registro = cheio
  moedas: 0,
  brasas: 0, // brasas já recuperadas: com uma, a forja da vila acende
  ouvidas: [], // conversas que revelam a história já ouvidas: nomes em REVELAM (falas.js)
  banca: { itens: [], resta: 0 }, // peças à venda no mercado e quantas vitórias faltam para renovar (0 = renova ao abrir)
  bancaRuinas: { itens: [], resta: 0 }, // a do Pedreiro
  vela: false, // a vela da Coveira está acesa: vale na próxima luta contra esqueletos
  // `quadro`: as da taverna que estão à mostra; `ativa`: a aceita, { id, p }; `pessoas`: as dos moradores, { id: { p, feita } }. `p`: o progresso (missoes.js)
  missoes: { quadro: [], ativa: null, pessoas: {} },
  etapa: 0, // a próxima luta, em ETAPAS (dados.js); ETAPA_FIM = a história contada até aqui acabou
  veste: Object.fromEntries(CLASSES.map((c) => [c, { arma: comum(ARMA_INICIAL[c]), ...(c === 'rogue' && { apoio: comum('adaga-gasta') }) }])), // o que cada herói usa: { lugar: item }
  bolsa: [comum('varinha-galho')], // itens guardados, do mais novo para o mais antigo; o que está vestido não fica aqui
  pocoes: Object.fromEntries(Object.keys(POCAO).map((k) => [k, 0])),
  abates: {}, // quantos de cada monstro já foram derrotados, { tipo: n }
  baus: [], // baús do mapa já abertos (posição na lista de mapa.json)
  itemContado: false, fimContado: false, fim2Contado: false, fim3Contado: false, fim4Contado: false,
  mapa: null, // onde o grupo parou no mapa-múndi, [x, y]
  mapaLargo: true, // a posição já é a do mapa de 3712 px; até a 0.7.0 ele tinha 2560 (ALARGOU)
});

// Até a 0.2.0 o registro era uma lista de armas e a escolhida de cada herói: viram itens comuns.
function daVersao1(d) {
  const tem = Object.values(ARMA_INICIAL).concat(Array.isArray(d.itens) ? d.itens : []);
  const armas = Object.keys(ITENS).filter((i) => ITENS[i].lugar === 'arma' && tem.includes(i));
  const veste = {}, usadas = [];
  for (const c of CLASSES) {
    const a = d.armas?.[c], id = armas.includes(a) && ITENS[a].de === c ? a : ARMA_INICIAL[c];
    veste[c] = { arma: comum(id) }; usadas.push(id);
  }
  return { ...d, versao: 2, veste, bolsa: armas.filter((a) => !usadas.includes(a)).map(comum) };
}

// Até a 0.4.2 cada luta começava do zero e não havia moedas.
const daVersao2 = (d) => ({ ...d, versao: 3, vida: {}, mp: {}, moedas: 0 });

// Até a 0.5.0 não havia segunda mão: o Ladino ganha a adaga gasta vestida, e o Mago a varinha de galho na bolsa.
const daVersao3 = (d) => ({
  ...d, versao: 4, veste: { ...d.veste, rogue: { ...d.veste?.rogue, apoio: comum('adaga-gasta') } },
  bolsa: [...(Array.isArray(d.bolsa) ? d.bolsa.slice(0, MAX_BOLSA) : []), comum('varinha-galho')],
});

function conferirMissoes(d) {
  const m = { quadro: [], ativa: null, pessoas: {} };
  if (Array.isArray(d?.quadro)) m.quadro = [...new Set(d.quadro.filter((id) => typeof id === 'string' && Object.hasOwn(LISTA, id)))].slice(0, NO_QUADRO);
  if (m.quadro.includes(d?.ativa?.id)) m.ativa = { id: d.ativa.id, p: progressoValido(LISTA[d.ativa.id], d.ativa.p) };
  for (const [id, x] of Object.entries(MISSOES)) {
    const s = d?.pessoas?.[id];
    if (s && typeof s === 'object') m.pessoas[id] = { p: progressoValido(x, s.p), feita: s.feita === true };
  }
  return m;
}

function conferir(d) {
  if (!d || typeof d !== 'object') return null;
  if (d.versao === 1) d = daVersao1(d);
  if (d.versao === 2) d = daVersao2(d);
  if (d.versao === 3) d = daVersao3(d);
  if (d.versao !== 4) return null;
  const p = novo(), limpo = ({ id, r, m }) => (ITENS[id].lugar === 'arma' && Number.isInteger(m) && m >= 1 && m <= MAX_MELHORIA ? { id, r, m } : { id, r });
  p.intro = d.intro === true;
  if (Object.hasOwn(DIFICULDADES, d.dificuldade)) p.dificuldade = d.dificuldade;
  if (Array.isArray(d.grupo)) p.grupo = CLASSES.filter((c) => c === 'warrior' || d.grupo.includes(c));
  if (Number.isInteger(d.xp) && d.xp >= 0) p.xp = d.xp;
  if (Number.isInteger(d.moedas) && d.moedas >= 0) p.moedas = Math.min(999999, d.moedas);
  if (Number.isInteger(d.brasas) && d.brasas >= 0 && d.brasas <= 6) p.brasas = d.brasas;
  if (Array.isArray(d.ouvidas)) p.ouvidas = Object.keys(REVELAM).filter((k) => d.ouvidas.includes(k));
  for (const b of Object.values(BANCAS)) {
    if (Array.isArray(d[b]?.itens)) p[b].itens = d[b].itens.filter((i) => itemValido(i) && PRECO.peca[i.r]).slice(0, BANCA.comum + BANCA.raro).map(({ id, r }) => ({ id, r }));
    if (Number.isInteger(d[b]?.resta) && d[b].resta >= 0 && d[b].resta <= BANCA.vitorias) p[b].resta = d[b].resta;
  }
  p.vela = d.vela === true;
  p.missoes = conferirMissoes(d.missoes);
  if (Array.isArray(d.bolsa)) p.bolsa = d.bolsa.filter(itemValido).slice(0, MAX_BOLSA + FOLGA).map(limpo);
  for (const c of CLASSES) {
    for (const l of LUGARES_EM_USO) {
      const i = d.veste?.[c]?.[l];
      if (!itemValido(i)) continue;
      if (cabeEm(i.id, c, l)) p.veste[c][l] = limpo(i);
      else if (l === 'arma' || l === 'apoio') p.bolsa.push(limpo(i)); // mão errada: vai para a bolsa, sem perder
    }
    const { arma, apoio } = p.veste[c];
    if (apoio && ITENS[arma.id].duas) { delete p.veste[c].apoio; p.bolsa.push(apoio); } // arma de duas mãos não deixa mão livre
  }
  for (const c of CLASSES) {
    const at = atributos(c, nivelDe(p.xp), p.veste[c]), vida = d.vida?.[c], mp = d.mp?.[c];
    if (Number.isInteger(vida) && vida > 0) p.vida[c] = Math.min(at.vida, vida);
    if (Number.isInteger(mp) && mp >= 0) p.mp[c] = Math.min(at.mp, mp);
  }
  if (Number.isInteger(d.etapa) && d.etapa >= 0 && d.etapa <= ETAPA_FIM) p.etapa = d.etapa;
  for (const k of Object.keys(POCAO)) if (Number.isInteger(d.pocoes?.[k]) && d.pocoes[k] > 0) p.pocoes[k] = Math.min(99, d.pocoes[k]);
  for (const k of Object.keys(INIMIGOS)) if (Number.isInteger(d.abates?.[k]) && d.abates[k] > 0) p.abates[k] = Math.min(9999, d.abates[k]);
  if (Array.isArray(d.baus)) p.baus = [...new Set(d.baus.filter((n) => Number.isInteger(n) && n >= 0 && n < 100))];
  p.itemContado = d.itemContado === true;
  for (const { marca } of FINS) p[marca] = d[marca] === true;
  if (Array.isArray(d.mapa) && d.mapa.length === 2 && d.mapa.every(Number.isFinite)) p.mapa = d.mapaLargo === true ? d.mapa : [Math.round(d.mapa[0] * ALARGOU), d.mapa[1]];
  const luta = conferirLuta(d.luta, p);
  if (luta) p.luta = luta;
  return p;
}

export function lerSalvo() {
  try {
    for (const k of [CHAVE, ...ANTIGAS]) {
      const d = conferir(JSON.parse(localStorage.getItem(k)));
      if (d) return d;
    }
    return null;
  } catch { return null; }
}
export let jogo = lerSalvo() ?? novo();
// Cópia do progresso (copia.js): o arquivo é dado de fora e passa pela mesma conferência do jogo salvo.
export function lerArquivo(texto) {
  try { return conferir(JSON.parse(texto)); } catch { return null; }
}
export function trazer(d) { jogo = d; salvar(); mudouRoupa(); }
export function salvar() {
  // navegação privada ou armazenamento cheio: o jogo segue, só não guarda
  try { localStorage.setItem(CHAVE, JSON.stringify(jogo)); } catch { /* sem armazenamento */ }
}
// Quem desenha os heróis (vestido.js) se inscreve aqui para saber que a roupa mudou: de um herói, ou de todos (sem argumento).
let mudouRoupa = () => {};
export function quandoVestir(f) { mudouRoupa = f; }
export function comecarNovo() { jogo = { ...novo(), dificuldade: jogo.dificuldade }; salvar(); mudouRoupa(); }
// No título: vale para o jogo salvo, na hora, e para o próximo jogo novo.
export function mudarDificuldade(d) {
  const salvo = lerSalvo();
  if (salvo) { jogo = salvo; mudouRoupa(); }
  jogo.dificuldade = d;
  if (salvo) salvar();
}
export const forcaDosMonstros = () => DIFICULDADES[jogo.dificuldade];
export function continuar() { jogo = lerSalvo() ?? novo(); mudouRoupa(); }

// A conversa de fim de fase que ainda falta (a chave em FINS), e o lugar onde a história está ('fim' = a vila ao amanhecer).
const faseAcabou = () => FINS.find((f) => jogo.etapa === f.etapa && !jogo[f.marca]);
export const fimPendente = () => faseAcabou()?.chave ?? null;
export const lugarAtual = () => faseAcabou()?.lugar ?? Math.min(jogo.etapa, ETAPA_FIM - 1);

// Conversa que revela a história: ainda falta ouvir?
export const aOuvir = (nome) => jogo.brasas > 0 && Object.hasOwn(REVELAM, nome) && !jogo.ouvidas.includes(nome);
export function ouvir(nome) {
  if (!aOuvir(nome)) return;
  jogo.ouvidas.push(nome);
  salvar();
}

// Moedas levadas na luta saem na hora e ficam salvas; `recuperar` devolve. Fechar o jogo no meio volta às da foto (retomarLuta), sem criar nem dobrar.
export function furtar(max) {
  const n = Math.min(max, jogo.moedas);
  jogo.moedas -= n;
  if (n) salvar();
  return n;
}
export function recuperar(n) { jogo.moedas = Math.min(999999, jogo.moedas + n); salvar(); }

// ---- vida e MP, que passam de uma luta para a outra ----
export function condicao(cls) {
  const at = atributos(cls, nivelDe(jogo.xp), jogo.veste[cls]);
  return { vida: Math.min(at.vida, jogo.vida[cls] ?? at.vida), mp: Math.min(at.mp, jogo.mp[cls] ?? at.mp) };
}
// Derrota: nada se perde; o grupo acorda na vila com parte da vida e o MP que tinha antes da luta.
export function perder() {
  for (const c of jogo.grupo) jogo.vida[c] = Math.max(1, Math.round(atributos(c, nivelDe(jogo.xp)).vida * VIDA_DERROTA));
  jogo.mapa = null;
  delete jogo.luta;
  salvar();
}

// Fuga de luta solta: sem XP nem item; vida e MP ficam como estão (quem caiu levanta, como na vitória).
export function fugir(herois) {
  for (const u of herois) { jogo.vida[u.cls] = u.vivo ? u.vida : Math.max(1, Math.round(u.max * VIDA_CAIDO)); jogo.mp[u.cls] = u.mp; }
  delete jogo.luta;
  salvar();
}

// ---- o que se faz numa luta e as missões contam: nucleo, aparos, saltos, pocoes. Só vale se a luta for vencida ----
let feitos = {};
export function marcar(que) { feitos[que] = (feitos[que] ?? 0) + 1; }

// ---- foto de antes da luta ----
// `luta`: { solta: null (a da história) ou { n, grupo }, vida, mp, pocoes, moedas, vela }. Existe só enquanto a luta não termina.
export function fotografarLuta(solta) {
  feitos = {};
  jogo.luta = { solta, vida: { ...jogo.vida }, mp: { ...jogo.mp }, pocoes: { ...jogo.pocoes }, moedas: jogo.moedas, vela: jogo.vela };
  salvar();
}
export function apagarLuta() {
  if (!jogo.luta) return;
  delete jogo.luta;
  salvar();
}
// Jogo fechado no meio da luta: volta vida, MP, poções e moedas da foto e devolve a foto, para recomeçar; sem foto, null.
export function retomarLuta() {
  const foto = jogo.luta;
  if (!foto) return null;
  Object.assign(jogo, { vida: { ...foto.vida }, mp: { ...foto.mp }, pocoes: { ...foto.pocoes }, moedas: foto.moedas, vela: foto.vela });
  salvar();
  return foto;
}
// "Tentar de novo" depois da derrota: vida, MP e lugar no mapa de antes; a poção gasta continua gasta.
export function repetirLuta({ vida, mp }, mapa) {
  Object.assign(jogo, { vida: { ...vida }, mp: { ...mp }, mapa });
  salvar();
}
function conferirLuta(d, p) {
  if (!d || typeof d !== 'object') return null;
  let solta = null;
  if (d.solta) {
    const { n, grupo } = d.solta;
    if (!Number.isInteger(n) || n < 0 || n >= 100 || !Array.isArray(grupo) || !grupo.length || grupo.length > 3 || !grupo.every((t) => Object.hasOwn(INIMIGOS, t))) return null;
    solta = { n, grupo: [...grupo] };
  } else if (!ETAPAS[p.etapa]) return null;
  const foto = { solta, vida: {}, mp: {}, pocoes: {}, moedas: Number.isInteger(d.moedas) && d.moedas >= 0 ? Math.min(999999, d.moedas) : p.moedas, vela: d.vela === true }; // foto de antes da 0.7.0 não tem moedas
  for (const c of CLASSES) {
    const at = atributos(c, nivelDe(p.xp), p.veste[c]), vida = d.vida?.[c], mp = d.mp?.[c];
    if (Number.isInteger(vida) && vida > 0) foto.vida[c] = Math.min(at.vida, vida);
    if (Number.isInteger(mp) && mp >= 0) foto.mp[c] = Math.min(at.mp, mp);
  }
  for (const k of Object.keys(POCAO)) foto.pocoes[k] = Number.isInteger(d.pocoes?.[k]) && d.pocoes[k] > 0 ? Math.min(99, d.pocoes[k]) : 0;
  return foto;
}

// ---- mochila ----
function guardar(item) { jogo.bolsa.unshift(item); jogo.bolsa.length = Math.min(jogo.bolsa.length, MAX_BOLSA); }
// Como fica a roupa ao equipar um item (da bolsa ou da banca): { veste, saem, bolsa }, ou null se não der.
export function previsao(item, mao) {
  const r = aoVestir(jogo.veste[ITENS[item.id].de], jogo.bolsa, item, mao);
  if (!r) return null;
  const vestidos = Object.values(r.veste), n = jogo.bolsa.indexOf(item), bolsa = [...jogo.bolsa];
  bolsa.splice(n < 0 ? 0 : n, n < 0 ? 0 : 1, ...r.saem); // o que sai volta para a posição do que entrou
  return { ...r, bolsa: bolsa.filter((i) => !vestidos.includes(i)) };
}
// Com a bolsa cheia, só a troca que não aumenta o que está guardado.
export const podeEquipar = (item, mao) => {
  const r = previsao(item, mao);
  return !!r && r.bolsa.length <= Math.max(MAX_BOLSA, jogo.bolsa.length);
};
// Quanto muda o atributo do item (Ataque, Armadura, MP, ou o ataque da adaga) se ele for equipado.
export function diferenca(item, mao) {
  const r = previsao(item, mao), it = ITENS[item.id];
  if (!r) return 0;
  const campo = it.dado === 'MP' ? 'mp' : it.dado === 'Armadura' ? 'armadura' : it.perto ? 'atkPerto' : 'atk';
  const de = (veste) => atributos(it.de, nivelDe(jogo.xp), veste)[campo];
  return de(r.veste) - de(jogo.veste[it.de]);
}
// Veste um item da bolsa em quem pode usá-lo; o que estava no lugar volta para a bolsa.
export function equipar(item, mao) {
  if (!jogo.bolsa.includes(item) || !podeEquipar(item, mao)) return false;
  const { veste, bolsa } = previsao(item, mao), { de } = ITENS[item.id];
  jogo.veste[de] = veste;
  jogo.bolsa = bolsa;
  salvar();
  mudouRoupa(de);
  return true;
}
// Tira e guarda o que não é fixo. Com a bolsa cheia não tira: o item mais antigo se perderia.
export const podeTirar = (cls, lugar) => {
  const item = jogo.veste[cls][lugar];
  return !!item && !fixo(item, lugar) && jogo.bolsa.length < MAX_BOLSA;
};
export function desequipar(cls, lugar) {
  if (!podeTirar(cls, lugar)) return false;
  const item = jogo.veste[cls][lugar];
  delete jogo.veste[cls][lugar];
  guardar(item);
  salvar();
  mudouRoupa(cls);
  return true;
}
// Gasta uma poção; devolve o efeito dela, ou null se não houver.
export function gastarPocao(id) {
  if (!(jogo.pocoes[id] > 0)) return null;
  jogo.pocoes[id] -= 1;
  marcar('pocoes');
  salvar();
  return POCAO[id];
}
// Fora da luta, só as poções de vida e de mana se usam.
export function usarPocao(cls, id) {
  const p = POCAO[id], campo = p?.cura ? 'vida' : p?.mp ? 'mp' : null;
  if (!campo) return false;
  const max = atributos(cls, nivelDe(jogo.xp), jogo.veste[cls])[campo], agora = condicao(cls)[campo];
  if (agora >= max || !gastarPocao(id)) return false;
  jogo[campo][cls] = Math.min(max, agora + Math.round(max * (p.cura ?? p.mp)));
  salvar();
  return true;
}

// ---- lojas das cidades: conferem o saldo, mudam, salvam e dizem se deu certo ----
function pagar(preco) {
  if (jogo.moedas < preco) return false;
  jogo.moedas -= preco;
  return true;
}
export const cansado = () => jogo.grupo.some((c) => {
  const at = atributos(c, nivelDe(jogo.xp), jogo.veste[c]), u = condicao(c);
  return u.vida < at.vida || u.mp < at.mp;
});
export function descansar() {
  if (!cansado() || !pagar(PRECO.descanso)) return false;
  Object.assign(jogo, { vida: {}, mp: {} });
  salvar();
  return true;
}
export function comprarPocao(id) {
  if (!Object.hasOwn(POCAO, id) || jogo.pocoes[id] >= 99 || !pagar(PRECO.pocao[id])) return false;
  jogo.pocoes[id] += 1;
  salvar();
  return true;
}
export function abrirBanca(cidade = 'vila') {
  const b = BANCAS[cidade];
  if (jogo[b].resta <= 0) { jogo[b] = { itens: sortearBanca(cidade), resta: BANCA.vitorias }; salvar(); }
  return jogo[b].itens;
}
export function comprarPeca(item, cidade = 'vila') {
  const { itens } = jogo[BANCAS[cidade]], n = itens.indexOf(item);
  if (n < 0 || jogo.bolsa.length >= MAX_BOLSA || !pagar(PRECO.peca[item.r])) return false;
  itens.splice(n, 1);
  guardar(item);
  salvar();
  return true;
}
// Arma que só a loja da cidade vende: sempre comum, e não acaba.
export function comprarArma(id) {
  if (!Object.hasOwn(ITENS, id) || !ITENS[id].deLoja || jogo.bolsa.length >= MAX_BOLSA || !pagar(PRECO.armaDeLoja)) return false;
  guardar(comum(id));
  salvar();
  return true;
}
export function acenderVela() {
  if (jogo.vela || !pagar(PRECO.vela)) return false;
  jogo.vela = true;
  salvar();
  return true;
}
// Começou uma luta contra esqueletos: a vela se gasta. Diz se havia uma acesa.
export function gastarVela() {
  if (!jogo.vela) return false;
  jogo.vela = false;
  salvar();
  return true;
}
// Só o que está na bolsa se vende: o vestido não fica nela.
export function vender(item) {
  const n = jogo.bolsa.indexOf(item);
  if (n < 0) return false;
  jogo.bolsa.splice(n, 1);
  jogo.moedas = Math.min(999999, jogo.moedas + PRECO.venda[item.r]);
  salvar();
  return true;
}
export function melhorar(cls) {
  const arma = jogo.veste[cls].arma;
  if ((arma.m ?? 0) >= MAX_MELHORIA || !pagar(PRECO.melhorar)) return false;
  arma.m = (arma.m ?? 0) + 1;
  salvar();
  return true;
}

// ---- missões ----
// Moedas e experiência fora da luta; subindo de nível, o grupo se enche, como na vitória.
function premiar({ xp, moedas }) {
  const antes = nivelDe(jogo.xp);
  jogo.xp += xp;
  jogo.moedas = Math.min(999999, jogo.moedas + moedas);
  if (nivelDe(jogo.xp) > antes) Object.assign(jogo, { vida: {}, mp: {} });
}
const naLista = () => Object.keys(LISTA).filter((id) => jogo.etapa >= (LISTA[id].etapa ?? 0));
// As três da taverna. Só completa o que falta: a troca é ao receber.
export function quadro() {
  const { quadro: q } = jogo.missoes, faltam = NO_QUADRO - q.length;
  if (faltam > 0) { q.push(...naLista().filter((id) => !q.includes(id)).slice(0, faltam)); salvar(); }
  return q;
}
export function aceitar(id) {
  if (jogo.missoes.ativa || !quadro().includes(id)) return false;
  jogo.missoes.ativa = { id, p: {} };
  salvar();
  return true;
}
export function desistir() {
  if (!jogo.missoes.ativa) return false;
  jogo.missoes.ativa = null;
  salvar();
  return true;
}
// Recebe a da taverna já cumprida; no lugar dela entra uma que não estava no quadro.
export function receber() {
  const m = jogo.missoes, a = m.ativa;
  if (!a || !cumprida(LISTA[a.id], a.p)) return false;
  const fora = naLista().filter((id) => !m.quadro.includes(id));
  if (fora.length) m.quadro[m.quadro.indexOf(a.id)] = fora[Math.floor(Math.random() * fora.length)];
  m.ativa = null;
  premiar(LISTA[a.id]);
  salvar();
  return true;
}
// O que este morador tem a tratar agora: { id, tipo: 'entrega' | 'passo' | 'pede', falas }, ou null.
export function missaoCom(quem) {
  const achados = Object.entries(MISSOES).flatMap(([id, m]) => {
    const s = jogo.missoes.pessoas[id];
    if (s?.feita) return [];
    if (!s) return m.quem === quem && jogo.brasas >= m.brasas ? [{ id, tipo: 'pede', falas: m.pede }] : [];
    if (m.quem === quem && cumprida(m, s.p)) return [{ id, tipo: 'entrega', falas: m.entrega }];
    const passo = m.passos?.[s.p.passo ?? 0];
    return passo?.[0] === quem ? [{ id, tipo: 'passo', falas: passo[1] }] : [];
  });
  return ['entrega', 'passo', 'pede'].map((t) => achados.find((a) => a.tipo === t)).find(Boolean) ?? null;
}
// Depois da conversa: aceita, avança ou entrega. Na entrega devolve { xp, moedas }.
export function tratar({ id, tipo }) {
  const m = MISSOES[id], { pessoas } = jogo.missoes;
  if (tipo === 'pede') pessoas[id] = { p: {}, feita: false };
  else if (tipo === 'passo') pessoas[id].p = somar(m, pessoas[id].p, { passo: 1 });
  else { pessoas[id].feita = true; premiar(m); }
  salvar();
  return tipo === 'entrega' ? { xp: m.xp, moedas: m.moedas } : null;
}
// As que estão em curso: [{ nome, feito, total }], a da taverna primeiro.
export function emCurso() {
  const { ativa, pessoas } = jogo.missoes, ver = (m, p) => ({ nome: m.nome, feito: feitoDe(m, p), total: totalDe(m) });
  return [...(ativa ? [ver(LISTA[ativa.id], ativa.p)] : []), ...Object.entries(pessoas).filter(([, s]) => !s.feita).map(([id, s]) => ver(MISSOES[id], s.p))];
}
function contarMissoes(v) {
  const { ativa, pessoas } = jogo.missoes;
  if (ativa) ativa.p = somar(LISTA[ativa.id], ativa.p, LISTA[ativa.id].conta(v));
  for (const [id, s] of Object.entries(pessoas)) if (!s.feita) s.p = somar(MISSOES[id], s.p, MISSOES[id].conta(v));
}

// Abre um baú do mapa, uma vez só. O item já fica guardado, mesmo que o jogador feche antes de a animação acabar.
export function abrirBau(n, tipo) {
  if (jogo.baus.includes(n)) return null;
  const item = sortearItem(BAU[tipo].minimo);
  jogo.baus.push(n);
  guardar(item);
  salvar();
  return item;
}

// Quanto rende o golpe de um herói neste monstro, com as fraquezas que o jogador já revelou.
export const rende = (tex, tipo, parte) => rendimento(jogo.abates, tex, tipo, parte);
// Soma os derrotados; devolve as fraquezas que acabaram de ser reveladas e se saiu um Dano Mestre.
function contarAbates(inimigos = []) {
  const antes = { ...jogo.abates };
  for (const m of inimigos) jogo.abates[m] = (jogo.abates[m] ?? 0) + 1;
  const fraquezas = [...new Set(inimigos)].flatMap((tex) => reveladas(jogo.abates, tex).slice(reveladas(antes, tex).length).map((fraco) => ({ tex, fraco })));
  return { fraquezas, mestre: mestres(jogo.abates) > mestres(antes) ? mestres(jogo.abates) : 0 };
}

// Aplica a vitória e devolve o que mostrar na tela de resultado. Tudo o que caiu já está guardado.
// Luta solta não avança a história e sorteia item, poção e baú; a da história dá o `item` marcado nela.
// `herois`: como terminaram a luta; `derrotados`: os monstros que caíram, para as moedas (no chefe, não vêm da luta).
export function vencer({ xp, item, solta, inimigos, brasa }, { herois = [], derrotados = inimigos ?? [] } = {}) {
  const antes = jogo.xp, ganho = { item: null, pocao: null, bau: null }; // bau: { tipo, item }
  jogo.xp += xp;
  ganho.moedas = derrotados.reduce((n, m) => n + INIMIGOS[m].moedas, 0);
  jogo.moedas += ganho.moedas;
  for (const b of Object.values(BANCAS)) if (jogo[b].resta > 0) jogo[b].resta -= 1;
  contarMissoes({ solta: !!solta, n: jogo.luta?.solta?.n, inimigos: inimigos ?? [], dePe: herois.length > 0 && herois.every((u) => u.vivo), feitos });
  if (nivelDe(jogo.xp) > nivelDe(antes)) Object.assign(jogo, { vida: {}, mp: {} }); // subiu de nível: todos cheios
  else for (const u of herois) { jogo.vida[u.cls] = u.vivo ? u.vida : Math.max(1, Math.round(u.max * VIDA_CAIDO)); jogo.mp[u.cls] = u.mp; }
  Object.assign(ganho, contarAbates(inimigos));
  if (solta) {
    if (Math.random() < DROP.item) ganho.item = sortearItem();
    if (Math.random() < DROP.pocao) ganho.pocao = sortearPocao();
    if (Math.random() < DROP.bau) { const tipo = sortearBau(); ganho.bau = { tipo, item: sortearItem(BAU[tipo].minimo) }; }
  } else {
    jogo.etapa += 1;
    if (brasa) jogo.brasas = Math.max(jogo.brasas, brasa);
    if (item) ganho.item = { id: item, r: 'comum' };
  }
  if (ganho.item) guardar(ganho.item);
  if (ganho.bau) guardar(ganho.bau.item);
  if (ganho.pocao) jogo.pocoes[ganho.pocao] = Math.min(99, jogo.pocoes[ganho.pocao] + 1);
  delete jogo.luta;
  salvar();
  return { xp, ...ganho, antes, depois: jogo.xp, nivelAntes: nivelDe(antes), nivel: nivelDe(jogo.xp) };
}
