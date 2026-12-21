import { CLASSES, NOMES, escalaHeroi, escalaInimigo, virar, piscar, texto, botaoMenu, Controles, aproximar, barraVida, numeroDano } from './common.js';

const LARG = 3600, ALT = 720, GRAV = 1900, PULO = 800, COYOTE = 0.1, BUFFER = 0.1;
const CHAO_Y = 620;
const CHAOS = [[0, 1000], [1150, 1800], [2200, 3000], [3150, 3600]];
// [esquerda, topo, largura]
const SOLIDAS = [[380, 510, 200], [700, 420, 170], [1230, 500, 170], [2620, 450, 210], [3300, 480, 180]];
const UMA_MAO = [[1480, 420, 260], [2330, 510, 200]];
// [tipo, x0, x1, textura, altura visual]
const INIM = [
  ['slime', 250, 900, 'green-slime', 56], ['goblin', 1250, 1750, 'goblin-scout', 80], ['slime', 2250, 2600, 'blue-slime', 56],
  ['goblin', 2650, 2950, 'hopper-goblin', 74], ['goblin', 3200, 3550, 'goblin-scout', 80], ['slime', 1500, 1700, 'green-slime', 56],
];

export class Plataforma extends Phaser.Scene {
  constructor() { super('Plataforma'); }

  create() {
    this.physics.world.setBounds(0, -400, LARG, ALT + 600);
    this.cameras.main.setBounds(0, 0, LARG, ALT);
    this.fundo();
    this.plats = this.physics.add.staticGroup();
    this.umaMao = this.physics.add.staticGroup();
    for (const [a, b] of CHAOS) this.plat(a, CHAO_Y, b - a, ALT - CHAO_Y + 40, 0x5b4630, this.plats);
    for (const [x, y, w] of SOLIDAS) this.plat(x, y, w, 30, 0x6a5238, this.plats);
    for (const [x, y, w] of UMA_MAO) {
      const r = this.plat(x, y, w, 16, 0x8a7a4a, this.umaMao);
      r.body.checkCollision.down = false; r.body.checkCollision.left = false; r.body.checkCollision.right = false;
    }
    // plataforma móvel sobre o vão
    this.movel = this.add.rectangle(1900, 610, 150, 26, 0x4a6a8a).setStrokeStyle(3, 0x9ac4e8).setDepth(5);
    this.physics.add.existing(this.movel);
    this.movel.body.setImmovable(true).setAllowGravity(false).setVelocityX(110);

    this.pb = this.add.rectangle(100, 520, 50, 92, 0xff00ff, 0).setVisible(false);
    this.physics.add.existing(this.pb);
    this.pb.body.setGravityY(GRAV).setMaxVelocity(500, 1200);
    this.pv = this.add.sprite(100, 520, 'warrior-idle-1').setOrigin(0.5, 1);
    this.cls = 'warrior';
    this.aplicarClasse('warrior');
    this.estado = { coyote: 0, buf: 0, atacando: false, atkT: 0, feito: true, invul: 0, hp: 5, cortou: false, face: 1 };

    this.grupoInim = this.physics.add.group();
    this.inimigos = [];
    this.spawn();

    this.physics.add.collider(this.pb, this.plats);
    this.physics.add.collider(this.pb, this.umaMao);
    this.physics.add.collider(this.pb, this.movel);
    this.physics.add.collider(this.grupoInim, this.plats);
    this.physics.add.overlap(this.pb, this.grupoInim, (a, b) => this.contato(b));

    this.cameras.main.startFollow(this.pb, true, 0.12, 0.1);
    this.cameras.main.setDeadzone(120, 80);
    this.ctl = new Controles(this, {
      esq: ['LEFT', 'A'], dir: ['RIGHT', 'D'], pulo: ['SPACE', 'UP', 'W'], atq: ['J', 'X'], reset: ['R'],
    }, [
      { nome: 'pulo', rotulo: 'Pulo', x: 1150, y: 580, r: 62 }, { nome: 'atq', rotulo: 'Atq', x: 980, y: 630, r: 48 },
    ]);
    ['ONE', 'TWO', 'THREE', 'FOUR'].forEach((k, i) => this.input.keyboard.on(`keydown-${k}`, () => this.aplicarClasse(CLASSES[i])));
    this.hudG = this.add.graphics().setScrollFactor(0).setDepth(99990);
    this.hudTxt = texto(this, 30, 30, '', 22).setOrigin(0, 0.5).setScrollFactor(0).setDepth(99991);
    botaoMenu(this);
  }

