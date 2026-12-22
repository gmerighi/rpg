// Textos, botões, painéis e troca de cena.
import { L, A, COR } from './cores.js';
import { tocar } from './som.js';

const TITULO = '"Marcellus SC", Copperplate, "Palatino Linotype", serif';
const TEXTO = '"Alegreya Sans", "Gill Sans", "Trebuchet MS", sans-serif';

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

export const espera = (scene, ms) => new Promise((r) => { scene.time.delayedCall(ms, r); });
export const tween = (scene, cfg) => new Promise((r) => { scene.tweens.add({ ...cfg, onComplete: r }); });
