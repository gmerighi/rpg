// Carga das artes, animações, textos, botões e golpes. Os golpes vieram do protótipo Phaser.
import { CLASSES, HEROIS, INIMIGOS } from './dados.js';
import { L, A, COR } from './cores.js';
import { carregarSons, tocar } from './som.js';

export { L, A, COR };
const TITULO = '"Marcellus SC", Copperplate, "Palatino Linotype", serif';
const TEXTO = '"Alegreya Sans", "Gill Sans", "Trebuchet MS", sans-serif';

const POSES = { idle: 2, walk: 3, defend: 2 };
// Alturas do corpo em px do arquivo, para igualar o tamanho entre as folhas de pose e de golpe
const CORPO_IDLE = { warrior: 265, mage: 266, rogue: 255, dwarf: 225 };
const CORPO_GOLPE = { warrior: 492, mage: 559, rogue: 512, dwarf: 453 };
// De onde sai o tiro no quadro 5 do golpe: x a partir do centro, y a partir dos pés (px do arquivo já reduzido)
const SAIDA = { mage: { x: 107, y: 195 }, rogue: { x: 85, y: 181 } };
const EFEITO_DE = {
  warrior: { nome: 'corte', escala: 0.9 }, mage: { nome: 'explosao-fogo', escala: 1 },
  rogue: { nome: 'faisca-flecha', escala: 0.7 }, dwarf: { nome: 'impacto-chao', escala: 0.9, chao: true },
};
// Escalas para um herói de 122 px; o projétil acompanha a altura de quem atira. A flecha tem 58% da altura do Ladino, como na arte.
const PROJETEIS = { flecha: { escala: 0.27, vel: 1.3 }, 'bola-de-fogo': { escala: 0.34, vel: 0.8 } };
const PROJETIL_DE = { mage: 'bola-de-fogo', rogue: 'flecha' };
export const aDistancia = (cls) => !!PROJETIL_DE[cls];

export class Carga extends Phaser.Scene {
  constructor() { super('Carga'); }
  preload() {
    const barra = this.add.rectangle(L / 2 - 200, A / 2, 1, 8, COR.brasa).setOrigin(0, 0.5);
    this.load.on('progress', (p) => { barra.width = 400 * p; });
    carregarSons(this);
    this.load.json('mapa', 'dados/mapa.json');
    this.load.setPath('img/');
    const img = (k) => this.load.image(k, `${k}.webp`);
    ['batalha-1', 'lugar-2', 'lugar-3', 'lugar-4', 'cidade-3', 'cidade-4', 'cidade-6', 'arma-warrior-5', 'arma-mage-5', 'arma-rogue-5', 'arma-dwarf-5', 'mapa', ...Object.keys(INIMIGOS)].forEach(img);
    for (let i = 0; i < 4; i++) img(`lugar-mapa-${i}`);
    for (const r of ['ruinas', 'mina', 'montanha', 'arcana', 'vulcao']) img(`cidade-mapa-${r}`);
    for (const c of CLASSES) {
      img(`retrato-${c}`); img(`arma-${c}-1`);
      for (const [p, n] of Object.entries(POSES)) for (let i = 1; i <= n; i++) img(`${c}-${p}-${i}`);
      for (let i = 1; i <= 6; i++) img(`${c}-golpe-${i}`);
    }
    for (const e of Object.values(EFEITO_DE)) for (let i = 1; i <= 5; i++) img(`fx-${e.nome}-${i}`);
    for (const p of Object.keys(PROJETEIS)) for (let i = 1; i <= 4; i++) img(`fx-${p}-${i}`);
  }
  create() {
    const quadros = (k, n) => Array.from({ length: n }, (_, i) => ({ key: `${k}-${i + 1}` }));
    const taxa = { idle: 3, walk: 9, defend: 4 };
    for (const c of CLASSES) for (const [p, n] of Object.entries(POSES)) {
      this.anims.create({ key: `${c}-${p}`, frames: quadros(`${c}-${p}`, n), frameRate: taxa[p], repeat: p === 'idle' || p === 'walk' ? -1 : 0 });
    }
    for (const e of Object.values(EFEITO_DE)) this.anims.create({ key: `fx-${e.nome}`, frames: quadros(`fx-${e.nome}`, 5), frameRate: 16 });
    for (const p of Object.keys(PROJETEIS)) this.anims.create({ key: `fx-${p}`, frames: quadros(`fx-${p}`, 4), frameRate: 14, repeat: -1 });
    // o texto do jogo é desenhado uma vez: a fonte precisa ter chegado antes. Sem internet, segue com a do aparelho.
    const fontes = Promise.all(['24px "Marcellus SC"', '24px "Alegreya Sans"'].map((f) => document.fonts.load(f, 'Açã'))).catch(() => {});
    Promise.race([fontes, new Promise((ok) => { setTimeout(ok, 3000); })]).then(() => this.scene.start('Titulo'));
  }
}