  fundo() {
    this.add.rectangle(640, 360, 1280, 720, 0x6fa8dc).setScrollFactor(0).setDepth(-30);
    this.add.rectangle(640, 560, 1280, 320, 0x9cc7ea).setScrollFactor(0).setDepth(-29);
    const rnd = new Phaser.Math.RandomDataGenerator(['plat']);
    for (let i = 0; i < 9; i++) {
      this.add.ellipse(i * 330 + rnd.between(0, 80), 700, rnd.between(380, 560), rnd.between(260, 420), 0x4f7f6a).setScrollFactor(0.25).setDepth(-20);
    }
    for (let i = 0; i < 14; i++) {
      this.add.ellipse(i * 300 + rnd.between(0, 100), 740, rnd.between(300, 420), rnd.between(200, 300), 0x3c6a55).setScrollFactor(0.5).setDepth(-15);
    }
    for (let i = 0; i < 8; i++) {
      this.add.ellipse(rnd.between(0, 1280), rnd.between(40, 200), rnd.between(110, 200), 44, 0xffffff, 0.8).setScrollFactor(0.1).setDepth(-25);
    }
  }

  plat(x, y, w, h, cor, grupo) {
    const r = this.add.rectangle(x + w / 2, y + h / 2, w, h, cor).setDepth(5);
    r.setStrokeStyle(3, 0x2c2218);
    this.add.rectangle(x + w / 2, y + 5, w, 10, grupo === this.umaMao ? 0xd8c070 : 0x5fae4a).setDepth(6);
    grupo.add(r);
    return r;
  }

  aplicarClasse(c) {
    this.cls = c;
    this.pv.setScale(escalaHeroi(this, c, 104));
    this.pv.play(`${c}-idle`);
  }

  spawn() {
    for (const [tipo, x0, x1, tex, alt] of INIM) {
      const slime = tipo === 'slime';
      const w = slime ? 50 : 40, h = slime ? 38 : 62;
      const x = (x0 + x1) / 2;
      const b = this.add.rectangle(x, CHAO_Y - h / 2 - 2, w, h, 0xff0000, 0).setVisible(false);
      this.grupoInim.add(b);
      b.body.setGravityY(GRAV).setCollideWorldBounds(false);
      const v = this.add.sprite(x, b.y, tex).setOrigin(0.5, 1).setDepth(10);
      v.setScale(escalaInimigo(this, tex, alt));
      const e = { b, v, tipo, x0, x1, dir: Math.random() < 0.5 ? -1 : 1, vel: slime ? 70 : 105, hp: slime ? 1 : 2, h,
        morto: false, esc: v.scale, stun: 0, alt };
      b.ent = e;
      this.inimigos.push(e);
    }
  }

  reiniciar() {
    for (const e of this.inimigos) { e.b.destroy(); e.v.destroy(); }
    this.inimigos = [];
    this.spawn();
    this.renascer(5);
  }

  renascer(hp) {
    this.estado.hp = hp; this.estado.invul = 1.2;
    this.pb.body.reset(100, 520); this.pb.body.setVelocity(0, 0);
  }

  matar(e) {
    if (e.morto) return;
    e.morto = true; e.b.body.enable = false;
    piscar(this, e.v, 80);
    this.tweens.add({ targets: e.v, alpha: 0, scaleY: e.esc * 0.15, scaleX: e.esc * 1.4, duration: 250,
      onComplete: () => { e.v.destroy(); e.b.destroy(); } });
  }

  contato(eb) {
    const e = eb.ent, s = this.estado, body = this.pb.body;
    if (!e || e.morto || s.invul > 0) return;
    const pes = this.pb.y + 46, topo = e.b.y - e.h / 2;
    if (body.velocity.y > 80 && pes <= topo + 26) { // pisão
      this.matar(e);
      body.setVelocityY(-520);
      return;
    }
    s.hp -= 1; s.invul = 1.1;
    const dir = this.pb.x < e.b.x ? -1 : 1;
    body.setVelocity(dir * 380, -380);
    piscar(this, this.pv, 100);
    numeroDano(this, this.pb.x, this.pb.y - 110, 1, '#ff6a5a');
    this.cameras.main.shake(100, 0.004);
    if (s.hp <= 0) this.reiniciar();
  }

