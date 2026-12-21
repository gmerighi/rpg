import { CLASSES, NOMES, escalaHeroi, escalaInimigo, virar, piscar, texto, botaoMenu, Controles, barraVida, numeroDano } from './common.js';

const MUNDO = { w: 2400, h: 1600 };
const ROCHAS = [
  [700, 500, 120, 90], [1100, 300, 90, 140], [1500, 620, 160, 90], [900, 900, 110, 110], [1300, 1100, 140, 100],
  [1800, 900, 90, 160], [2100, 400, 130, 100], [500, 1200, 150, 90], [1700, 1350, 120, 90], [300, 600, 90, 90],
  [2000, 1150, 100, 100], [1200, 750, 80, 80], [600, 850, 70, 70],
];
// [textura, tipo, x, y, altura, vida]
const INIM = [
  ['green-slime', 'slime', 900, 650, 62, 30], ['blue-slime', 'slime', 1500, 900, 62, 36],
  ['goblin-scout', 'goblin', 1300, 400, 84, 40], ['goblin-scout', 'goblin', 1900, 1200, 84, 40],
  ['skeleton-warrior', 'esqueleto', 1700, 600, 108, 70], ['hopper-goblin', 'goblin', 600, 1350, 84, 44],
];
const CFG = {
  warrior: { melee: true, dano: 14, alcance: 105, kb: 420, cd: 0.32 },
  dwarf: { melee: true, dano: 20, alcance: 95, kb: 560, cd: 0.5 },
  mage: { melee: false, dano: 13, vel: 620, cd: 0.4, cor: 0x59c8ff },
  rogue: { melee: false, dano: 8, vel: 900, cd: 0.22, cor: 0xe8e8e8 },
};

export class Acao extends Phaser.Scene {
  constructor() { super('Acao'); }

  create() {
    this.physics.world.setBounds(0, 0, MUNDO.w, MUNDO.h);
    this.cameras.main.setBounds(0, 0, MUNDO.w, MUNDO.h);
    this.desenharFundo();
    this.walls = this.physics.add.staticGroup();
    for (const [x, y, w, h] of ROCHAS) {
      const r = this.add.rectangle(x, y, w, h, 0x777c88).setStrokeStyle(5, 0x3d4049).setDepth(y + h / 2);
      this.add.rectangle(x, y - h / 2 + 10, w - 12, 12, 0x9aa0ad).setDepth(y + h / 2 + 1);
      this.walls.add(r);
    }
    this.sombraG = this.add.graphics().setDepth(1);
    this.barrasG = this.add.graphics().setDepth(80000);

    this.cls = 'warrior';
    this.criarJogador(300, 800);
    this.inimigos = [];
    this.grupoInim = this.physics.add.group();
    this.projeteis = this.physics.add.group();
    this.spawnInimigos();

    this.physics.add.collider(this.pb, this.walls);
    this.physics.add.collider(this.grupoInim, this.walls);
    this.physics.add.collider(this.grupoInim, this.grupoInim);
    this.physics.add.overlap(this.pb, this.grupoInim, (a, b) => this.contato(a, b));
    this.physics.add.collider(this.projeteis, this.walls, (a, b) => { const p = a.dano !== undefined ? a : b; p.destroy(); });
    this.physics.add.overlap(this.projeteis, this.grupoInim, (a, b) => {
      const p = a.dano !== undefined ? a : b; const e = (a.ent ? a : b).ent;
      if (!p.active || !e || e.morto) return;
      this.ferir(e, p.dano, Math.atan2(p.body.velocity.y, p.body.velocity.x), 300);
      p.destroy();
    });

    this.cameras.main.startFollow(this.pb, true, 0.12, 0.12);
    this.ctl = new Controles(this, {
      esq: ['LEFT', 'A'], dir: ['RIGHT', 'D'], cima: ['UP', 'W'], baixo: ['DOWN', 'S'],
      atq: ['J', 'SPACE'], def: ['K'], dash: ['L', 'SHIFT'], reset: ['R'],
    }, [
      { nome: 'atq', rotulo: 'Atq', x: 1140, y: 570, r: 56 }, { nome: 'def', rotulo: 'Def', x: 990, y: 620, r: 44 },
      { nome: 'dash', rotulo: 'Esq', x: 1150, y: 430, r: 44 }, { nome: 'troca', rotulo: 'Troca', x: 990, y: 480, r: 40 },
    ]);
    ['ONE', 'TWO', 'THREE', 'FOUR'].forEach((k, i) => this.input.keyboard.on(`keydown-${k}`, () => this.aplicarClasse(CLASSES[i])));
    this.hudG = this.add.graphics().setScrollFactor(0).setDepth(99990);
    this.hudTxt = texto(this, 30, 30, '', 22).setOrigin(0, 0.5).setScrollFactor(0).setDepth(99991);
    botaoMenu(this);
    this.frozen = false;
    this.events.once('shutdown', () => { this.anims.resumeAll(); });
  }

