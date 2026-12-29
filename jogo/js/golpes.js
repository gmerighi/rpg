// Golpes dos monstros na tela. Aqui só há desenho e movimento: dano e regras ficam em turnos.js e tatico.js.
// As artes saem de ferramentas/recortar_golpes.py: as poses de cada slime e os efeitos, quase todos virados para a esquerda.
import { espera, tween } from './interface.js';
import { tocar, SOM_DE } from './som.js';
import { INIMIGOS } from './dados.js';
import { ELITES, baseDe } from './elites.js';
import { pular, efeito, numero, projetil, respirar, pararRespiro, posar } from './combate.js';
import { TOTAL, temFolha } from './folhas.js';

export const POSES_MONSTROS = {
  'green-slime': ['dano', 'encher', 'cuspir', 'armar', 'bater'],
  'blue-slime': ['dano', 'armar', 'bater', 'boca', 'cheio'],
  'red-slime': ['dano', 'encher', 'cuspir', 'armar', 'bracos'],
  'goblin-scout': ['dano', 'armar', 'bater', 'caido'],
  'hopper-goblin': ['dano', 'agachar', 'salto', 'bater', 'caido'],
  'goblin-mage': ['dano', 'erguer', 'atirar', 'caido'],
  'skeleton-warrior': ['dano', 'armar', 'bater', 'caido'],
  'temple-guard': ['dano', 'armar', 'bater', 'caido'],
  'two-handed-skeleton': ['dano', 'armar', 'bater', 'caido'],
  'skeleton-mage': ['dano', 'erguer', 'atirar', 'caido'],
  'orc-warrior': ['dano', 'armar', 'bater', 'caido'],
  'orc-berserker': ['dano', 'armar', 'bater', 'caido'],
  'stone-golem': ['dano', 'armar', 'bater', 'caido'],
  'moss-golem': ['dano', 'armar', 'bater', 'caido'],
  'iron-golem': ['dano', 'armar', 'bater', 'caido'],
  'orc-shaman': ['dano', 'erguer', 'atirar', 'caido'],
  'glacial-golem': ['dano', 'armar', 'bater', 'caido'],
  'ghost-wraith': ['dano', 'armar', 'bater', 'caido'],
  'ice-elemental': ['dano', 'armar', 'bater', 'caido'],
  'dark-knight': ['dano', 'armar', 'bater', 'caido'],
  'shadow-stalker': ['dano', 'armar', 'bater', 'caido'],
  'fire-elemental': ['dano', 'armar', 'bater', 'caido'],
  'blue-flame-elemental': ['dano', 'armar', 'bater', 'caido'],
  'torre-arco': ['rachada', 'caida'],
  barricada: ['rachada', 'caida'],
};
// Os elites têm as mesmas poses do monstro base, com os mesmos sufixos (ferramentas/recortar_poses_elites.py).
for (const [id, { base }] of Object.entries(ELITES)) POSES_MONSTROS[id] = POSES_MONSTROS[base];
// As cores do fogo de quem atira: o laranja de sempre, o azul do Esqueleto Mago ou o verde do Orc Xamã (ferramentas/recortar_goblins.py).
// Do Golem de Ferro, que não tem fogo, o que cai na chuva é pedra; do Golem Glacial é gelo, e o chão dele fica de cristais.
const LARANJA = { bola: 'bola-de-fogo', estouro: 'mage', chama: 'chama', brasa: 'brasa' };
const FOGOS = {
  'skeleton-mage': { bola: 'bola-azul', estouro: 'alma', chama: 'chama-azul', brasa: 'brasa-azul' },
  'orc-shaman': { bola: 'bola-verde', estouro: 'clarao', chama: 'chama-verde' },
  'iron-golem': { ...LARANJA, brasa: 'pedra', punho: 'punho-ferro' },
  'glacial-golem': { estouro: 'alma', chama: 'geada', brasa: 'lasca', punho: 'punho-gelo', som: 'gelo-ataque' },
};
export const fogoDe = (tex) => FOGOS[tex] ?? LARANJA;
// quadros por segundo de cada efeito, todos com 4 quadros
export const FX_MONSTROS = { cuspe: 14, acido: 9, 'gosma-azul': 9, punho: 14, brasa: 12, 'chicote-verde': 14, 'chicote-azul': 14, fusao: 8, chama: 10, 'brasa-azul': 12, 'chama-azul': 10, 'chama-verde': 10, pedra: 12, 'punho-ferro': 14, geada: 6, lasca: 12, 'punho-gelo': 14 };
// Onde fica o ponto de apoio de cada efeito na imagem: a ponta de quem voa, o chão de quem estoura.
const ORIGEM = { cuspe: [0.18, 0.62], acido: [0.5, 0.9], 'gosma-azul': [0.5, 0.94], punho: [0.18, 0.6], brasa: [0.5, 0.86], 'brasa-azul': [0.5, 0.86], fusao: [0.5, 0.5], pedra: [0.5, 0.86], 'punho-ferro': [0.18, 0.6], lasca: [0.5, 0.86], 'punho-gelo': [0.18, 0.6] };
const contar = (scene, ms, passo, ease = 'Linear') => new Promise((ok) => { scene.tweens.addCounter({ from: 0, to: 1, duration: ms, ease, onUpdate: (t) => passo(t.getValue()), onComplete: () => { passo(1); ok(); } }); });
const peito = (u) => ({ x: u.spr.x, y: u.spr.y - u.alt * 0.5 });
const novo = (scene, nome, x, y, k, volta) => scene.add.sprite(x, y, `fx-${nome}-1`).setOrigin(...ORIGEM[nome]).setScale(k).setDepth(8450).play({ key: `fx-${nome}`, repeat: volta ? -1 : 0 });

// Estouro que toca uma vez e some.
export function respingar(scene, nome, x, y, k = 0.8) {
  const e = novo(scene, nome, x, y, k);
  e.once('animationcomplete', () => scene.tweens.add({ targets: e, alpha: 0, duration: 260, onComplete: () => e.destroy() }));
}
// O slime olha para a esquerda; vira quando o alvo está do outro lado (só acontece na luta do chefe).
const virar = (u, x) => u.spr.setFlipX(x > u.spr.x + 4);
async function encher(scene, u, pose, ms = 260) {
  pararRespiro(u);
  posar(u, pose);
  await tween(scene, { targets: u.spr, scaleX: u.esc * 1.1, scaleY: u.esc * 1.08, duration: ms, ease: 'Back.easeOut' });
}
function murchar(scene, u) {
  posar(u);
  u.spr.setFlipX(false);
  scene.tweens.add({ targets: u.spr, scaleX: u.esc, scaleY: u.esc, duration: 180, onComplete: () => { if (u.vivo && !u.respiro) respirar(scene, u); } });
}
// O monstro que tem som de ataque próprio usa o dele no lugar do de sempre.
const somDoGolpe = (scene, u, padrao, volume) => tocar(scene, SOM_DE[u.tex] ? `${SOM_DE[u.tex]}-ataque` : padrao, volume);
// O estouro a mais de quem é feito de fogo, de gelo ou de alma (efeitos de combate.js).
const ESTOUROS = { 'ghost-wraith': 'alma', 'ice-elemental': 'alma', 'fire-elemental': 'mage', 'blue-flame-elemental': 'alma' };
// Quem escapa dá um passo para trás e volta.
export async function desviar(scene, h) {
  tocar(scene, 'erra');
  await tween(scene, { targets: h.spr, x: h.spr.x - 46, duration: 130, yoyo: true, hold: 90, ease: 'Quad.easeOut' });
}

