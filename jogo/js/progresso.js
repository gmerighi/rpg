// Progresso salvo no próprio navegador (localStorage). O que for lido é conferido campo a campo:
// um registro estragado vira jogo novo em vez de quebrar a tela.
import { CLASSES, LUTAS, INIMIGOS, reveladas, mestres, rendimento, nivelDe } from './dados.js';
import { ITENS, ARMA_INICIAL, LUGARES_EM_USO, POCAO, BAU, DROP, itemValido, sortearItem, sortearPocao, sortearBau } from './itens.js';

const CHAVE = 'a-ultima-forja';
const MAX_BOLSA = 300;
const comum = (id) => ({ id, r: 'comum' });
const novo = () => ({
  versao: 2, intro: false, grupo: ['warrior'], xp: 0,
  etapa: 0, // 0..2 = próxima luta em turnos, 3 = chefe, 4 = fase concluída
  veste: Object.fromEntries(CLASSES.map((c) => [c, { arma: comum(ARMA_INICIAL[c]) }])), // o que cada herói usa: { lugar: item }
  bolsa: [], // itens guardados, do mais novo para o mais antigo; o que está vestido não fica aqui
  pocoes: Object.fromEntries(Object.keys(POCAO).map((k) => [k, 0])),
  abates: {}, // quantos de cada monstro já foram derrotados, { tipo: n }
  baus: [], // baús do mapa já abertos (posição na lista de mapa.json)
  itemContado: false, fimContado: false,
  mapa: null, // onde o grupo parou no mapa-múndi, [x, y]
});
export const ETAPA_CHEFE = LUTAS.length;
export const ETAPA_FIM = LUTAS.length + 1;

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

function conferir(d) {
  if (!d || typeof d !== 'object') return null;
  if (d.versao === 1) d = daVersao1(d);
  if (d.versao !== 2) return null;
  const p = novo(), limpo = ({ id, r }) => ({ id, r });
  p.intro = d.intro === true;
  if (Array.isArray(d.grupo)) p.grupo = CLASSES.filter((c) => c === 'warrior' || d.grupo.includes(c));
  if (Number.isInteger(d.xp) && d.xp >= 0) p.xp = d.xp;
  if (Number.isInteger(d.etapa) && d.etapa >= 0 && d.etapa <= ETAPA_FIM) p.etapa = d.etapa;
  if (Array.isArray(d.bolsa)) p.bolsa = d.bolsa.filter(itemValido).slice(0, MAX_BOLSA).map(limpo);
  for (const c of CLASSES) for (const l of LUGARES_EM_USO) {
    const i = d.veste?.[c]?.[l];
    if (itemValido(i) && ITENS[i.id].de === c && ITENS[i.id].lugar === l) p.veste[c][l] = limpo(i);
  }
  for (const k of Object.keys(POCAO)) if (Number.isInteger(d.pocoes?.[k]) && d.pocoes[k] > 0) p.pocoes[k] = Math.min(99, d.pocoes[k]);
  for (const k of Object.keys(INIMIGOS)) if (Number.isInteger(d.abates?.[k]) && d.abates[k] > 0) p.abates[k] = Math.min(9999, d.abates[k]);
  if (Array.isArray(d.baus)) p.baus = [...new Set(d.baus.filter((n) => Number.isInteger(n) && n >= 0 && n < 100))];
  p.itemContado = d.itemContado === true;
  p.fimContado = d.fimContado === true;
  if (Array.isArray(d.mapa) && d.mapa.length === 2 && d.mapa.every(Number.isFinite)) p.mapa = d.mapa;
  return p;
}

export function lerSalvo() {
  try { return conferir(JSON.parse(localStorage.getItem(CHAVE))); } catch { return null; }
}
export let jogo = lerSalvo() ?? novo();
export function salvar() {
  // navegação privada ou armazenamento cheio: o jogo segue, só não guarda
  try { localStorage.setItem(CHAVE, JSON.stringify(jogo)); } catch { /* sem armazenamento */ }
}
// Quem desenha os heróis (vestido.js) se inscreve aqui para saber que a roupa mudou: de um herói, ou de todos (sem argumento).
let mudouRoupa = () => {};
export function quandoVestir(f) { mudouRoupa = f; }
export function comecarNovo() { jogo = novo(); salvar(); mudouRoupa(); }
export function continuar() { jogo = lerSalvo() ?? novo(); mudouRoupa(); }

// ---- mochila ----
function guardar(item) { jogo.bolsa.unshift(item); jogo.bolsa.length = Math.min(jogo.bolsa.length, MAX_BOLSA); }
// Veste um item da bolsa em quem pode usá-lo; o que estava no lugar volta para a mesma posição da bolsa.
export function equipar(item) {
  const n = jogo.bolsa.indexOf(item);
  if (n < 0) return false;
  const { de, lugar } = ITENS[item.id], antes = jogo.veste[de][lugar];
  jogo.bolsa.splice(n, 1, ...(antes ? [antes] : []));
  jogo.veste[de][lugar] = item;
  salvar();
  mudouRoupa(de);
  return true;
}
// Tira uma roupa e guarda. A arma não sai, só se troca: ninguém luta de mãos vazias.
export function desequipar(cls, lugar) {
  const item = jogo.veste[cls][lugar];
  if (!item || lugar === 'arma') return false;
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
  salvar();
  return POCAO[id];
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
export function vencer({ xp, item, solta, inimigos }) {
  const antes = jogo.xp, ganho = { item: null, pocao: null, bau: null }; // bau: { tipo, item }
  jogo.xp += xp;
  Object.assign(ganho, contarAbates(inimigos));
  if (solta) {
    if (Math.random() < DROP.item) ganho.item = sortearItem();
    if (Math.random() < DROP.pocao) ganho.pocao = sortearPocao();
    if (Math.random() < DROP.bau) { const tipo = sortearBau(); ganho.bau = { tipo, item: sortearItem(BAU[tipo].minimo) }; }
  } else {
    jogo.etapa += 1;
    if (item) ganho.item = { id: item, r: 'comum' };
  }
  if (ganho.item) guardar(ganho.item);
  if (ganho.bau) guardar(ganho.bau.item);
  if (ganho.pocao) jogo.pocoes[ganho.pocao] = Math.min(99, jogo.pocoes[ganho.pocao] + 1);
  salvar();
  return { xp, ...ganho, antes, depois: jogo.xp, nivelAntes: nivelDe(antes), nivel: nivelDe(jogo.xp) };
}