  desenharFundo() {
    const g = this.add.graphics().setDepth(-10);
    g.fillStyle(0x34452f, 1).fillRect(0, 0, MUNDO.w, MUNDO.h);
    const rnd = new Phaser.Math.RandomDataGenerator(['rpg']);
    for (let i = 0; i < 260; i++) {
      g.fillStyle(rnd.pick([0x3c4f36, 0x2c3b28, 0x40563a]), 1);
      g.fillCircle(rnd.between(0, MUNDO.w), rnd.between(0, MUNDO.h), rnd.between(30, 90));
    }
    for (let i = 0; i < 400; i++) {
      g.fillStyle(0x587a4a, 1).fillRect(rnd.between(0, MUNDO.w), rnd.between(0, MUNDO.h), 4, 10);
    }
    g.lineStyle(14, 0x1d2819, 1).strokeRect(0, 0, MUNDO.w, MUNDO.h);
  }

  criarJogador(x, y) {
    this.pb = this.add.rectangle(x, y, 44, 30, 0xff00ff, 0).setVisible(false);
    this.physics.add.existing(this.pb);
    this.pb.body.setCollideWorldBounds(true);
    this.pv = this.add.sprite(x, y, 'warrior-idle-1').setOrigin(0.5, 1);
    this.sombraP = true;
    this.hp = 100; this.hpMax = 100;
    this.face = { x: 1, y: 0 };
    this.atacando = false; this.atkT = 0; this.golpeFeito = true; this.cdAtk = 0;
    this.defendendo = false;
    this.dashT = 0; this.cdDash = 0; this.invul = 0; this.stunP = 0; this.morto = false;
    this.aplicarClasse('warrior');
  }

  aplicarClasse(c) {
    this.cls = c;
    this.pv.setScale(escalaHeroi(this, c, 104));
    this.pv.play(`${c}-idle`);
  }

  spawnInimigos() {
    for (const [tex, tipo, x, y, alt, hp] of INIM) {
      const larg = tipo === 'slime' ? 52 : tipo === 'goblin' ? 40 : 50;
      const b = this.add.rectangle(x, y, larg, 28, 0xff0000, 0).setVisible(false);
      this.grupoInim.add(b);
      const v = this.add.sprite(x, y, tex).setOrigin(0.5, 1);
      v.setScale(escalaInimigo(this, tex, alt));
      const e = { b, v, tipo, hp, hpMax: hp, alt, estado: 'espera', t: Math.random() * 0.8, stun: 0, hop: 0, morto: false,
        dano: tipo === 'esqueleto' ? 14 : tipo === 'goblin' ? 9 : 7, escala: v.scale, lunge: 0, cdLunge: 2 };
      b.ent = e;
      b.body.setCollideWorldBounds(true);
      this.inimigos.push(e);
    }
  }

  resetarInimigos() {
    for (const e of this.inimigos) { e.b.destroy(); e.v.destroy(); }
    this.inimigos = [];
    this.spawnInimigos();
    if (this.morto) this.renascer();
  }

  renascer() {
    this.morto = false; this.hp = this.hpMax; this.pb.body.reset(300, 800); this.pv.setAlpha(1); this.invul = 1;
  }

  // ---- combate ----
  congelar(ms = 60) {
    if (this.frozen) return;
    this.frozen = true;
    this.physics.world.pause(); this.anims.pauseAll();
    this.time.delayedCall(ms, () => { this.frozen = false; this.physics.world?.resume(); this.anims.resumeAll(); });
  }

  ferir(e, dano, ang, kb) {
    e.hp -= dano; e.stun = 0.25;
    e.b.body.setVelocity(Math.cos(ang) * kb, Math.sin(ang) * kb);
    piscar(this, e.v, 90);
    numeroDano(this, e.b.x, e.b.y - e.alt, dano);
    this.congelar(60);
    if (e.hp <= 0 && !e.morto) {
      e.morto = true; e.b.body.enable = false;
      this.tweens.add({ targets: e.v, alpha: 0, scaleY: e.escala * 0.2, scaleX: e.escala * 1.3, duration: 260,
        onComplete: () => { e.v.destroy(); e.b.destroy(); } });
    }
  }