// ---- tela ----
// No celular, tela cheia e deitada. Precisa vir de um toque; onde não existe (iPhone), o jogo segue normal.
export function telaCheia() {
  if (!matchMedia('(pointer: coarse)').matches || document.fullscreenElement) return;
  document.documentElement.requestFullscreen?.().then(() => screen.orientation?.lock?.('landscape')).catch(() => {});
}

export function texto(scene, x, y, str, tam = 26, extra = {}) {
  const { titulo, ...resto } = extra;
  return scene.add.text(x, y, str, {
    fontFamily: titulo ? TITULO : TEXTO, fontSize: `${tam}px`, color: COR.osso, stroke: '#0a0708', strokeThickness: Math.max(3, Math.round(tam / 8)), ...resto,
  }).setOrigin(0.5);
}

export function fundo(scene, chave, tom = 0xffffff) {
  return scene.add.image(L / 2, A / 2, chave).setDisplaySize(L, A).setTint(tom).setDepth(-10);
}

export function painel(scene, x, y, w, h, alfa = 0.88) {
  return scene.add.rectangle(x, y, w, h, COR.carvao, alfa).setStrokeStyle(2, COR.ouroN, 0.7);
}

export function botao(scene, x, y, w, h, rotulo, cb, opc = {}) {
  const cor = opc.principal ? 0xc4541a : 0x33232a;
  const ct = scene.add.container(x, y).setDepth(opc.prof ?? 7000);
  const f = scene.add.rectangle(0, 0, w, h, cor).setStrokeStyle(2, COR.ouroN, 0.8);
  ct.add([f, texto(scene, 0, 0, rotulo, opc.tam ?? 28)]);
  ct.ligado = true;
  let apertado = false;
  f.setInteractive({ useHandCursor: true });
  f.on('pointerdown', (p, lx, ly, ev) => { ev.stopPropagation(); if (ct.ligado) { apertado = true; f.setFillStyle(COR.brasa); } });
  f.on('pointerout', () => { apertado = false; f.setFillStyle(cor); });
  f.on('pointerup', (p, lx, ly, ev) => { ev.stopPropagation(); f.setFillStyle(cor); if (apertado && ct.ligado) { tocar(scene, 'toque', 0.35); cb(); } apertado = false; });
  ct.ligar = (v) => { ct.ligado = v; ct.setAlpha(v ? 1 : 0.4); return ct; };
  ct.rotular = (t) => { ct.list[1].setText(t); return ct; };
  return ct;
}

export function trocarCena(scene, nome, dados = {}) { // sem dados vai um objeto vazio: o Phaser reaproveitaria os da visita anterior
  if (scene.saindo) return;
  scene.saindo = true;
  scene.input.enabled = false;
  scene.cameras.main.fadeOut(300, 10, 7, 8);
  scene.cameras.main.once('camerafadeoutcomplete', () => scene.scene.start(nome, dados));
}
export function entrar(scene) {
  scene.saindo = false;
  scene.input.enabled = true;
  scene.cameras.main.fadeIn(350, 10, 7, 8);
}

// Abre a conversa por cima da cena atual; resolve quando a última fala termina.
export function conversar(scene, chave) {
  scene.input.enabled = false;
  return new Promise((ok) => {
    scene.scene.launch('Dialogo', { chave, fim: () => {
      // o toque ou a tecla que fechou a última fala ainda está em curso: sem a pausa, ele reabria a conversa
      scene.time.delayedCall(220, () => { scene.input.enabled = true; ok(); });
    } });
    scene.scene.bringToTop('Dialogo');
  });
}

export function barraVida(g, x, y, w, h, frac, heroi) {
  g.fillStyle(0x000000, 0.75).fillRect(x - 2, y - 2, w + 4, h + 4);
  g.fillStyle(0x4a1d1d, 1).fillRect(x, y, w, h);
  g.fillStyle(heroi ? 0x57c25a : 0xe0503c, 1).fillRect(x, y, Math.max(0, w * frac), h);
}

// ---- animação ----
export const espera = (scene, ms) => new Promise((r) => { scene.time.delayedCall(ms, r); });
export const tween = (scene, cfg) => new Promise((r) => { scene.tweens.add({ ...cfg, onComplete: r }); });

