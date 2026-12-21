// Peças compartilhadas pelas quatro prévias: carga de sprites, animações, botões, controles de toque.
export const BASE = '../../sprites/';
export const CLASSES = ['warrior', 'mage', 'rogue', 'dwarf'];
export const NOMES = { warrior: 'Guerreiro', mage: 'Mago', rogue: 'Ladino', dwarf: 'Anão' };
export const POSES = { idle: 2, walk: 3, attack: 3, defend: 2 };
export const INIMIGOS = ['green-slime', 'blue-slime', 'goblin-scout', 'goblin-mage', 'hopper-goblin',
  'skeleton-warrior', 'skeleton-mage', 'orc-warrior'];
export const NOMES_INIMIGO = {
  'green-slime': 'Slime', 'blue-slime': 'Slime azul', 'goblin-scout': 'Goblin', 'goblin-mage': 'Goblin mago',
  'hopper-goblin': 'Goblin saltador', 'skeleton-warrior': 'Esqueleto', 'skeleton-mage': 'Esqueleto mago',
  'orc-warrior': 'Orc',
};

// ---- golpes, ações de inimigo, efeitos e projéteis ----
// Alturas do corpo (px do arquivo, da cabeça aos pés) para igualar o tamanho visual entre as telas de pose e de golpe.
export const CORPO_IDLE = { warrior: 265, mage: 266, rogue: 255, dwarf: 225 };
export const CORPO_GOLPE = { warrior: 492, mage: 559, rogue: 512, dwarf: 453 };
export const ACOES_INIMIGO = { 'goblin-scout': 320, 'orc-warrior': 381, 'skeleton-warrior': 401 }; // altura do corpo no quadro "parado"
const IDX_ACAO = { parado: 1, dano: 2, preparo: 3, golpe: 4, derrotado: 5 };
export const EFEITOS = ['corte', 'explosao-fogo', 'faisca-flecha', 'impacto-chao'];
// Efeito de impacto por classe. `chao`: aparece nos pés do alvo e não no centro do corpo.
export const EFEITO_DE = {
  warrior: { nome: 'corte', escala: 0.4 }, mage: { nome: 'explosao-fogo', escala: 0.45 },
  rogue: { nome: 'faisca-flecha', escala: 0.32 }, dwarf: { nome: 'impacto-chao', escala: 0.42, chao: true },
};
// Projéteis dos ataques à distância (4 quadros em loop, arte virada para a direita) — único lugar para trocar
// arte, tamanho e velocidade. Arquivos: sprites/projeteis/<nome>-1..4.png
//  escala; velocidade (px/ms); girar: aponta o projétil para o alvo (rotacaoBase em rad compensa a arte)
export const PROJETEIS = {
  flecha: { escala: 0.2, velocidade: 1.3, girar: true, rotacaoBase: 0 },
  'bola-de-fogo': { escala: 0.15, velocidade: 0.8, girar: true, rotacaoBase: 0 },
  gelo: { escala: 0.14, velocidade: 0.8, girar: true, rotacaoBase: 0 },
  veneno: { escala: 0.14, velocidade: 0.8, girar: true, rotacaoBase: 0 },
};
// Qual projétil cada atacante usa (classe de herói ou textura de inimigo)
export const PROJETIL_DE = { mage: 'bola-de-fogo', rogue: 'flecha', 'goblin-mage': 'veneno', 'skeleton-mage': 'gelo' };
// Ponto de disparo no quadro 5 do golpe do herói, em px do arquivo: x a partir do centro, y a partir dos pés
const SAIDA_GOLPE = { mage: { x: 215, y: 390 }, rogue: { x: 170, y: 362 } };
export const isTouch = ('ontouchstart' in window) || navigator.maxTouchPoints > 0;

