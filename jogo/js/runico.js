// Runas nas lutas: o efeito no ataque comum e o golpe rúnico, para os dois modos. Os números ficam em runas.js; a cena aplica o dano
// por `bater(monstro, dano, tipo)`, `atrasar(monstro)` e `rende`.
import { HEROIS, rolar } from './dados.js';
import { rende } from './progresso.js';
import { COR_RUNA, DANO_RUNICO, golpeComRunas } from './runas.js';
import { espera, tween } from './interface.js';
import { tocar } from './som.js';
import { numero, efeito } from './combate.js';
import { atkDe } from './habilidades.js';

// Estouro curto na cor da pedra; com `de`, um risco que sai de lá (o salto do Raio).
export function faisca(scene, u, runa, de = null) {
  const x = u.spr.x, y = u.spr.y - u.alt / 2, cor = COR_RUNA[runa];
  const g = scene.add.graphics({ x, y }).setDepth(8650);
  g.fillStyle(cor, 0.45).fillCircle(0, 0, 22).lineStyle(6, cor, 1).strokeCircle(0, 0, 28);
  for (let i = 0; i < 8; i++) { const a = (i / 8) * Math.PI * 2; g.lineBetween(Math.cos(a) * 34, Math.sin(a) * 34, Math.cos(a) * 52, Math.sin(a) * 52); }
  scene.tweens.add({ targets: g, scale: 1.7, alpha: 0, duration: 420, ease: 'Quad.easeOut', onComplete: () => g.destroy() });
  if (!de) return;
  const l = scene.add.graphics().setDepth(8640).lineStyle(6, cor, 1), x0 = de.spr.x, y0 = de.spr.y - de.alt / 2;
  l.beginPath().moveTo(x0, y0).lineTo(x0 + (x - x0) * 0.35, y0 + (y - y0) * 0.35 - 30).lineTo(x0 + (x - x0) * 0.65, y0 + (y - y0) * 0.65 + 24).lineTo(x, y).strokePath();
  scene.tweens.add({ targets: l, alpha: 0, duration: 380, onComplete: () => l.destroy() });
}

export function curar(scene, u, quanto) {
  const ganho = Math.min(u.max - u.vida, quanto);
  if (ganho <= 0 || !u.vivo) return;
  u.vida += ganho;
  numero(scene, u.spr.x, u.spr.y - u.alt - 10, ganho, true, false, '#8ee07a');
}

// O que as pedras de `u` fazem num ataque comum de `dano` em `alvo`. `outros`: os que o golpe secundário alcança.
// Devolve o que somar no alvo e os golpes secundários já em andamento, para a cena esperar junto.
export function aplicarRunas(scene, u, alvo, dano, outros, { bater, atrasar }) {
  const e = golpeComRunas(u.runas, dano, alvo, outros), { tipo } = HEROIS[u.cls], feitos = [];
  if (!u.runas?.length || !alvo.vivo) return { bonus: 0, feitos };
  [...new Set(u.runas)].forEach((r) => faisca(scene, alvo, r));
  for (const s of e.espalha) { faisca(scene, s.alvo, 'fogo'); feitos.push(bater(s.alvo, s.dano * rende(s.alvo.tex, s.tipo), s.tipo)); }
  if (e.salto) { faisca(scene, e.salto.alvo, 'raio', alvo); feitos.push(bater(e.salto.alvo, e.salto.dano * rende(e.salto.alvo.tex, tipo), tipo)); }
  if (e.atrasa) atrasar(alvo);
  if (e.cura) curar(scene, u, e.cura);
  return { bonus: e.bonus, feitos };
}

// Como cada golpe entra em cena: de onde a arte nasce (`origem`), como começa e como termina.
const CENA = {
  fogo: { origem: [0.5, 0.95], de: { scaleX: 0.3, scaleY: 0.1 }, som: 'explosao' },
  raio: { origem: [0.5, 0.95], de: { scaleX: 0.5, scaleY: 1.6, alpha: 0.2 }, som: 'explosao' },
  gelo: { origem: [0.5, 0.95], de: { scaleX: 1.1, scaleY: 0.05 }, som: 'marreta' },
  sangue: { origem: [0.5, 0.5], de: { angle: -130, scaleX: 0.4, scaleY: 0.4 }, som: 'espada' },
  luz: { origem: [0.5, 0.95], de: { scaleX: 0.05, scaleY: 1.3 }, som: 'fogo' },
  prisma: { origem: [0.5, 0.5], de: { angle: -90, scaleX: 0.1, scaleY: 0.1 }, som: 'explosao' },
};
async function estourar(scene, id, o) {
  const c = CENA[id], meio = c.origem[1] === 0.5, lado = Math.max(170, Math.min(260, o.alt * 2));
  const im = scene.add.image(o.spr.x, meio ? o.spr.y - o.alt / 2 : o.spr.y + 6, `runico-${id}`).setOrigin(...c.origem).setDepth(8700);
  const k = lado / Math.max(im.width, im.height);
  im.setScale(k * (c.de.scaleX ?? 1), k * (c.de.scaleY ?? 1)).setAlpha(c.de.alpha ?? 1).setAngle(c.de.angle ?? 0);
  tocar(scene, c.som, 0.7);
  await tween(scene, { targets: im, scaleX: k, scaleY: k, alpha: 1, angle: 0, duration: 200, ease: 'Back.easeOut' });
  scene.tweens.add({ targets: im, alpha: 0, scaleX: k * 1.18, scaleY: k * 1.18, delay: 160, duration: 260, onComplete: () => im.destroy() });
}

// Solta o golpe rúnico de `u` (a cena já gastou a ação e zerou a carga). `alvo`: o escolhido, nos golpes de um só.
export async function soltarRunico(scene, u, alvo, { vivos, herois, bater, atrasar }) {
  const { id, forca, runas } = u.runico, cfg = DANO_RUNICO[id], golpe = u.golpeComum, { tipo } = HEROIS[u.cls];
  u.spr.stop().setTexture(`${u.cls}-golpe-3`);
  efeito(scene, u.cls, u.spr.x, u.spr.y - u.alt / 2, 0.7);
  runas.forEach((r, i) => scene.time.delayedCall(i * 90, () => faisca(scene, u, r)));
  await espera(scene, 320);
  u.spr.setTexture(`${u.cls}-golpe-5`);
  let tirado = 0;
  const acertar = async (o) => {
    const t = cfg.tipo ?? tipo, osso = (cfg.osso && o.osso) || 1, antes = o.vida;
    scene.cameras.main.shake(160, 0.007);
    await estourar(scene, id, o);
    const feito = bater(o, rolar(atkDe(u, golpe), golpe.mult) * cfg.mult * forca * osso * rende(o.tex, t), t);
    tirado += antes - o.vida; // o dano entra na hora: a espera é só da reação
    await feito;
  };
  if (cfg.em === 'sorte') {
    for (let i = 0; i < cfg.vezes && vivos().length; i++) await acertar(Phaser.Utils.Array.GetRandom(vivos()));
  } else {
    const quem = cfg.em === 'um' ? [alvo?.vivo ? alvo : vivos()[0]].filter(Boolean) : vivos();
    if (cfg.atrasa) quem.forEach(atrasar);
    await Promise.all(quem.map(acertar));
  }
  if (cfg.vampiro && tirado > 0) {
    const dePe = herois();
    for (const h of dePe) curar(scene, h, Math.ceil(tirado * cfg.vampiro / dePe.length));
  }
  if (u.vivo) u.spr.play(`${u.cls}-idle`);
}
