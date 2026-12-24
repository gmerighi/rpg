// Medidas do campo tático e contas em casas.
import { CAMPO } from './dados.js';

export const { cols: COLS, linhas: LINHAS, casa: C, ox: OX, oy: OY } = CAMPO;
export const chave = (c, r) => `${c},${r}`;
export const casas = (u, c = u.c, r = u.r) => {
  const out = [];
  for (let i = 0; i < u.tam; i++) for (let j = 0; j < u.tam; j++) out.push([c + i, r + j]);
  return out;
};
// menor distância entre duas unidades, contando todas as casas que ocupam
export const dist = (a, b, c = a.c, r = a.r) => Math.min(...casas(a, c, r).flatMap(([x, y]) => casas(b).map(([p, q]) => Math.abs(x - p) + Math.abs(y - q))));