export async function cuspir(scene, u, alvo, aoAcertar) {
  virar(u, alvo.spr.x);
  await encher(scene, u, 'encher', 320);
  posar(u, 'cuspir');
  tocar(scene, 'cuspe', 0.6);
  const a = { x: u.spr.x - u.alt * 0.45, y: u.spr.y - u.alt * 0.5 }, b = peito(alvo), c = novo(scene, 'cuspe', a.x, a.y, 0.85, true);
  const onde = (k) => [a.x + (b.x - a.x) * k, a.y + (b.y - a.y) * k - Math.sin(k * Math.PI) * 110];
  await contar(scene, 460, (k) => {
    const [x, y] = onde(k), [x1, y1] = onde(k + 0.02);
    c.setPosition(x, y).setRotation(Math.atan2(y1 - y, x1 - x) - Math.PI + 0.42); // no desenho ele já desce um pouco
  });
  c.destroy();
  murchar(scene, u);
  respingar(scene, 'acido', b.x, alvo.spr.y + 4, 0.8);
  await aoAcertar(alvo);
}

// O chicote é um desenho só, da poça (direita) até a ponta (esquerda), esticado e girado até o alvo.
const RAIZ = [0.78, 0.94], PONTA = [0.05, 0.42];
function esticar(c, u, p, k = 1) {
  const x = u.spr.x - (p.x < u.spr.x ? 1 : -1) * u.alt * 0.2, y = u.spr.y - 4, dx = p.x - x, dy = p.y - y, lado = dx > 0 ? -1 : 1;
  const w = (RAIZ[0] - PONTA[0]) * c.width, h = (RAIZ[1] - PONTA[1]) * c.height, sy = 0.9, longe = Math.hypot(dx, dy);
  const sx = Math.max(0.25, Math.sqrt(Math.max(0, longe ** 2 - (h * sy) ** 2)) / w);
  // de lado oposto, a figura é espelhada e o giro também
  const giro = Math.atan2(dy, -Math.abs(dx)) - Math.atan2(-h * sy, -sx * w);
  c.setPosition(x, y).setScale(lado * sx * k, sy * (0.5 + 0.5 * k)).setRotation(lado * giro);
}
export async function chicotear(scene, u, alvo, aoAcertar, arrasto = 80) {
  const nome = baseDe(u.tex) === 'green-slime' ? 'chicote-verde' : 'chicote-azul', b = peito(alvo), verde = baseDe(u.tex) === 'green-slime';
  virar(u, b.x);
  await encher(scene, u, verde ? 'armar' : 'dano', 260);
  await espera(scene, 90);
  posar(u, verde ? 'bater' : null);
  tocar(scene, 'chicote', 0.7);
  const c = scene.add.sprite(0, 0, `fx-${nome}-1`).setOrigin(...RAIZ).setDepth(u.spr.depth - 0.5).play({ key: `fx-${nome}`, repeat: -1 });
  await contar(scene, 170, (k) => esticar(c, u, b, 0.15 + 0.85 * k), 'Quad.easeIn');
  respingar(scene, verde ? 'acido' : 'gosma-azul', b.x, alvo.spr.y + 4, verde ? 0.5 : 0.4);
  const x0 = alvo.spr.x, y0 = alvo.spr.y, dx = Math.sign(u.spr.x - x0) * arrasto, golpe = aoAcertar(alvo);
  await contar(scene, 240, (k) => { alvo.spr.x = x0 + dx * k; esticar(c, u, peito(alvo)); }, 'Quad.easeOut');
  await contar(scene, 180, (k) => esticar(c, u, peito(alvo), 1 - 0.9 * k));
  c.destroy();
  murchar(scene, u);
  await golpe;
  await tween(scene, { targets: alvo.spr, x: x0, y: y0, duration: 220, ease: 'Quad.easeOut' });
}

// O braço vira martelo (no Vermelho, punho de magma) e fica no alto até a vez seguinte: `u.base` guarda a pose e `u.arma` avisa a luta.
export async function erguerMartelo(scene, u) {
  somDoGolpe(scene, u, INIMIGOS[u.tex].corpo ? 'espada' : 'gosma', 0.6);
  u.arma = true; u.base = 'armar';
  await encher(scene, u, 'armar', 420);
  murchar(scene, u);
}
export function desfazerMartelo(scene, u) {
  if (!u.arma) return;
  u.arma = u.base = null;
  if (!INIMIGOS[u.tex].corpo) respingar(scene, u.tex === 'red-slime' ? 'brasa' : 'gosma-azul', u.spr.x, u.spr.y - u.alt * 0.7, 0.6);
  if (u.vivo) posar(u);
}
export async function martelar(scene, u, alvo, aoAcertar) {
  const x0 = u.spr.x, y0 = u.spr.y, magma = u.tex === 'red-slime', { x, y } = alvo.spr;
  await pular(scene, u, x + (magma ? u.alt * 0.75 : 195 * u.esc), y + 1, 110, 400);
  // com folha, a martelada leva 110 ms até o chão: saem desta pausa, para o golpe chegar na mesma hora (CHEGA, em turnos.js)
  const desce = !magma && temFolha(u.spr, u.tex, 'bater') ? 110 : 0;
  await espera(scene, 120 - desce);
  if (magma) {
    const p = novo(scene, 'punho', x, y - 210, 0.8, true).setRotation(-Math.PI / 2);
    posar(u, 'cuspir');
    await tween(scene, { targets: p, y: y - 24, duration: 150, ease: 'Quad.easeIn' });
    p.destroy();
  } else { posar(u, 'bater'); if (desce) await espera(scene, desce); }
  u.arma = u.base = null;
  tocar(scene, 'marreta', 0.9);
  scene.cameras.main.shake(200, 0.008);
  if (magma) efeito(scene, 'mage', x, y - 20, 1.1); else respingar(scene, 'gosma-azul', x, y + 6, 0.62);
  await aoAcertar(alvo);
  posar(u);
  await pular(scene, u, x0, y0);
  u.spr.setDepth(y0);
}