export class Boot extends Phaser.Scene {
  constructor() { super('Boot'); }
  preload() {
    const barra = this.add.rectangle(640, 360, 4, 16, 0xffffff).setOrigin(0, 0.5);
    barra.x = 640 - 200;
    this.load.on('progress', (p) => { barra.width = 400 * p; });
    for (const c of CLASSES) {
      for (const [pose, n] of Object.entries(POSES)) {
        for (let i = 1; i <= n; i++) this.load.image(`${c}-${pose}-${i}`, `${BASE}poses/${c}-${pose}-${i}.png`);
      }
    }
    for (const e of INIMIGOS) this.load.image(e, `${BASE}inimigos/${e}.png`);
    for (const c of CLASSES) for (let i = 1; i <= 6; i++) this.load.image(`${c}-golpe-${i}`, `${BASE}golpes/${c}-golpe-${i}.png`);
    for (const e of Object.keys(ACOES_INIMIGO)) {
      for (let i = 1; i <= 5; i++) this.load.image(`${e}-acao-${i}`, `${BASE}inimigos-acoes/${e}-${i}.png`);
    }
    for (const f of EFEITOS) for (let i = 1; i <= 5; i++) this.load.image(`fx-${f}-${i}`, `${BASE}efeitos/${f}-${i}.png`);
    for (const p of Object.keys(PROJETEIS)) for (let i = 1; i <= 4; i++) this.load.image(`proj-${p}-${i}`, `${BASE}projeteis/${p}-${i}.png`);
  }
  create() {
    const taxa = { idle: 3, walk: 9, attack: 14, defend: 4 };
    for (const c of CLASSES) {
      for (const [pose, n] of Object.entries(POSES)) {
        const frames = [];
        for (let i = 1; i <= n; i++) frames.push({ key: `${c}-${pose}-${i}` });
        this.anims.create({
          key: `${c}-${pose}`, frames, frameRate: taxa[pose],
          repeat: (pose === 'attack' || pose === 'defend') ? 0 : -1,
        });
      }
    }
    for (const f of EFEITOS) {
      this.anims.create({ key: `fx-${f}`, frames: [1, 2, 3, 4, 5].map((i) => ({ key: `fx-${f}-${i}` })), frameRate: 16, repeat: 0 });
    }
    for (const p of Object.keys(PROJETEIS)) {
      this.anims.create({ key: `proj-${p}`, frames: [1, 2, 3, 4].map((i) => ({ key: `proj-${p}-${i}` })), frameRate: 14, repeat: -1 });
    }
    this.scene.start('Menu');
  }
}

// Escala para que o herói tenha `alturaAlvo` px de altura na tela.
export function escalaHeroi(scene, classe, alturaAlvo = 100) {
  return alturaAlvo / scene.textures.get(`${classe}-idle-1`).getSourceImage().height;
}
export function escalaInimigo(scene, nome, alturaAlvo) {
  return alturaAlvo / scene.textures.get(nome).getSourceImage().height;
}

// Heróis olham para a direita na arte; inimigos, para a esquerda.
export function virar(spr, dirX, nativoDireita = true) {
  if (dirX === 0) return;
  spr.setFlipX(nativoDireita ? dirX < 0 : dirX > 0);
}

// Pisca branco (usa o modo de tint "fill" do Phaser 4).
export function piscar(scene, spr, ms = 90) {
  if (!spr || !spr.active) return;
  spr.setTintMode(Phaser.TintModes.FILL).setTint(0xffffff);
  scene.time.delayedCall(ms, () => {
    if (!spr.active) return;
    spr.clearTint();
    spr.setTintMode(Phaser.TintModes.MULTIPLY);
  });
}

export function texto(scene, x, y, str, tam = 24, cor = '#ffffff', extra = {}) {
  return scene.add.text(x, y, str, {
    fontFamily: 'system-ui, -apple-system, Segoe UI, sans-serif', fontSize: `${tam}px`, color: cor,
    stroke: '#000000', strokeThickness: Math.max(2, Math.round(tam / 7)), ...extra,
  }).setOrigin(0.5);
}

// Botão retangular (clique ou toque). Devolve um container com .setEnabled(bool).
export function botao(scene, x, y, w, h, rotulo, cb, opc = {}) {
  const cor = opc.cor ?? 0x2d3a63;
  const ct = scene.add.container(x, y);
  const fundo = scene.add.rectangle(0, 0, w, h, cor).setStrokeStyle(3, 0xaab4e8);
  const t = texto(scene, 0, 0, rotulo, opc.tam ?? 28);
  ct.add([fundo, t]);
  ct.setSize(w, h);
  ct.habilitado = true;
  fundo.setInteractive({ useHandCursor: true });
  fundo.on('pointerdown', () => { if (ct.habilitado) fundo.setFillStyle(0x4a5cab); });
  fundo.on('pointerout', () => fundo.setFillStyle(cor));
  fundo.on('pointerup', () => { fundo.setFillStyle(cor); if (ct.habilitado) cb(); });
  ct.setEnabled = (v) => { ct.habilitado = v; ct.setAlpha(v ? 1 : 0.4); };
  ct.rotulo = t;
  return ct;
}

// Botão "Menu" no canto + tecla Esc.
export function botaoMenu(scene, x = 1210, y = 40) {
  const b = botao(scene, x, y, 120, 52, 'Menu', () => scene.scene.start('Menu'), { tam: 24, cor: 0x4a2d3a });
  b.setScrollFactor(0).setDepth(100000);
  b.list.forEach((o) => o.setScrollFactor(0)); // o clique dos filhos segue o fator de rolagem de cada um
  scene.input.keyboard.on('keydown-ESC', () => scene.scene.start('Menu'));
  return b;
}