  golpe() {
    const s = this.estado;
    const hx = this.pb.x + s.face * 70, hy = this.pb.y;
    const g = this.add.graphics().setDepth(50).setPosition(hx, hy);
    g.lineStyle(10, 0xffffff, 0.9).beginPath().arc(0, 0, 50, s.face > 0 ? -1.1 : Math.PI - 1.1, s.face > 0 ? 1.1 : Math.PI + 1.1).strokePath();
    this.tweens.add({ targets: g, alpha: 0, duration: 140, onComplete: () => g.destroy() });
    const dano = this.cls === 'dwarf' ? 2 : 1;
    for (const e of this.inimigos) {
      if (e.morto) continue;
      if (Math.abs(e.b.x - hx) < 60 + e.b.width / 2 && Math.abs(e.b.y - hy) < 70) {
        e.hp -= dano; e.stun = 0.3;
        piscar(this, e.v, 90);
        e.b.body.setVelocityX(s.face * 320);
        if (e.hp <= 0) this.matar(e);
      }
    }
  }

  update(time, delta) {
    const dt = Math.min(delta, 50) / 1000;
    const c = this.ctl, s = this.estado, body = this.pb.body;
    c.update();
    if (c.apertou.reset) this.reiniciar();

    const noChao = body.blocked.down || body.touching.down;
    s.coyote = noChao ? COYOTE : s.coyote - dt;
    s.buf = c.apertou.pulo ? BUFFER : s.buf - dt;
    s.invul = Math.max(0, s.invul - dt);

    if (s.buf > 0 && s.coyote > 0) {
      body.setVelocityY(-PULO); s.buf = 0; s.coyote = 0; s.cortou = false;
    }
    if (c.soltou.pulo && body.velocity.y < 0 && !s.cortou) { body.setVelocityY(body.velocity.y * 0.42); s.cortou = true; }

    const eixo = c.eixo();
    if (eixo.x !== 0) s.face = eixo.x > 0 ? 1 : -1;
    const alvo = eixo.x * 300 * (s.atacando ? 0.6 : 1);
    const acel = eixo.x !== 0 ? (noChao ? 2600 : 1800) : (noChao ? 3200 : 500);
    if (Math.abs(body.velocity.x) <= 300 || Math.sign(body.velocity.x) !== Math.sign(eixo.x)) {
      body.setVelocityX(aproximar(body.velocity.x, alvo, acel * dt));
    }

    if (c.apertou.atq && !s.atacando) {
      s.atacando = true; s.atkT = 0.3; s.feito = false;
      this.pv.play(`${this.cls}-attack`);
    }
    if (s.atacando) {
      s.atkT -= dt;
      if (!s.feito && s.atkT < 0.2) { s.feito = true; this.golpe(); }
      if (s.atkT <= 0) s.atacando = false;
    }

    // plataforma móvel
    const m = this.movel.body;
    if (this.movel.x > 2100) m.setVelocityX(-110); else if (this.movel.x < 1900) m.setVelocityX(110);

    // queda no vão
    if (this.pb.y > ALT + 150) {
      s.hp -= 1;
      if (s.hp <= 0) this.reiniciar(); else this.renascer(s.hp);
    }

    // visual do herói
    this.pv.setPosition(this.pb.x, this.pb.y + 46).setDepth(20);
    virar(this.pv, s.face, true);
    if (!s.atacando) {
      const k = noChao && Math.abs(body.velocity.x) > 30 ? 'walk' : 'idle';
      const chave = `${this.cls}-${k}`;
      if (this.pv.anims.currentAnim?.key !== chave) this.pv.play(chave);
    }
    this.pv.setAlpha(s.invul > 0 ? (Math.floor(time / 70) % 2 ? 0.4 : 1) : 1);

    this.atualizarInimigos(dt, time);

    this.hudG.clear();
    barraVida(this.hudG, 30, 58, 240, 20, s.hp / 5);
    this.hudTxt.setText(`${NOMES[this.cls]}  ${s.hp}/5`);
  }

  atualizarInimigos(dt, time) {
    for (const e of this.inimigos) {
      if (e.morto) continue;
      const b = e.b;
      if (e.stun > 0) e.stun -= dt;
      else {
        if (b.x <= e.x0) e.dir = 1; else if (b.x >= e.x1) e.dir = -1;
        b.body.setVelocityX(e.dir * e.vel);
      }
      let sy = 1, sx = 1, hop = 0;
      if (e.tipo === 'slime') { sy = 1 + 0.08 * Math.sin(time / 160); sx = 1 / sy; }
      else hop = Math.abs(Math.sin(time / 110)) * 5;
      e.v.setPosition(b.x, b.y + e.h / 2 - hop).setScale(e.esc * sx, e.esc * sy);
      virar(e.v, e.dir, false);
    }
  }
}