// `aparado`: perguntado quando a boca fecha; se sim, ele volta de barriga vazia.
export async function engolir(scene, u, alvo, aoAcertar, aparado) {
  const x0 = u.spr.x, y0 = u.spr.y;
  await pular(scene, u, alvo.spr.x + u.alt * 0.75, alvo.spr.y + 6, 130, 460);
  pararRespiro(u);
  posar(u, 'boca');
  await tween(scene, { targets: u.spr, scaleX: u.esc * 1.35, scaleY: u.esc * 1.35, duration: 220, ease: 'Back.easeOut' });
  if (await aparado()) {
    murchar(scene, u);
    await pular(scene, u, x0, y0);
    u.spr.setDepth(y0);
    return;
  }
  tocar(scene, 'engolir', 0.8);
  await tween(scene, { targets: alvo.spr, x: u.spr.x - 14, y: u.spr.y - 14, scaleX: alvo.esc * 0.5, scaleY: alvo.esc * 0.5, duration: 200, ease: 'Quad.easeIn' });
  u.base = 'cheio';
  posar(u);
  await aoAcertar(alvo);
  // o herói aparece encolhido dentro da barriga
  const seguir = () => alvo.spr.setPosition(u.spr.x - u.alt * 0.12, u.spr.y - u.alt * 0.12).setDepth(u.spr.depth + 0.1);
  if (alvo.vivo) alvo.spr.setAlpha(0.5);
  seguir();
  scene.events.on('update', seguir);
  scene.events.once('shutdown', () => scene.events.off('update', seguir));
  u.largar = () => { scene.events.off('update', seguir); u.largar = null; };
  await pular(scene, u, x0, y0, 90, 460);
  u.spr.setDepth(y0);
}
export async function digerir(scene, u, alvo, aoAcertar) {
  pararRespiro(u);
  tocar(scene, 'engolir', 0.5);
  await tween(scene, { targets: u.spr, scaleX: u.esc * 0.88, scaleY: u.esc * 1.12, duration: 150, yoyo: true, repeat: 1 });
  await aoAcertar(alvo);
  murchar(scene, u);
}
// Cospe o herói de volta para o lugar dele.
export async function devolver(scene, u, alvo) {
  u.largar?.();
  u.base = null;
  tocar(scene, 'cuspe', 0.7);
  if (u.vivo) posar(u, 'boca');
  respingar(scene, 'gosma-azul', u.spr.x - u.alt * 0.3, u.spr.y + 4, 0.55);
  alvo.spr.setDepth(alvo.casa.y).setAlpha(alvo.vivo ? 1 : 0.45);
  await tween(scene, { targets: alvo.spr, x: alvo.casa.x, y: alvo.casa.y, scaleX: alvo.esc, scaleY: alvo.esc, duration: 320, ease: 'Quad.easeOut' });
  if (u.vivo) posar(u);
}

// O Verde some dentro do Azul, que cresce. `cresce`: quanto a altura aumenta.
export async function fundir(scene, fica, some, cresce) {
  pararRespiro(some); pararRespiro(fica);
  tocar(scene, 'engolir', 0.8);
  const redemoinho = novo(scene, 'fusao', fica.spr.x, fica.spr.y - fica.alt / 2, 0.5);
  scene.tweens.add({ targets: redemoinho, scale: 1.25, duration: 500, ease: 'Quad.easeOut' });
  redemoinho.once('animationcomplete', () => redemoinho.destroy());
  await tween(scene, { targets: some.spr, x: fica.spr.x, y: fica.spr.y, scaleX: some.esc * 0.6, scaleY: some.esc * 1.2, duration: 420, ease: 'Quad.easeIn' });
  some.spr.setVisible(false);
  tocar(scene, 'poca', 0.8);
  scene.cameras.main.shake(180, 0.005);
  fica.esc *= cresce; fica.alt *= cresce;
  fica.spr.setTint(0x9dffd6);
  await tween(scene, { targets: fica.spr, scaleX: fica.esc, scaleY: fica.esc, duration: 380, ease: 'Back.easeOut' });
  respirar(scene, fica);
}

// ---- golpes do Slime Vermelho, na luta do chefe ----
// Punho de magma: corre por toda a faixa. `a` e `b` são as pontas dela.
export async function punho(scene, u, a, b) {
  virar(u, b.x);
  await encher(scene, u, 'armar', 300);
  tocar(scene, 'marreta', 0.9);
  const { macico } = INIMIGOS[u.tex];
  const p = novo(scene, fogoDe(u.tex).punho ?? 'punho', a.x, a.y, 0.95, true).setRotation(Math.atan2(b.y - a.y, b.x - a.x) - Math.PI).setFlipY(b.x > a.x);
  posar(u, macico ? 'bater' : 'cuspir');
  await tween(scene, { targets: p, x: b.x, y: b.y, duration: 380, ease: 'Quad.easeIn' });
  p.destroy();
  scene.cameras.main.shake(220, 0.008);
  efeito(scene, macico ? 'dwarf' : 'mage', b.x, b.y, 1.4);
  murchar(scene, u);
}
// Enche a boca de fogo e solta; `atirar` desenha a bola.
export async function soprar(scene, u, x, atirar) {
  virar(u, x);
  await encher(scene, u, 'encher', 320);
  posar(u, 'cuspir');
  await atirar();
  murchar(scene, u);
}
// Chuva de brasas (ou de pedras): ergue os braços e cada casa marcada recebe a sua.
export async function chover(scene, u, pontos) {
  const { brasa } = fogoDe(u.tex);
  u.base = null;
  await encher(scene, u, INIMIGOS[u.tex].macico ? 'armar' : INIMIGOS[u.tex].corpo ? 'erguer' : 'bracos', 300);
  await Promise.all(pontos.map(async ({ x, y }, i) => {
    await espera(scene, i * 45);
    const b = scene.add.sprite(x + 60, y - 420, `fx-${brasa}-1`).setOrigin(...ORIGEM[brasa]).setScale(brasa === 'pedra' || brasa === 'lasca' ? 0.7 : 0.55).setDepth(8450).setAngle(8);
    await tween(scene, { targets: b, x, y: y + 14, duration: 420, ease: 'Quad.easeIn' });
    b.setAngle(0).setTexture(`fx-${brasa}-3`).setScale(0.7);
    scene.time.delayedCall(170, () => { b.setTexture(`fx-${brasa}-4`); scene.tweens.add({ targets: b, alpha: 0, delay: 250, duration: 350, onComplete: () => b.destroy() }); });
  }));
  murchar(scene, u);
}