// Entradas unificadas: teclado + joystick virtual e botões de toque.
// teclas: { nome: ['J','SPACE'] }; botoesToque: [{ nome, rotulo, x, y, r }]
export class Controles {
  constructor(scene, teclas, botoesToque = []) {
    this.scene = scene;
    this.teclas = {};
    this.pend = {}; // toques de teclado curtos demais para aparecer em isDown
    for (const [nome, lista] of Object.entries(teclas)) {
      this.teclas[nome] = lista.map((k) => scene.input.keyboard.addKey(k));
      this.teclas[nome].forEach((t) => t.on('down', () => { this.pend[nome] = true; }));
    }
    this.atual = {}; this.antes = {}; this.apertou = {}; this.soltou = {};
    this.stick = { x: 0, y: 0 };
    this.botoesToque = botoesToque;
    this.ativoToque = isTouch;
    this.toque = {};
    if (this.ativoToque) this._criarToque();
    for (const n of Object.keys(teclas)) { this.atual[n] = false; this.antes[n] = false; }
  }
  _criarToque() {
    const s = this.scene;
    this.cx = 190; this.cy = 540; this.raio = 90;
    const base = s.add.circle(this.cx, this.cy, this.raio, 0xffffff, 0.12).setStrokeStyle(3, 0xffffff, 0.4);
    this.knob = s.add.circle(this.cx, this.cy, 40, 0xffffff, 0.35);
    const objs = [base, this.knob];
    this.vis = [];
    for (const b of this.botoesToque) {
      const c = s.add.circle(b.x, b.y, b.r, 0xffffff, 0.15).setStrokeStyle(3, 0xffffff, 0.5);
      const t = texto(s, b.x, b.y, b.rotulo, 22);
      objs.push(c, t); this.vis.push(c);
    }
    objs.forEach((o) => o.setScrollFactor(0).setDepth(99999));
  }
  _lerToque() {
    this.stick.x = 0; this.stick.y = 0;
    for (const n of Object.keys(this.toque)) this.toque[n] = false;
    let usouStick = false;
    for (const p of this.scene.input.manager.pointers) {
      if (!p.isDown) continue;
      if (p.downX < 560 && p.downY > 200) {
        let dx = p.x - this.cx, dy = p.y - this.cy;
        const d = Math.hypot(dx, dy);
        if (d > this.raio) { dx = dx / d * this.raio; dy = dy / d * this.raio; }
        this.stick.x = dx / this.raio; this.stick.y = dy / this.raio;
        this.knob.setPosition(this.cx + dx, this.cy + dy);
        usouStick = true;
      } else {
        this.botoesToque.forEach((b, i) => {
          if (Math.hypot(p.x - b.x, p.y - b.y) < b.r + 16) { this.toque[b.nome] = true; }
        });
      }
    }
    if (!usouStick) this.knob.setPosition(this.cx, this.cy);
    if (Math.hypot(this.stick.x, this.stick.y) < 0.2) { this.stick.x = 0; this.stick.y = 0; }
    this.botoesToque.forEach((b, i) => this.vis[i].setFillStyle(0xffffff, this.toque[b.nome] ? 0.4 : 0.15));
  }
  update() {
    if (this.ativoToque) this._lerToque();
    for (const nome of Object.keys(this.teclas)) {
      const k = this.teclas[nome].some((t) => t.isDown);
      this.antes[nome] = this.atual[nome];
      this.atual[nome] = k || !!this.toque[nome];
      this.apertou[nome] = (this.atual[nome] && !this.antes[nome]) || !!this.pend[nome];
      this.pend[nome] = false;
      this.soltou[nome] = !this.atual[nome] && this.antes[nome];
    }
    for (const b of this.botoesToque) {
      if (this.teclas[b.nome]) continue;
      this.antes[b.nome] = this.atual[b.nome] || false;
      this.atual[b.nome] = !!this.toque[b.nome];
      this.apertou[b.nome] = this.atual[b.nome] && !this.antes[b.nome];
      this.soltou[b.nome] = !this.atual[b.nome] && this.antes[b.nome];
    }
  }
  // eixo -1..1 combinando teclas esq/dir/cima/baixo e joystick
  eixo() {
    let x = this.stick.x, y = this.stick.y;
    if (this.atual.esq) x -= 1;
    if (this.atual.dir) x += 1;
    if (this.atual.cima) y -= 1;
    if (this.atual.baixo) y += 1;
    const m = Math.hypot(x, y);
    if (m > 1) { x /= m; y /= m; }
    return { x, y };
  }
}

export function aproximar(v, alvo, passo) {
  return v < alvo ? Math.min(v + passo, alvo) : Math.max(v - passo, alvo);
}

