// Cargas de ação: cada ataque, habilidade, apoio ou poção gasta uma; Defender gasta as que restarem. Valem nas duas lutas, para heróis e monstros.
import { COR } from './cores.js';
import { cargasDe, CARGAS, INIMIGOS } from './dados.js';

export function carregar(u, nivel) {
  u.cargasMax = u.heroi ? cargasDe(nivel) : INIMIGOS[u.tex]?.cargas ?? CARGAS.base;
  u.cargas = u.cargasMax;
  return u;
}
export const recarregar = (u) => { u.cargas = u.cargasMax; };

// Brasas embaixo das barras, centradas em `x`: acesa é ação disponível; apagada, gasta.
export function desenharCargas(g, x, y, u, r = 6) {
  const passo = r * 2 + 5, x0 = x - ((u.cargasMax - 1) * passo) / 2;
  for (let i = 0; i < u.cargasMax; i++) {
    const cx = x0 + i * passo, acesa = i < u.cargas;
    const losango = (k) => g.fillPoints([{ x: cx, y: y - k * 1.2 }, { x: cx + k, y }, { x: cx, y: y + k * 1.2 }, { x: cx - k, y }], true);
    g.fillStyle(COR.noite, 1); losango(r + 2.5);
    g.fillStyle(acesa ? 0xff7a2a : 0x4a3a36, 1); losango(r);
    if (acesa) { g.fillStyle(0xffe08a, 1); losango(r * 0.5); }
  }
}
// No botão de uma magia: um losango por ação que ela gasta, só quando é mais de uma.
export function desenharCusto(g, x, y, acoes) {
  if (acoes > 1) desenharCargas(g, x, y, { cargas: acoes, cargasMax: acoes }, 4);
}