// ---- golpes dos goblins ----
// Corre até ficar colado no alvo, faz `no` e volta para onde estava.
async function investir(scene, u, alvo, no, longe = 92) {
  const x0 = u.spr.x, y0 = u.spr.y, lado = alvo.spr.x > x0 ? -1 : 1; // de que lado do alvo ele para
  pararRespiro(u);
  virar(u, alvo.spr.x);
  u.spr.setDepth(alvo.spr.y + 1);
  await tween(scene, { targets: u.spr, x: alvo.spr.x + lado * longe, y: alvo.spr.y + 1, duration: 300, ease: 'Sine.easeInOut' });
  await no(lado);
  posar(u);
  virar(u, x0);
  await tween(scene, { targets: u.spr, x: x0, y: y0, duration: 300, ease: 'Sine.easeInOut' });
  u.spr.setFlipX(false).setDepth(y0);
  if (u.vivo && !u.respiro) respirar(scene, u);
}
// Uma estocada: arma, avança e corta. `antes`: quanto fica armando.
async function estocar(scene, u, alvo, aoAcertar, lado, antes = 180) {
  const x = u.spr.x;
  posar(u, scene.textures.exists(`${u.tex}-armar`) ? 'armar' : 'agachar');
  await espera(scene, antes);
  posar(u, 'bater');
  await tween(scene, { targets: u.spr, x: x - lado * 30, duration: 90, ease: 'Quad.easeIn' });
  tocar(scene, 'adaga');
  const p = peito(alvo);
  efeito(scene, 'warrior', p.x, p.y, 0.65);
  return { golpe: aoAcertar(alvo), x };
}
export async function facada(scene, u, alvo, aoAcertar, longe) {
  await investir(scene, u, alvo, async (lado) => { await (await estocar(scene, u, alvo, aoAcertar, lado)).golpe; await espera(scene, 100); }, longe);
}
export async function duplo(scene, u, alvo, aoAcertar, longe) {
  await investir(scene, u, alvo, async (lado) => {
    const um = await estocar(scene, u, alvo, aoAcertar, lado);
    await espera(scene, 130);
    u.spr.x = um.x;
    const dois = await estocar(scene, u, alvo, aoAcertar, lado, 110);
    await Promise.all([um.golpe, dois.golpe]);
  }, longe);
}
// Salto: numa vez agacha (`u.base` guarda a pose e `u.arma` avisa a luta, como no martelo), na outra cai no alvo.
export async function agachar(scene, u) {
  pararRespiro(u);
  u.arma = true; u.base = 'agachar';
  posar(u);
  tocar(scene, 'gosma', 0.25);
  await tween(scene, { targets: u.spr, scaleY: u.esc * 0.9, duration: 160, yoyo: true, hold: 160 });
  if (u.vivo) respirar(scene, u);
}
export async function saltar(scene, u, alvo, aoAcertar) {
  const x0 = u.spr.x, y0 = u.spr.y, { x, y } = alvo.spr;
  pararRespiro(u);
  posar(u, 'agachar');
  virar(u, x);
  await espera(scene, 160);
  posar(u, 'salto');
  u.arma = u.base = null;
  await pular(scene, u, x + (x0 > x ? 70 : -70), y + 1, 170, 420);
  posar(u, 'bater');
  tocar(scene, 'marreta', 0.8);
  scene.cameras.main.shake(200, 0.008);
  efeito(scene, 'dwarf', x, y, 0.8);
  await aoAcertar(alvo);
  await espera(scene, 100);
  posar(u);
  virar(u, x0);
  await pular(scene, u, x0, y0);
  u.spr.setFlipX(false).setDepth(y0);
}
// Moedas voando de um para o outro, e a conta em cima de quem perdeu ou recebeu (o contador não aparece na luta).
export function moedas(scene, de, para, n, sinal) {
  tocar(scene, 'item', 0.5);
  const a = peito(de), b = peito(para), quem = sinal < 0 ? de : para;
  for (let i = 0; i < n; i++) {
    const m = scene.add.image(a.x, a.y, 'icone-moeda').setDisplaySize(30, 30).setDepth(8900);
    scene.tweens.add({ targets: m, x: b.x, y: b.y, delay: i * 70, duration: 420, ease: 'Sine.easeIn', onComplete: () => m.destroy() });
  }
  const x = quem.spr.x + 46, y = quem.spr.y - quem.alt - 26;
  numero(scene, x, y, `${sinal < 0 ? '-' : '+'}${n}`, false, false, '#f2c46b');
  const ic = scene.add.image(x + 46, y, 'icone-moeda').setDisplaySize(34, 34).setDepth(9000);
  scene.tweens.add({ targets: ic, y: y - 70, alpha: 0, duration: 900, ease: 'Cubic.easeOut', onComplete: () => ic.destroy() });
}

// ---- golpes do Goblin Mago ----
// Ergue o cajado e segura até soltar (`u.base`).
export async function erguerCajado(scene, u) {
  tocar(scene, 'fogo', 0.35);
  u.base = 'erguer';
  pararRespiro(u);
  posar(u);
  await tween(scene, { targets: u.spr, scaleY: u.esc * 1.08, duration: 160, yoyo: true });
  if (u.vivo) respirar(scene, u);
}
// Solta o fogo em cada ponto de `pontos`; `k`: tamanho da bola.
export async function atirarFogo(scene, u, pontos, k = 1.4) {
  virar(u, pontos[0].x);
  posar(u, 'atirar');
  tocar(scene, 'fogo', 0.7);
  const x = u.spr.x + (u.spr.flipX ? 1 : -1) * u.alt * 0.25, y = u.spr.y - u.alt * 0.65;
  const { bola, estouro } = fogoDe(u.tex);
  await Promise.all(pontos.map(async (p, i) => {
    if (i) await espera(scene, i * 40);
    await projetil(scene, bola, x, y, p.x, p.y, k);
    efeito(scene, estouro, p.x, p.y, pontos.length > 1 ? 0.8 : k);
  }));
  u.base = null;
  if (u.vivo) posar(u);
  u.spr.setFlipX(false);
}

