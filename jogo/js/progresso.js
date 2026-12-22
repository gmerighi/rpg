// Progresso salvo no próprio navegador (localStorage). O que for lido é conferido campo a campo:
// um registro estragado vira jogo novo em vez de quebrar a tela.
import { CLASSES, ITENS, LUTAS, nivelDe } from './dados.js';

const CHAVE = 'a-ultima-forja';
const novo = () => ({
  versao: 1, intro: false, grupo: ['warrior'], xp: 0,
  etapa: 0, // 0..2 = próxima luta em turnos, 3 = chefe, 4 = fase concluída
  itens: ['espada-gasta', 'cajado-galho', 'arco-simples', 'martelo-pedra'],
  armas: { warrior: 'espada-gasta', mage: 'cajado-galho', rogue: 'arco-simples', dwarf: 'martelo-pedra' },
  itemContado: false, fimContado: false,
  mapa: null, // onde o grupo parou no mapa-múndi, [x, y]
});
export const ETAPA_CHEFE = LUTAS.length;
export const ETAPA_FIM = LUTAS.length + 1;

function conferir(d) {
  if (!d || typeof d !== 'object' || d.versao !== 1) return null;
  const p = novo();
  p.intro = d.intro === true;
  if (Array.isArray(d.grupo)) p.grupo = CLASSES.filter((c) => c === 'warrior' || d.grupo.includes(c));
  if (Number.isInteger(d.xp) && d.xp >= 0) p.xp = d.xp;
  if (Number.isInteger(d.etapa) && d.etapa >= 0 && d.etapa <= ETAPA_FIM) p.etapa = d.etapa;
  if (Array.isArray(d.itens)) p.itens = Object.keys(ITENS).filter((i) => p.itens.includes(i) || d.itens.includes(i));
  for (const c of CLASSES) {
    const a = d.armas?.[c];
    if (p.itens.includes(a) && ITENS[a].de === c) p.armas[c] = a;
  }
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
export function comecarNovo() { jogo = novo(); salvar(); }
export function continuar() { jogo = lerSalvo() ?? novo(); }

// Aplica a vitória e devolve o que mostrar na tela de resultado.
// Luta solta (com `drops`) não avança a história e sorteia uma arma que ainda falte.
export function vencer({ xp, item, drops, chance }) {
  const antes = jogo.xp;
  jogo.xp += xp;
  if (drops) {
    const faltam = drops.filter((d) => !jogo.itens.includes(d));
    if (faltam.length && Math.random() < chance) item = faltam[Math.floor(Math.random() * faltam.length)];
  } else jogo.etapa += 1;
  if (item && !jogo.itens.includes(item)) jogo.itens.push(item);
  salvar();
  return { xp, item, antes, depois: jogo.xp, nivelAntes: nivelDe(antes), nivel: nivelDe(jogo.xp) };
}