  golpe() {
    const c = CFG[this.cls];
    const ang = Math.round(Math.atan2(this.face.y, this.face.x) / (Math.PI / 4)) * (Math.PI / 4);
    const px = this.pb.x, py = this.pb.y;
    if (c.melee) {
      // arco visual
      const g = this.add.graphics().setDepth(79000).setPosition(px, py - 30);
      g.lineStyle(10, 0xffffff, 0.9).beginPath().arc(0, 0, c.alcance, ang - 1, ang + 1).strokePath();
      this.tweens.add({ targets: g, alpha: 0, duration: 150, onComplete: () => g.destroy() });
      for (const e of this.inimigos) {
        if (e.morto) continue;
        const dx = e.b.x - px, dy = e.b.y - py, d = Math.hypot(dx, dy);
        if (d > c.alcance + 24) continue;
        const dif = Math.abs(Phaser.Math.Angle.Wrap(Math.atan2(dy, dx) - ang));
        if (dif < 1.05) this.ferir(e, c.dano, Math.atan2(dy, dx), c.kb);
      }
    } else {
      const p = this.add.circle(px + Math.cos(ang) * 40, py - 30 + Math.sin(ang) * 40, this.cls === 'mage' ? 14 : 8, c.cor);
      p.setStrokeStyle(3, 0xffffff, 0.8).setDepth(79000);
      this.projeteis.add(p);
      p.dano = c.dano;
      p.body.setVelocity(Math.cos(ang) * c.vel, Math.sin(ang) * c.vel);
      this.time.delayedCall(1100, () => { if (p.active) p.destroy(); });
    }
  }

  contato(pb, eb) {
    const e = eb.ent;
    if (!e || e.morto || this.invul > 0 || this.dashT > 0 || this.morto) return;
    const mult = this.defendendo ? 0.3 : 1;
    const dano = Math.max(1, Math.round(e.dano * mult));
    this.hp -= dano; this.invul = 0.8; this.stunP = 0.18;
    const ang = Math.atan2(this.pb.y - e.b.y, this.pb.x - e.b.x);
    this.pb.body.setVelocity(Math.cos(ang) * 420, Math.sin(ang) * 420);
    piscar(this, this.pv, 90);
    numeroDano(this, this.pb.x, this.pb.y - 100, dano, '#ff6a5a');
    this.cameras.main.shake(100, 0.004);
    this.congelar(60);
    if (this.hp <= 0) {
      this.hp = 0; this.morto = true; this.pv.setAlpha(0.4); this.pb.body.setVelocity(0, 0);
      this.time.delayedCall(1200, () => { if (this.morto) this.renascer(); });
    }
  }

  // ---- laço ----
  update(time, delta) {
    if (this.frozen) return;
    const dt = Math.min(delta, 50) / 1000;
    this.ctl.update();
    const c = this.ctl;
    const body = this.pb.body;

    if (c.apertou.troca) this.aplicarClasse(CLASSES[(CLASSES.indexOf(this.cls) + 1) % 4]);
    if (c.apertou.reset) this.resetarInimigos();

    this.invul = Math.max(0, this.invul - dt);
    this.stunP = Math.max(0, this.stunP - dt);
    this.cdAtk = Math.max(0, this.cdAtk - dt);
    this.cdDash = Math.max(0, this.cdDash - dt);

    if (!this.morto) {
      const eixo = c.eixo();
      const temInput = eixo.x !== 0 || eixo.y !== 0;
      if (temInput) { this.face = { x: eixo.x, y: eixo.y }; }
      this.defendendo = c.atual.def && !this.atacando && this.dashT <= 0;

      // esquiva
      if (c.apertou.dash && this.cdDash <= 0 && this.dashT <= 0 && !this.defendendo) {
        const dir = temInput ? eixo : this.face; const m = Math.hypot(dir.x, dir.y) || 1;
        this.dashDir = { x: dir.x / m, y: dir.y / m };
        this.dashT = 0.2; this.cdDash = 0.75; this.invul = Math.max(this.invul, 0.32);
      }
      // ataque
      if (c.apertou.atq && !this.atacando && !this.defendendo && this.cdAtk <= 0 && this.dashT <= 0) {
        this.atacando = true; this.atkT = 0.28; this.golpeFeito = false; this.cdAtk = CFG[this.cls].cd;
        this.pv.play(`${this.cls}-attack`);
        const m = Math.hypot(this.face.x, this.face.y) || 1; this.face = { x: this.face.x / m, y: this.face.y / m };
      }
      if (this.atacando) {
        this.atkT -= dt;
        if (!this.golpeFeito && this.atkT < 0.2) { this.golpeFeito = true; this.golpe(); }
        if (this.atkT <= 0) this.atacando = false;
      }

      // velocidade: aceleração, atrito, e arrancada da esquiva
      if (this.dashT > 0) {
        this.dashT -= dt;
        body.setVelocity(this.dashDir.x * 720, this.dashDir.y * 720);
      } else if (this.stunP <= 0) {
        const vmax = 270 * (this.defendendo ? 0.4 : 1) * (this.atacando ? 0.5 : 1);
        const alvoX = eixo.x * vmax, alvoY = eixo.y * vmax;
        const acel = temInput ? 2000 : 1700;
        const dx = alvoX - body.velocity.x, dy = alvoY - body.velocity.y, d = Math.hypot(dx, dy);
        const passo = acel * dt;
        if (d <= passo) body.setVelocity(alvoX, alvoY);
        else body.setVelocity(body.velocity.x + dx / d * passo, body.velocity.y + dy / d * passo);
      }
    }

    // visual do herói
    const feetY = this.pb.y + 15;
    this.pv.setPosition(this.pb.x, feetY).setDepth(feetY);
    virar(this.pv, this.face.x, true);
    if (!this.atacando) {
      const vel = Math.hypot(body.velocity.x, body.velocity.y);
      const k = this.defendendo ? 'defend' : vel > 40 ? 'walk' : 'idle';
      const chave = `${this.cls}-${k}`;
      if (this.pv.anims.currentAnim?.key !== chave) this.pv.play(chave);
    }
    if (!this.morto) this.pv.setAlpha(this.dashT > 0 ? 0.5 : (this.invul > 0 ? (Math.floor(time / 70) % 2 ? 0.4 : 1) : 1));

    this.atualizarInimigos(dt, time);
    this.desenharUI();
  }