// ---- golpes dos esqueletos ----
// Espadada é a mesma estocada da facada (turnos.js usa `facada`). Montante: chega, ergue a espada com as duas mãos e desce.
async function talhar(scene, u, lado, antes, alvos, aoAcertar) {
  posar(u, 'armar');
  await espera(scene, antes);
  posar(u, 'bater');
  await tween(scene, { targets: u.spr, x: u.spr.x - lado * 30, duration: 90, ease: 'Quad.easeIn' });
  somDoGolpe(scene, u, 'espada', 0.9);
  scene.cameras.main.shake(180, 0.006);
  for (const a of alvos) { const p = peito(a); efeito(scene, 'warrior', p.x, p.y, 1); if (ESTOUROS[u.tex]) efeito(scene, ESTOUROS[u.tex], p.x, p.y, 0.8); }
  await Promise.all(alvos.map(aoAcertar));
  await espera(scene, 140);
}
export async function montante(scene, u, alvo, aoAcertar, longe) {
  u.arma = u.base = null;
  await investir(scene, u, alvo, (lado) => talhar(scene, u, lado, 240, [alvo], aoAcertar), longe);
}
// Varrida: um golpe só, que pega o mirado e o `outro` de uma vez.
export async function varrida(scene, u, alvo, outro, aoAcertar) {
  await investir(scene, u, alvo, (lado) => talhar(scene, u, lado, 200, outro ? [alvo, outro] : [alvo], aoAcertar));
}
export async function erguerEscudo(scene, u) {
  tocar(scene, 'marreta', 0.35);
  pararRespiro(u);
  await tween(scene, { targets: u.spr, scaleX: u.esc * 1.1, scaleY: u.esc * 0.94, duration: 180, yoyo: true, hold: 160 });
  if (u.vivo) respirar(scene, u);
}
// ---- golpes dos orcs e dos golens ----
export async function machadada(scene, u, alvo, aoAcertar) {
  await investir(scene, u, alvo, (lado) => talhar(scene, u, lado, 190, [alvo], aoAcertar), 108);
}
// Dois machados: dois cortes seguidos, na mesma investida.
export async function machados(scene, u, alvo, aoAcertar) {
  await investir(scene, u, alvo, async (lado) => {
    const x = u.spr.x;
    await talhar(scene, u, lado, 180, [alvo], aoAcertar);
    u.spr.x = x;
    await talhar(scene, u, lado, 110, [alvo], aoAcertar);
  }, 108);
}
// O punho desce: chão tremendo e a poeira do golpe em cada um.
async function esmurrar(scene, u, lado, antes, alvos, aoAcertar) {
  posar(u, 'armar');
  await espera(scene, antes);
  posar(u, 'bater');
  await tween(scene, { targets: u.spr, x: u.spr.x - lado * 30, duration: 90, ease: 'Quad.easeIn' });
  tocar(scene, 'marreta', 0.9);
  scene.cameras.main.shake(220, 0.009);
  for (const a of alvos) efeito(scene, 'dwarf', a.spr.x, a.spr.y, 0.8);
  await Promise.all(alvos.map(aoAcertar));
  await espera(scene, 140);
}
export async function socar(scene, u, alvo, aoAcertar) {
  u.arma = u.base = null;
  await investir(scene, u, alvo, (lado) => esmurrar(scene, u, lado, 240, [alvo], aoAcertar), 115);
}
export async function tremer(scene, u, alvo, outro, aoAcertar) {
  await investir(scene, u, alvo, (lado) => esmurrar(scene, u, lado, 210, outro ? [alvo, outro] : [alvo], aoAcertar), 115);
}
// ---- Cipó: raízes pintadas que rasgam o chão, sobem em volta do herói e se fecham na cintura ----
const RAIZ_DO = { 'moss-golem': 'musgo', 'golem-cinzas': 'cinzas' };
// Altura da garra e largura da fenda em relação à altura do herói; `lado` e `chao` dizem onde a base fica, a partir dos pés dele; `atraso`, quantos ms depois da batida ela desponta.
const GARRAS = [{ peca: 'grossa', alto: 1.15, lado: -0.4, chao: 0.08, frente: -0.4, atraso: 0, giro: 9 }, { peca: 'media', alto: 0.82, lado: 0.45, chao: 0.12, frente: 0.4, atraso: 30, giro: -10 }];
// O anel: `cintura` é a altura dele, medida pelo desenho do herói; as larguras são em troncos (com os braços), 1,1 deixa 5% de folga de cada lado.
// `achatado` amassa a oval para ela não subir até o peito; `frente` é a altura da imagem onde passa o arco da frente e `corte`, onde o de trás vira o da frente.
const LACO = { cintura: 0.47, aberto: 1.9, frouxo: 1.4, fechado: 1.1, achatado: 0.68, frente: 0.8, corte: 0.45 };
const NUCLEO = { musgo: 0.93, cinzas: 0.99 }; // quanto da largura da imagem é trança: o resto são folhas soltas
const TORRAO = { musgo: [0xf6dfaa, 0xbf8b50, 0x6a4526], cinzas: [0xc9bcae, 0x7e736d, 0x3b3537] }; // face clara, média e de sombra
const TELA_PEQUENA = 1000, ENGROSSA = 1.15; // no celular a trança fina some: fica um pouco mais grossa
const ESPERA_APERTO = 100, APERTO = 180; // o laço só entra depois do clarão branco do dano
const FENDA = { largo: 1.42, aLargo: 1.22, borda: [0.5, 0.57, 0.66, 0.6, 0.72, 0.67, 0.73, 0.61, 0.65, 0.52] }; // `borda`: o contorno de cima das pedras da frente, da esquerda para a direita
const SUBIDA = 350; // ms da batida até a garra chegar ao alto: passa do acerto
const vaivem = (t) => (1 - Math.cos(Math.PI * t)) / 2; // sai e chega devagar
const trecho = (k, de, ate) => Phaser.Math.Clamp((k - de) / (ate - de), 0, 1);
// As pedras da frente da fenda, recortadas uma vez da própria imagem, com o alto irregular: escondem a base das raízes.
function pedrasDaFrente(scene, golem) {
  const chave = `fx-raiz-${golem}-borda`;
  if (scene.textures.exists(chave)) return chave;
  const chao = scene.textures.get(`fx-raiz-${golem}-chao`).getSourceImage(), { width: w, height: h } = chao;
  const tela = scene.textures.createCanvas(chave, w, h), c = tela.getContext();
  c.beginPath();
  FENDA.borda.forEach((alto, i) => c.lineTo((w * i) / (FENDA.borda.length - 1), h * alto));
  c.lineTo(w, h); c.lineTo(0, h); c.clip();
  c.drawImage(chao, 0, 0);
  tela.refresh();
  return chave;
}
// Lê no desenho do herói: a altura do corpo (sem arma nem lanterna), a largura do tronco com os braços na altura do laço e o meio do tronco e dos pés.
const corpos = new Map();
export const esquecerCorpos = () => corpos.clear(); // na abertura da luta: trocar de roupa redesenha a mesma textura
export function medirCorpo(spr) {
  const f = spr.frame, chave = `${f.texture.key}/${f.name}`;
  if (!corpos.has(chave)) {
    const w = f.realWidth, h = f.realHeight, tela = document.createElement('canvas');
    tela.width = w; tela.height = h;
    const c = tela.getContext('2d', { willReadFrequently: true });
    c.drawImage(f.source.image, f.cutX, f.cutY, f.cutWidth, f.cutHeight, f.x, f.y, f.cutWidth, f.cutHeight);
    const d = c.getImageData(0, 0, w, h).data, cheio = (x, y) => d[(y * w + x) * 4 + 3] > 60;
    let topo = 0;
    achar: for (; topo < h - 1; topo++) for (let x = Math.round(w * 0.4); x < w * 0.6; x++) if (cheio(x, topo)) break achar;
    const alto = h - topo, linha = (k) => Phaser.Math.Clamp(Math.round(h - alto * k), 0, h - 1);
    // coluna de corpo é a cheia na maior parte da faixa da cintura ao peito: lâmina, cabo e arco cruzam só um pedaço dela
    const de = linha(LACO.cintura + 0.14), ate = linha(LACO.cintura - 0.05);
    const tronco = Array.from({ length: w }, (_, x) => { let n = 0; for (let y = de; y < ate; y++) n += cheio(x, y); return n > (ate - de) * 0.55; });
    const folga = Math.round(alto * 0.02);
    let melhor = [w * 0.35, w * 0.65], nota = 0;
    for (let x = 0; x < w; x++) {
      if (!tronco[x]) continue;
      let fim = x;
      for (let i = x + 1; i < w && i - fim <= folga + 1; i++) if (tronco[i]) fim = i;
      const vale = fim - x - Math.abs((x + fim) / 2 - w / 2); // o maior trecho perto do meio é o corpo, e não a haste do cajado
      if (vale > nota) { nota = vale; melhor = [x, fim + 1]; }
      x = fim;
    }
    let e = melhor[1], dir = melhor[0];
    for (let y = linha(0.07); y < h; y++) for (let x = Math.floor(melhor[0]); x < melhor[1]; x++) if (cheio(x, y)) { e = Math.min(e, x); dir = Math.max(dir, x + 1); }
    corpos.set(chave, { alto, largo: Phaser.Math.Clamp(melhor[1] - melhor[0], alto * 0.3, alto * 0.62), tronco: (melhor[0] + melhor[1]) / 2, pes: dir > e ? (e + dir) / 2 : w / 2 });
  }
  const m = corpos.get(chave), lado = spr.flipX ? -1 : 1, meio = (x) => lado * (x - f.realWidth / 2) * spr.scaleX;
  return { alto: m.alto * spr.scaleY, largo: m.largo * spr.scaleX, tronco: meio(m.tronco), pes: meio(m.pes) };
}
function raizes(scene, golem, alvo) {
  const { x, y, depth } = alvo.spr, alt = alvo.alt, nome = (peca) => `fx-raiz-${golem}-${peca}`, pecas = [], corpo = medirCorpo(alvo.spr);
  const por = (chave, px, py, prof, ox = 0.5, oy = 1) => { const i = scene.add.image(px, py, chave).setOrigin(ox, oy).setDepth(prof).setVisible(false); pecas.push(i); return i; };
  const borda0 = () => scene.cameras.main.worldView.x + 4; // nada de raiz cortada na beirada esquerda, onde ficam os heróis
  // a fenda no chão, por baixo de todo mundo, e a borda da frente dela, por cima da base das raízes
  const pes = x + corpo.pes, fenda = por(nome('chao'), pes, y - alt * 0.03, 2, 0.5, 0.5), borda = por(pedrasDaFrente(scene, golem), pes, fenda.y, depth + 0.6, 0.5, 0.5);
  const esc = (alt * FENDA.largo) / fenda.width;
  const meiaFenda = () => Math.min((fenda.width * esc * FENDA.aLargo) / 2, pes - borda0()); // sempre no meio dos pés: na beirada, encolhe
  const abrir = (k, treme = 0) => { // cresce do centro para as bordas, mais na largura do que na altura
    if (!fenda.active) return;
    const meia = meiaFenda();
    for (const i of [fenda, borda]) i.setScale((meia * 2 / i.width) * (0.25 + 0.75 * k), esc * (0.55 + 0.45 * k)).setX(pes + treme).setVisible(k > 0);
  };
  // sobe de dentro do chão: a imagem desce e só aparece o que já passou da linha do chão
  const erguer = (i, gy, e, k) => {
    const sobe = Math.min(k, 1);
    i.setVisible(sobe > 0.01).setScale(e, e * Math.max(1, k)).setY(gy + i.height * e * (1 - sobe)).setCrop(0, 0, i.width, i.height * sobe);
  };
  const garras = GARRAS.map((g) => ({ ...g, img: por(nome(g.peca), pes + alt * g.lado, y, depth + g.frente), gy: y + alt * g.chao, h: 0 }));
  // onde há pouco espaço até a beirada, a garra chega mais perto do herói e, se ainda não couber, encolhe
  const caber = () => {
    for (const g of garras) {
      g.esc = (alt * g.alto) / g.img.height;
      let meia = (g.img.width * g.esc) / 2;
      g.x = pes + Math.sign(g.lado) * Math.min(alt * Math.abs(g.lado), meiaFenda() * 0.8); // acompanha a fenda
      if (g.lado < 0 && g.x - meia < borda0()) {
        g.x = Math.min(pes - alt * 0.18, borda0() + meia);
        if (g.x - meia < borda0()) { g.esc *= (g.x - borda0()) / meia; meia = g.x - borda0(); }
      }
    }
  };
  const laco = [0, 1].map((frente) => por(nome('laco'), x, y, depth + (frente ? 0.5 : -0.5), 0.5, LACO.frente));
  const cintura = y - corpo.alto * LACO.cintura;
  const volta = { y, largo: LACO.aberto, alfa: 0 }; // `largo`: em larguras do corpo
  let aperto = 0, balanco = 0, preso = false; // `aperto`: quanto as garras se inclinam para dentro
  let morto = false, visto = 1; // `visto`: some o anel de quem saiu do lugar antes de as raízes descerem
  const desenhar = () => {
    if (morto) return;
    for (const g of garras) {
      erguer(g.img, g.gy, g.esc, g.h);
      g.img.setX(g.x).setAngle(g.giro * aperto + balanco * Math.sign(g.giro));
    }
    const grossa = scene.scale.displaySize.width < TELA_PEQUENA ? ENGROSSA : 1;
    laco.forEach((i, frente) => {
      const meio = x + corpo.tronco + balanco * 0.5, e = Math.min((corpo.largo * volta.largo) / (i.width * NUCLEO[golem]), ((meio - borda0()) * 2) / i.width), corte = i.height * LACO.corte; // aberto, também não passa da beirada
      i.setVisible(volta.alfa * visto > 0).setAlpha(volta.alfa * visto).setScale(e, e * LACO.achatado * grossa).setPosition(meio, volta.y)
        .setCrop(0, frente ? corte : 0, i.width, frente ? i.height - corte : corte);
    });
  };
  // o herói sente o aperto: o corpo afina um instante
  let tranco = null;
  const sentir = () => {
    if (alvo.vivo) tranco = scene.tweens.add({ targets: alvo.spr, scaleX: alvo.esc * 0.92, scaleY: alvo.esc * 1.025, delay: APERTO * 0.55, duration: 70, yoyo: true });
  };
  // torrões, lascas e folhas (Musgo) ou faíscas (Cinzas) jogados da fenda
  const voar = (n, alturaDe, forca) => {
    const g = scene.add.graphics().setDepth(depth + 0.7), cinzas = golem === 'cinzas', ms = 520;
    pecas.push(g);
    const lascas = Array.from({ length: n }, (_, i) => {
      const leve = i % 3 === 0, lado = i % 2 ? 1 : -1;
      return { bicos: Array.from({ length: 6 }, () => 0.6 + Math.random() * 0.8), x: x + lado * alt * (0.08 + Math.random() * 0.45), y: y - alturaDe, vx: lado * (30 + Math.random() * 190) * forca, vy: -(140 + Math.random() * 260) * forca, leve, giro: Math.random() * 6,
        r: 3.2 + Math.random() * 3, cor: (cinzas ? [0xff8a2a, 0xffc94d] : [0x9fd23f, 0x6aa32c])[i % 2] };
    });
    contar(scene, ms, (k) => {
      if (!g.active) return;
      const s = (k * ms) / 1000;
      g.clear();
      for (const p of lascas) {
        const px = p.x + p.vx * s, py = p.y + p.vy * s + (p.leve ? 250 : 520) * s * s, a = p.giro + s * 9, c = Math.cos(a) * p.r, d = Math.sin(a) * p.r, larga = cinzas ? 0.28 : 0.5;
        const some = 1 - k * k;
        if (p.leve) { // folha ou faísca: um losango comprido
          const forma = [{ x: px - c * 1.3, y: py - d * 1.3 }, { x: px + d * larga, y: py - c * larga }, { x: px + c * 1.3, y: py + d * 1.3 }, { x: px - d * larga, y: py + c * larga }];
          if (!cinzas) g.lineStyle(2, 0x17110d, some).strokePoints(forma, true);
          g.fillStyle(p.cor, some).fillPoints(forma, true);
          continue;
        }
        // torrão: seis bicos tortos e três faces, a clara virada para cima e a de sombra para baixo
        const bicos = p.bicos.map((r, i) => ({ x: px + Math.cos(a + i * 1.047) * p.r * r, y: py + Math.sin(a + i * 1.047) * p.r * r }));
        const miolo = { x: px - p.r * 0.15, y: py - p.r * 0.2 };
        const faces = [0, 2, 4].map((i) => [miolo, bicos[i], bicos[i + 1], bicos[(i + 2) % 6]]).sort((m, n) => m[2].x + m[2].y * 2 - (n[2].x + n[2].y * 2));
        faces.forEach((face, i) => g.fillStyle(TORRAO[golem][i], some).fillPoints(face, true));
        g.lineStyle(2, 0x17110d, some).strokePoints(bicos, true);
      }
    }).then(() => g.destroy());
  };
  // a volta corre sozinha, com a luta andando: se o herói sair do lugar, o anel não fica no ar
  let aviso = null;
  const vigiar = () => {
    if (aviso || !alvo.spr.active || Math.abs(alvo.spr.x - x) + Math.abs(alvo.spr.y - y) < 4) return;
    aviso = contar(scene, 90, (k) => { visto = 1 - k; desenhar(); });
  };
  const sumir = () => {
    if (morto) return;
    morto = true;
    scene.events.off('postupdate', vigiar).off('shutdown', sumir);
    if (tranco?.isPlaying() && alvo.spr.active) { tranco.remove(); alvo.spr.setScale(alvo.esc); }
    pecas.forEach((p) => p.destroy());
    if (alvo.raizes === sumir) alvo.raizes = null;
  };
  alvo.raizes?.(); // outro Cipó no mesmo herói: as raízes de antes saem na hora
  alvo.raizes = sumir;
  scene.events.once('shutdown', sumir); // a luta acabou no meio
  return {
    sumir,
    soltar: () => { if (!morto) scene.events.on('postupdate', vigiar); },
    // o chão treme e começa a rachar, antes da batida
    rachar: (ms) => contar(scene, ms, (k) => abrir(trecho(k, 0.45, 1) * 0.3, Math.sin(k * 60) * 2.5 * k)),
    // as pontas despontam e as garras sobem sem arranque, com um repique pequeno no fim
    romper: () => {
      caber();
      voar(18, 0, 1);
      return contar(scene, SUBIDA, (k) => {
        abrir(0.3 + 0.7 * trecho(k, 0, 0.3));
        for (const g of garras) {
          const t = trecho(k * SUBIDA, g.atraso, SUBIDA);
          g.h = vaivem(t) + 0.05 * Math.sin(Math.PI * trecho(t, 0.72, 1));
        }
        desenhar();
      });
    },
    // passado o clarão do dano, o anel aparece largo, sobe até a cintura e aperta até encostar, com um repique; as garras se inclinam para dentro
    prender: async () => {
      await contar(scene, ESPERA_APERTO, () => {});
      preso = true;
      sentir();
      await contar(scene, APERTO, (k) => {
        const e = k > 0.25 ? Phaser.Math.Easing.Back.Out(trecho(k, 0.25, 1), 1.9) : 0;
        volta.alfa = Math.min(1, k * 5);
        volta.y = Phaser.Math.Linear(y - corpo.alto * 0.25, cintura, Phaser.Math.Easing.Cubic.Out(trecho(k, 0, 0.45)));
        volta.largo = Phaser.Math.Linear(LACO.aberto, LACO.fechado, e); aperto = e; desenhar();
      });
      await contar(scene, 170, (k) => { balanco = Math.sin(k * Math.PI * 3) * 2.2 * (1 - k); desenhar(); });
    },
    // o anel afrouxa primeiro e escorrega para o chão; as garras descem juntas, sem degrau
    recolher: async () => {
      const de = garras.map((g) => g.h), largo = volta.largo, inclinado = aperto;
      await contar(scene, 320, (k) => {
        const solta = vaivem(trecho(k, 0, 0.35));
        aperto = inclinado * (1 - solta);
        if (preso) {
          volta.largo = Phaser.Math.Linear(largo, LACO.frouxo, solta);
          volta.y = Phaser.Math.Linear(cintura, y - corpo.alto * 0.05, vaivem(trecho(k, 0.2, 0.85)));
          volta.alfa = 1 - trecho(k, 0.55, 0.85);
        }
        garras.forEach((g, i) => { g.h = de[i] * (1 - vaivem(k)); });
        desenhar();
      });
      await contar(scene, 130, (k) => { if (!morto) for (const i of [fenda, borda]) i.setAlpha(1 - k); });
    },
  };
}
// O golem bate no chão e as raízes saem debaixo do herói. `escapa`: o golpe errou ou foi aparado, e o laço não fecha.
// As raízes descem sozinhas, depois que o golem já voltou ao parado: a luta não espera por elas, e o revide do aparo sai na hora.
export async function enredar(scene, u, alvo, aoAcertar, escapa = async () => false) {
  pararRespiro(u);
  posar(u, 'armar');
  const r = raizes(scene, RAIZ_DO[u.tex] ?? 'musgo', alvo);
  r.rachar(250);
  await espera(scene, 260);
  posar(u, 'bater');
  tocar(scene, 'chicote', 0.7);
  scene.cameras.main.shake(160, 0.005);
  const subida = r.romper(); // segue depois do acerto: o dano não espera as garras chegarem ao alto
  await espera(scene, 260);
  const solto = (await escapa()) || alvo.defendendo;
  (solto ? subida : Promise.all([subida, r.prender()])).then(r.recolher).then(r.sumir);
  await aoAcertar(alvo);
  if (!solto) await espera(scene, 160);
  r.soltar();
  posar(u);
  if (u.vivo) respirar(scene, u);
}
// Um anel que cresce a partir de `u`, da cor `cor`.
function anel(scene, u, cor, atraso = 0) {
  const g = scene.add.graphics({ x: u.spr.x, y: u.spr.y - u.alt * 0.55 }).setDepth(8450).lineStyle(7, cor, 1).strokeCircle(0, 0, 40).setVisible(false);
  scene.tweens.add({ targets: g, scale: 3.2, alpha: 0, delay: atraso, duration: 420, onStart: () => g.setVisible(true), onComplete: () => g.destroy() });
}
export async function gritar(scene, u, [cor, clara] = [0xff6a3d, 0xffc05a]) {
  const proprio = temFolha(u.spr, u.tex, 'grito'); // sem a folha, a pose de armar faz as vezes, com o corpo inchando
  pararRespiro(u);
  posar(u, proprio ? 'grito' : 'armar');
  somDoGolpe(scene, u, 'derrota', 0.3);
  scene.cameras.main.shake(260, 0.004);
  anel(scene, u, cor); anel(scene, u, clara, 160);
  if (proprio) await espera(scene, TOTAL.grito);
  else await tween(scene, { targets: u.spr, scaleX: u.esc * 1.12, scaleY: u.esc * 1.1, duration: 200, yoyo: true, hold: 220 });
  posar(u);
  if (u.vivo) respirar(scene, u);
}
// ---- golpes dos monstros da Montanha, da Cidade Arcana e do Vulcão ----
// A Explosão: sem sair do lugar, o fogo estoura em todos os heróis de uma vez.
export async function explodir(scene, u, alvos, aoAcertar) {
  u.arma = u.base = null;
  pararRespiro(u);
  posar(u, 'armar');
  await tween(scene, { targets: u.spr, scaleX: u.esc * 1.14, scaleY: u.esc * 1.12, duration: 380, ease: 'Quad.easeIn' });
  posar(u, 'bater');
  somDoGolpe(scene, u, 'explosao', 0.9);
  scene.cameras.main.shake(300, 0.01);
  u.spr.setScale(u.esc);
  anel(scene, u, 0xff6a3d); anel(scene, u, 0xffc05a, 120);
  await espera(scene, 110);
  for (const a of alvos) { const p = peito(a); efeito(scene, 'mage', p.x, p.y, 1.3); }
  await Promise.all(alvos.map(aoAcertar));
  await espera(scene, 200);
  posar(u);
  if (u.vivo) respirar(scene, u);
}
// Sumir na sombra: o corpo quase some e volta, com um anel roxo.
export async function sumirNaSombra(scene, u) {
  pararRespiro(u);
  posar(u, 'armar');
  somDoGolpe(scene, u, 'erra', 0.5);
  anel(scene, u, 0x8a4fd0);
  await tween(scene, { targets: u.spr, alpha: 0.2, duration: 260, yoyo: true, hold: 200 });
  posar(u);
  if (u.vivo) respirar(scene, u);
}
// A alma que sai do herói e vai para o Espectro, com o MP perdido na cor do MP.
export function soltarAlma(scene, u, h, mp) {
  numero(scene, h.spr.x + 44, h.spr.y - h.alt + 24, `-${mp}`, false, false, '#7fc4ff');
  projetil(scene, 'bola-azul', h.spr.x, h.spr.y - h.alt * 0.55, u.spr.x - u.alt * 0.2, u.spr.y - u.alt * 0.6, 0.8);
}
export async function brotar(scene, u) {
  pararRespiro(u);
  posar(u, 'armar');
  tocar(scene, 'poca', 0.6);
  anel(scene, u, 0x8ee07a);
  await tween(scene, { targets: u.spr, scaleY: u.esc * 1.08, duration: 220, yoyo: true, hold: 160 });
  posar(u);
  if (u.vivo) respirar(scene, u);
}
// Os ossos se juntam: sai da pose caída e cresce do chão.
export async function erguerDoChao(scene, u) {
  tocar(scene, 'poca', 0.6);
  await tween(scene, { targets: u.spr, scaleY: u.esc * 1.25, duration: 180, yoyo: true, repeat: 1 });
  u.base = null;
  posar(u);
  u.spr.setScale(u.esc, u.esc * 0.3).setAlpha(1);
  await tween(scene, { targets: u.spr, scaleY: u.esc, duration: 320, ease: 'Back.easeOut' });
  respirar(scene, u);
}
// Chefe de duas mãos: o giro em volta dele, a investida até o fim da faixa e o grito que chama a guarda.
export async function girar(scene, u) {
  u.base = null;
  posar(u, 'armar');
  await espera(scene, 200);
  posar(u, 'bater');
  tocar(scene, 'espada', 1);
  const g = scene.add.graphics({ x: u.spr.x, y: u.spr.y - u.alt * 0.2 }).setDepth(8450).setScale(1, 0.55);
  for (const [r, w, a] of [[150, 16, 0.85], [120, 8, 0.5]]) g.lineStyle(w, 0xe8f0ff, a).beginPath().arc(0, 0, r, 0, Math.PI * 1.7).strokePath();
  scene.tweens.add({ targets: g, angle: 360, alpha: 0, scaleX: 1.35, scaleY: 0.75, duration: 420, onComplete: () => g.destroy() });
  for (const lado of [true, false, true]) { u.spr.setFlipX(lado); await espera(scene, 90); }
  u.spr.setFlipX(false);
  posar(u);
}
// Pisão do Golem de Ferro: sobe, cai com o peso todo e levanta poeira dos dois lados.
export async function pisar(scene, u) {
  const y = u.spr.y;
  u.base = null;
  pararRespiro(u);
  posar(u, 'armar');
  await tween(scene, { targets: u.spr, y: y - 54, duration: 240, ease: 'Quad.easeOut' });
  await tween(scene, { targets: u.spr, y, duration: 110, ease: 'Quad.easeIn' });
  posar(u, 'bater');
  tocar(scene, 'marreta', 1);
  scene.cameras.main.shake(320, 0.012);
  const g = scene.add.graphics({ x: u.spr.x, y: y - 6 }).setDepth(8450).setScale(1, 0.5).lineStyle(14, 0xcbb894, 0.85).strokeCircle(0, 0, 70);
  scene.tweens.add({ targets: g, alpha: 0, scaleX: 2.6, scaleY: 1.3, duration: 420, onComplete: () => g.destroy() });
  for (const dx of [-130, -70, 70, 130]) efeito(scene, 'dwarf', u.spr.x + dx, y, 0.7);
  await espera(scene, 260);
  posar(u);
  if (u.vivo) respirar(scene, u);
}
export async function correr(scene, u, x, y) {
  u.base = null;
  pararRespiro(u);
  virar(u, x);
  posar(u, 'bater');
  tocar(scene, 'espada', 0.8);
  u.spr.setDepth(Math.max(y, u.spr.y) + 1);
  await tween(scene, { targets: u.spr, x, y, duration: 340, ease: 'Quad.easeIn' });
  scene.cameras.main.shake(200, 0.008);
  efeito(scene, 'dwarf', x, y, 0.9);
  await espera(scene, 140);
  u.spr.setFlipX(false).setDepth(y);
  posar(u);
  if (u.vivo) respirar(scene, u);
}
export async function convocar(scene, u) {
  u.base = 'armar';
  pararRespiro(u);
  posar(u);
  tocar(scene, 'marreta', 0.6);
  scene.cameras.main.shake(260, 0.004);
  await tween(scene, { targets: u.spr, scaleY: u.esc * 1.08, duration: 180, yoyo: true });
  if (u.vivo) respirar(scene, u);
}
