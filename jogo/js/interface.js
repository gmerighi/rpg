// Textos, botões, painéis e troca de cena.
import { L, A, COR, BARRA } from './cores.js';
import { chapa } from './chapas.js';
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

export function painel(scene, x, y, w, h, alfa = 1) {
  return scene.add.image(x, y, chapa(scene, w, h, 'painel')).setAlpha(alfa);
}

const TOQUE = 84; // altura mínima da área de toque: no iPhone deitado a tela encolhe para menos da metade
// `principal`: a ação esperada, em brasa; `perigo`: a que apaga algo. Só um principal por escolha.
export function botao(scene, x, y, w, h, rotulo, cb, opc = {}) {
  let tipo = opc.perigo ? 'perigo' : opc.principal ? 'principal' : 'comum';
  const ct = scene.add.container(x, y).setDepth(opc.prof ?? 7000);
  const f = scene.add.image(0, 0, chapa(scene, w, h, tipo)), t = texto(scene, 0, -1, rotulo, opc.tam ?? 28);
  ct.add([f, t]);
  ct.ligado = true;
  let apertado = false;
  const estado = (e) => {
    f.setTexture(chapa(scene, w, h, ct.ligado ? tipo + e : 'desligado'));
    for (const o of ct.list.slice(1)) o.y = e === '-baixo' ? 1 : -1; // o rótulo desce com a chapa
  };
  const alto = Math.max(TOQUE, f.height);
  f.setInteractive({ hitArea: new Phaser.Geom.Rectangle(0, (f.height - alto) / 2, f.width, alto), hitAreaCallback: Phaser.Geom.Rectangle.Contains, useHandCursor: true });
  f.on('pointerover', (p) => { if (!p.wasTouch) estado('-sobre'); });
  f.on('pointerdown', (p, lx, ly, ev) => { ev.stopPropagation(); if (ct.ligado) { apertado = true; estado('-baixo'); } });
  f.on('pointerout', () => { apertado = false; estado(''); });
  f.on('pointerup', (p, lx, ly, ev) => { ev.stopPropagation(); estado(''); if (apertado && ct.ligado) { tocar(scene, 'toque', 0.35); cb(); } apertado = false; });
  ct.ligar = (v) => { if (ct.ligado !== v) { ct.ligado = v; estado(''); for (const o of ct.list.slice(1)) o.setAlpha(v ? 1 : 0.45); } return ct; };
  ct.rotular = (s) => { t.setText(s); return ct; };
  ct.marcar = (v) => { tipo = v ? 'principal' : 'comum'; estado(''); return ct; }; // botão que fica ligado
  return ct;
}

// O que se faz antes de abrir uma cena (a conta pede a luta ao servidor, em conta.js): devolve a promessa dos dados dela, ou nada.
export const antes = {};
export function trocarCena(scene, nome, dados = {}) { // sem dados vai um objeto vazio: o Phaser reaproveitaria os da visita anterior
  if (scene.saindo) return;
  scene.saindo = true;
  scene.input.enabled = false;
  scene.cameras.main.fadeOut(300, 10, 7, 8);
  scene.cameras.main.once('camerafadeoutcomplete', () => {
    const preparo = antes[nome]?.(dados);
    if (preparo) preparo.then((d) => scene.scene.start(nome, d)); else scene.scene.start(nome, dados);
  });
}
export function entrar(scene) {
  scene.saindo = false;
  scene.input.enabled = true;
  scene.cameras.main.fadeIn(350, 10, 7, 8);
}

// Abre a conversa por cima da cena atual; resolve quando a última fala termina. `chave`: de CONVERSAS, ou as próprias falas.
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

export function barra(g, x, y, w, h, frac, tipo) {
  const [corpo, brilho] = BARRA[tipo], c = Math.max(0, w * Math.min(1, frac));
  g.fillStyle(COR.noite, 0.9).fillRect(x - 3, y - 3, w + 6, h + 6);
  g.fillStyle(0x3a2226, 1).fillRect(x, y, w, h);
  g.fillStyle(corpo, 1).fillRect(x, y, c, h).fillStyle(brilho, 0.75).fillRect(x, y, c, Math.max(2, h * 0.3));
  if (h >= 14) g.lineStyle(2, COR.ouroN, 0.75).strokeRect(x - 3, y - 3, w + 6, h + 6);
}
export const barraVida = (g, x, y, w, h, frac, heroi) => barra(g, x, y, w, h, frac, heroi ? 'heroi' : 'inimigo');
export const barraMp = (g, x, y, w, h, frac) => barra(g, x, y, w, h, frac, 'mp');

export const espera = (scene, ms) => new Promise((r) => { scene.time.delayedCall(ms, r); });
export const tween = (scene, cfg) => new Promise((r) => { scene.tweens.add({ ...cfg, onComplete: r }); });