// Unidade de luta: sprite e atributos. `alt` é a altura na tela.
export function criarHeroi(scene, cls, x, y, alt = 120) {
  const spr = scene.add.sprite(x, y, `${cls}-idle-1`).setOrigin(0.5, 1).play(`${cls}-idle`).setDepth(y);
  const esc = alt / spr.height;
  spr.setScale(esc);
  return { cls, heroi: true, vivo: true, nome: HEROIS[cls].nome, spr, alt, esc };
}
export function criarInimigo(scene, tex, x, y, alt = INIMIGOS[tex].alt) {
  const spr = scene.add.sprite(x, y, tex).setOrigin(0.5, 1).setDepth(y);
  const esc = alt / spr.height;
  spr.setScale(esc);
  const u = { tex, heroi: false, vivo: true, nome: INIMIGOS[tex].nome, spr, alt, esc };
  respirar(scene, u);
  return u;
}

// Slimes ainda não têm folha de ações: o corpo estica e achata por código.
function respirar(scene, u) {
  u.respiro = scene.tweens.add({ targets: u.spr, scaleX: u.esc * 1.05, scaleY: u.esc * 0.94, duration: 620 + Math.random() * 160, yoyo: true, repeat: -1, ease: 'Sine.easeInOut' });
}
function pararRespiro(u) { u.respiro?.remove(); u.respiro = null; u.spr.setScale(u.esc); }

// Pula até (x, y) achatando na saída e na chegada.
export async function pular(scene, u, x, y, altura = 90, ms = 420, mudo = false) {
  pararRespiro(u);
  const s = u.spr, x0 = s.x, y0 = s.y;
  await tween(scene, { targets: s, scaleX: u.esc * 1.2, scaleY: u.esc * 0.72, duration: 150, ease: 'Quad.easeOut' });
  if (!mudo) tocar(scene, 'pulo', u.alt > 120 ? 0.6 : 0.35);
  s.setScale(u.esc * 0.88, u.esc * 1.16).setDepth(Math.max(y0, y) + 1);
  await new Promise((r) => {
    scene.tweens.addCounter({
      from: 0, to: 1, duration: ms, onComplete: r,
      onUpdate: (t) => { const k = t.getValue(); s.setPosition(x0 + (x - x0) * k, y0 + (y - y0) * k - Math.sin(k * Math.PI) * altura); },
    });
  });
  s.setPosition(x, y).setScale(u.esc * 1.22, u.esc * 0.74);
  scene.tweens.add({ targets: s, scaleX: u.esc, scaleY: u.esc, duration: 180, ease: 'Back.easeOut', onComplete: () => { if (u.vivo && !u.respiro) respirar(scene, u); } });
}

export function numero(scene, x, y, valor, heroi, critico) {
  const t = texto(scene, x, y, String(valor), critico ? 64 : 38, { color: heroi ? '#ff8a70' : critico ? '#ff9a3c' : COR.ouro }).setDepth(9000);
  scene.tweens.add({ targets: t, y: y - 70, alpha: 0, duration: 900, ease: 'Cubic.easeOut', onComplete: () => t.destroy() });
}

// Tira vida, mostra o número, a reação e a queda.
export async function ferir(scene, u, dano, critico = false) {
  if (!u.vivo) return;
  if (u.defendendo) dano = Math.max(1, Math.round(dano / 2));
  u.vida = Math.max(0, u.vida - dano);
  numero(scene, u.spr.x, u.spr.y - u.alt - 10, dano, u.heroi, critico);
  tocar(scene, u.heroi ? 'tapa' : u.vida > 0 ? 'gosma' : 'poca');
  u.spr.setTintMode(Phaser.TintModes.FILL).setTint(0xffffff);
  scene.time.delayedCall(100, () => { u.spr.clearTint(); u.spr.setTintMode(Phaser.TintModes.MULTIPLY); if (u.heroi && (!u.vivo || u.agiu)) u.spr.setTint(u.vivo ? 0x8a8a9a : 0x666666); });
  if (u.vida <= 0) {
    u.vivo = false;
    if (u.heroi) { u.spr.stop(); u.spr.setAlpha(0.45); } else {
      pararRespiro(u);
      scene.tweens.add({ targets: u.spr, alpha: 0, scaleY: u.esc * 0.12, scaleX: u.esc * 1.4, duration: 480, ease: 'Quad.easeIn' });
    }
  } else {
    // treme pela origem, e não pelo x, para não brigar com quem estiver em movimento
    scene.tweens.add({ targets: u.spr, originX: 0.44, duration: 45, yoyo: true, repeat: 2, onComplete: () => u.spr.setOrigin(0.5, 1) });
  }
  await espera(scene, 380);
}