export function barraVida(g, x, y, w, h, frac, cor = 0x44dd55) {
  g.fillStyle(0x000000, 0.7).fillRect(x - 1, y - 1, w + 2, h + 2);
  g.fillStyle(0x5a1d1d, 1).fillRect(x, y, w, h);
  g.fillStyle(cor, 1).fillRect(x, y, Math.max(0, w * frac), h);
}

export function numeroDano(scene, x, y, valor, cor = '#ffe14a') {
  const t = texto(scene, x, y, String(valor), 34, cor).setDepth(90000);
  scene.tweens.add({ targets: t, y: y - 70, alpha: 0, duration: 800, ease: 'Cubic.easeOut', onComplete: () => t.destroy() });
  return t;
}

// ---- golpes ----
const espera = (scene, ms) => new Promise((r) => scene.time.delayedCall(ms, r));
const tweenP = (scene, cfg) => new Promise((r) => scene.tweens.add({ ...cfg, onComplete: r }));

// Troca o inimigo para o quadro da ação (só os que têm quadros próprios; os demais ficam como estão).
export function quadroInimigo(scene, u, acao) {
  const corpo = ACOES_INIMIGO[u.tex];
  if (!corpo || !u.spr.active) return;
  u.spr.setTexture(`${u.tex}-acao-${IDX_ACAO[acao]}`).setScale(u.alt / corpo);
}
export const temAcoes = (u) => !u.heroi && !!ACOES_INIMIGO[u.tex];

export function efeito(scene, cls, x, y, flip = false) {
  const cfg = EFEITO_DE[cls];
  const e = scene.add.sprite(x, y, `fx-${cfg.nome}-1`).setScale(cfg.escala).setFlipX(flip).setDepth(8500);
  e.play(`fx-${cfg.nome}`);
  e.once('animationcomplete', () => e.destroy());
  return e;
}

// Dispara o projétil de (x0,y0) a (x1,y1); resolve quando acerta.
export function projetil(scene, nome, x0, y0, x1, y1) {
  const cfg = PROJETEIS[nome];
  const p = scene.add.sprite(x0, y0, `proj-${nome}-1`).setScale(cfg.escala).setDepth(8400);
  p.play(`proj-${nome}`);
  if (cfg.girar) p.setRotation(Math.atan2(y1 - y0, x1 - x0) + cfg.rotacaoBase);
  const dur = Math.max(140, Math.hypot(x1 - x0, y1 - y0) / cfg.velocidade);
  return tweenP(scene, { targets: p, x: x1, y: y1, duration: dur, ease: 'Linear' }).then(() => p.destroy());
}

// Golpe do herói com os quadros 1–6. `alvos`: [{ x, y, pe, alvo }] (centro do corpo e pés);
// `aoAcertar(alvo)` aplica o dano. Mago e ladino disparam o projétil no quadro 5 e ficam onde estão;
// `avanco` {dx, dy} faz o corpo a corpo dar o bote durante o quadro 4.
export async function golpeHeroi(scene, u, alvos, aoAcertar, avanco = null) {
  const spr = u.spr, cls = u.cls;
  const escIdle = escalaHeroi(scene, cls, u.alt);
  const esc = escIdle * CORPO_IDLE[cls] / CORPO_GOLPE[cls];
  const x0 = spr.x, y0 = spr.y;
  const q = (n) => spr.setTexture(`${cls}-golpe-${n}`);
  spr.stop(); spr.setScale(esc);
  q(1); await espera(scene, 100);
  q(2); await espera(scene, 110);
  q(3); await espera(scene, 130);
  q(4);
  if (avanco) await tweenP(scene, { targets: spr, x: x0 + avanco.dx, y: y0 + avanco.dy, duration: 90, ease: 'Quad.easeIn' });
  else await espera(scene, 90);
  q(5);
  const flip = spr.flipX;
  let acertos;
  if (PROJETIL_DE[cls]) {
    const s = SAIDA_GOLPE[cls], ox = spr.x + (flip ? -1 : 1) * s.x * esc, oy = spr.y - s.y * esc;
    acertos = alvos.map((a) => projetil(scene, PROJETIL_DE[cls], ox, oy, a.x, a.y).then(() => {
      efeito(scene, cls, a.x, EFEITO_DE[cls].chao ? a.pe : a.y, flip);
      return aoAcertar(a.alvo);
    }));
    await espera(scene, 120);
  } else {
    acertos = alvos.map((a) => {
      efeito(scene, cls, a.x, EFEITO_DE[cls].chao ? a.pe : a.y, flip);
      return aoAcertar(a.alvo);
    });
    await espera(scene, 130);
  }
  q(6);
  await Promise.all(acertos);
  if (avanco) await tweenP(scene, { targets: spr, x: x0, y: y0, duration: 120 });
  await espera(scene, 80);
  spr.setScale(escIdle).play(`${cls}-idle`);
}