  atualizarInimigos(dt, time) {
    const px = this.pb.x, py = this.pb.y;
    for (const e of this.inimigos) {
      if (e.morto) continue;
      const b = e.b, body = b.body;
      const dx = px - b.x, dy = py - b.y, dist = Math.hypot(dx, dy) || 1;
      let hop = 0, sx = 1, sy = 1;
      if (e.stun > 0) {
        e.stun -= dt; body.setVelocity(body.velocity.x * 0.9, body.velocity.y * 0.9);
      } else if (e.tipo === 'slime') {
        e.t -= dt;
        if (e.estado === 'espera') {
          body.setVelocity(0, 0);
          sy = 1 - 0.18 * Math.sin(Math.min(1, (1 - e.t) ) * Math.PI) * (dist < 700 ? 1 : 0.3);
          if (e.t <= 0 && dist < 700) { e.estado = 'pulo'; e.t = 0.5; e.dir = { x: dx / dist, y: dy / dist }; }
          else if (e.t <= 0) e.t = 0.8;
        } else {
          const f = 1 - e.t / 0.5;
          body.setVelocity(e.dir.x * 300, e.dir.y * 300);
          hop = Math.sin(f * Math.PI) * 46; sy = 1 + 0.2 * Math.sin(f * Math.PI); sx = 1 / sy;
          if (e.t <= 0) { e.estado = 'espera'; e.t = 0.55 + Math.random() * 0.4; body.setVelocity(0, 0); }
        }
      } else if (e.tipo === 'goblin') {
        const v = dist < 650 ? 150 : 0;
        body.setVelocity(dx / dist * v, dy / dist * v);
        hop = v ? Math.abs(Math.sin(time / 90)) * 8 : 0;
      } else { // esqueleto: persegue devagar e dá um bote
        e.cdLunge -= dt;
        if (e.lunge > 0) { e.lunge -= dt; body.setVelocity(e.dir.x * 420, e.dir.y * 420); }
        else {
          const v = dist < 750 ? 95 : 0;
          body.setVelocity(dx / dist * v, dy / dist * v);
          if (e.cdLunge <= 0 && dist < 280) { e.lunge = 0.3; e.cdLunge = 2.6; e.dir = { x: dx / dist, y: dy / dist }; }
        }
        sy = e.lunge > 0 ? 0.9 : 1;
        hop = Math.abs(Math.sin(time / 140)) * 5;
      }
      e.v.setPosition(b.x, b.y + 14 - hop).setDepth(b.y + 14);
      e.v.setScale(e.escala * sx, e.escala * sy);
      virar(e.v, dx, false);
    }
  }

  desenharUI() {
    this.sombraG.clear(); this.barrasG.clear();
    this.sombraG.fillStyle(0x000000, 0.3);
    this.sombraG.fillEllipse(this.pb.x, this.pb.y + 14, 60, 18);
    for (const e of this.inimigos) {
      if (e.morto) continue;
      this.sombraG.fillEllipse(e.b.x, e.b.y + 14, e.alt * 0.7, 16);
      barraVida(this.barrasG, e.b.x - 30, e.b.y + 14 - e.alt - 16, 60, 7, e.hp / e.hpMax, 0xe0503c);
    }
    this.hudG.clear();
    barraVida(this.hudG, 30, 58, 300, 22, this.hp / this.hpMax);
    this.hudTxt.setText(`${NOMES[this.cls]}  ${this.hp}/${this.hpMax}`);
  }
}