export function efeito(scene, cls, x, y, k = 1) {
  const cfg = EFEITO_DE[cls];
  const e = scene.add.sprite(x, y, `fx-${cfg.nome}-1`).setScale(cfg.escala * k).setDepth(8500).play(`fx-${cfg.nome}`);
  e.once('animationcomplete', () => e.destroy());
}
export async function projetil(scene, nome, x0, y0, x1, y1, k = 1) {
  const cfg = PROJETEIS[nome];
  const p = scene.add.sprite(x0, y0, `fx-${nome}-1`).setScale(cfg.escala * k).setDepth(8400).play(`fx-${nome}`);
  p.setRotation(Math.atan2(y1 - y0, x1 - x0));
  await tween(scene, { targets: p, x: x1, y: y1, duration: Math.max(140, Math.hypot(x1 - x0, y1 - y0) / cfg.vel) });
  p.destroy();
}

// Bote de adaga do Ladino: a pose agachada, com as duas lâminas, avança e corta duas vezes; o dano entra no segundo corte.
export async function adagar(scene, u, alvo, aoAcertar, avanco) {
  const { spr } = u, x0 = spr.x, y0 = spr.y, lado = spr.flipX ? -1 : 1;
  const x = alvo.spr.x, y = alvo.spr.y - alvo.alt / 2;
  spr.stop().setTexture('rogue-defend-1').setScale(u.esc);
  await tween(scene, { targets: spr, x: x0 - lado * 14, angle: -9 * lado, duration: 150, ease: 'Quad.easeOut' });
  await tween(scene, { targets: spr, x: x0 + avanco.dx, y: y0 + avanco.dy, angle: 13 * lado, duration: 90, ease: 'Quad.easeIn' });
  tocar(scene, 'adaga');
  efeito(scene, 'warrior', x, y, 0.6);
  await espera(scene, 110);
  spr.setTexture('rogue-defend-2');
  await tween(scene, { targets: spr, angle: -7 * lado, duration: 70 });
  tocar(scene, 'adaga');
  efeito(scene, 'warrior', x + 12 * lado, y - 10, 0.75);
  await aoAcertar(alvo);
  await tween(scene, { targets: spr, x: x0, y: y0, angle: 0, duration: 130 });
  if (u.vivo) spr.play('rogue-idle');
}

// Golpe do herói nos quadros 1 a 6. Mago e Ladino atiram de onde estão; `avanco` faz o corpo a corpo dar o bote.
export async function golpear(scene, u, alvos, aoAcertar, avanco = null) {
  const { spr, cls } = u;
  const esc = u.esc * CORPO_IDLE[cls] / CORPO_GOLPE[cls];
  const x0 = spr.x, y0 = spr.y, lado = spr.flipX ? -1 : 1;
  const q = (n) => spr.setTexture(`${cls}-golpe-${n}`);
  spr.stop(); spr.setScale(esc);
  q(1); await espera(scene, 100);
  q(2); await espera(scene, 110);
  q(3); await espera(scene, 130);
  q(4);
  if (avanco) await tween(scene, { targets: spr, x: x0 + avanco.dx, y: y0 + avanco.dy, duration: 90, ease: 'Quad.easeIn' });
  else await espera(scene, 90);
  q(5);
  if (PROJETIL_DE[cls] || cls === 'warrior') tocar(scene, { mage: 'fogo', rogue: 'flecha', warrior: 'espada' }[cls]);
  const golpes = alvos.map(async (a) => {
    const x = a.spr.x, y = a.spr.y - a.alt / 2;
    if (PROJETIL_DE[cls]) await projetil(scene, PROJETIL_DE[cls], spr.x + lado * SAIDA[cls].x * esc, spr.y - SAIDA[cls].y * esc, x, y, u.alt / 122);
    efeito(scene, cls, x, EFEITO_DE[cls].chao ? a.spr.y : y);
    if (cls === 'mage' || cls === 'dwarf') tocar(scene, cls === 'mage' ? 'explosao' : 'martelo');
    await aoAcertar(a);
  });
  await espera(scene, 130);
  q(6);
  await Promise.all(golpes);
  if (avanco) await tween(scene, { targets: spr, x: x0, y: y0, duration: 120 });
  await espera(scene, 80);
  if (u.vivo) spr.setScale(u.esc).play(`${cls}-idle`);
}
