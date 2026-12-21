import { NOMES, NOMES_INIMIGO, escalaHeroi, escalaInimigo, virar, piscar, texto, botao, botaoMenu, barraVida, numeroDano, projetil, PROJETIL_DE, golpeHeroi, quadroInimigo, temAcoes } from './common.js';

const HEROIS = [
  { cls: 'warrior', hp: 120, atk: 20, spd: 8, hab: 'forte', x: 250, y: 225 },
  { cls: 'mage', hp: 70, atk: 14, spd: 10, hab: 'chama', x: 170, y: 360 },
  { cls: 'rogue', hp: 85, atk: 15, spd: 12, hab: 'duplo', x: 250, y: 495 },
  { cls: 'dwarf', hp: 140, atk: 18, spd: 6, hab: 'forte', x: 170, y: 630 },
];
const INIMIGOS = [
  { tex: 'orc-warrior', hp: 170, atk: 22, spd: 7, alt: 150, x: 1040, y: 300, dist: 0 },
  { tex: 'skeleton-warrior', hp: 100, atk: 20, spd: 9, alt: 135, x: 1120, y: 460, dist: 0 },
  { tex: 'goblin-scout', hp: 80, atk: 18, spd: 11, alt: 115, x: 1040, y: 620, dist: 0 },
  { tex: 'goblin-mage', hp: 60, atk: 16, spd: 10, alt: 110, x: 1200, y: 575, dist: 1 },
];

export class Turnos extends Phaser.Scene {
  constructor() { super('Turnos'); }

  create() {
    this.fim = false;
    this.add.rectangle(640, 360, 1280, 720, 0x262c4a);
    const g = this.add.graphics();
    g.fillStyle(0x3a3a2c, 1).fillRect(0, 190, 1280, 530);
    g.fillStyle(0x474736, 1).fillRect(0, 190, 1280, 14);
    g.fillStyle(0x31314a, 1).fillTriangle(0, 190, 180, 70, 360, 190).fillTriangle(300, 190, 520, 40, 760, 190).fillTriangle(700, 190, 940, 80, 1180, 190);
    this.barras = this.add.graphics().setDepth(5000);

    this.herois = HEROIS.map((h) => this.criarUnidade(h, true));
    this.inimigos = INIMIGOS.map((e) => this.criarUnidade(e, false));
    this.todos = [...this.herois, ...this.inimigos];
    this.fila = [];
    this.alvoCb = null;

    this.seta = this.add.triangle(0, 0, 0, 0, 30, 0, 15, 24, 0xffdd33).setDepth(6000).setVisible(false).setStrokeStyle(3, 0x000000);
    this.tweens.add({ targets: this.seta, scaleY: 0.7, duration: 350, yoyo: true, repeat: -1 });

    // painel de ações
    this.painel = this.add.container(0, 0).setDepth(7000);
    this.bAtacar = botao(this, 390, 650, 200, 90, 'Atacar', () => this.escolherAtaque('atacar'), { tam: 32 });
    this.bDefender = botao(this, 610, 650, 200, 90, 'Defender', () => this.defender(), { tam: 32 });
    this.bHab = botao(this, 830, 650, 200, 90, 'Habilidade', () => this.escolherAtaque('hab'), { tam: 24 });
    this.bVoltar = botao(this, 610, 650, 200, 90, 'Voltar', () => this.voltarMenu(), { tam: 32, cor: 0x4a2d3a });
    this.painel.add([this.bAtacar, this.bDefender, this.bHab, this.bVoltar]);
    this.mostrarPainel(false);

    // zonas de toque sobre os inimigos
    this.aneis = this.add.graphics().setDepth(4900);
    for (const e of this.inimigos) {
      const z = this.add.zone(e.home.x, e.home.y - e.alt / 2, 170, e.alt + 20).setInteractive({ useHandCursor: true }).setDepth(8000);
      z.on('pointerdown', () => { if (this.alvoCb && e.vivo) this.alvoCb(e); });
    }
    botaoMenu(this);
    this.proximoTurno();
  }

  criarUnidade(d, heroi) {
    const u = { ...d, heroi, vivo: true, hpMax: d.hp, defendendo: false, mp: 2, home: { x: d.x, y: d.y } };
    if (heroi) {
      u.nome = NOMES[d.cls];
      u.spr = this.add.sprite(d.x, d.y, `${d.cls}-idle-1`).setOrigin(0.5, 1).play(`${d.cls}-idle`);
      u.alt = 92;
      u.spr.setScale(escalaHeroi(this, d.cls, u.alt));
    } else {
      u.nome = NOMES_INIMIGO[d.tex];
      u.spr = this.add.sprite(d.x, d.y, d.tex).setOrigin(0.5, 1);
      u.spr.setScale(escalaInimigo(this, d.tex, d.alt));
      u.spr.setFlipX(false);
      quadroInimigo(this, u, 'parado');
    }
    u.spr.setDepth(d.y);
    u.rotulo = texto(this, d.x, d.y + 30, '', 17).setDepth(5001);
    return u;
  }

  mostrarPainel(menuPrincipal, voltar = false) {
    this.bAtacar.setVisible(menuPrincipal); this.bDefender.setVisible(menuPrincipal); this.bHab.setVisible(menuPrincipal);
    this.bVoltar.setVisible(voltar);
    for (const b of [this.bAtacar, this.bDefender, this.bHab, this.bVoltar]) b.setEnabled(b.visible);
  }

  // ---- utilitários assíncronos ----
  espera(ms) { return new Promise((r) => this.time.delayedCall(ms, r)); }
  mover(spr, x, y, ms, ease = 'Sine.easeInOut') {
    return new Promise((r) => this.tweens.add({ targets: spr, x, y, duration: ms, ease, onComplete: r }));
  }
  caminhar(u, x, y, ms) {
    // passinhos durante o deslocamento
    u.spr.angle = -4;
    const t = this.tweens.add({ targets: u.spr, angle: 4, duration: 130, yoyo: true, repeat: -1 });
    return this.mover(u.spr, x, y, ms).then(() => { t.stop(); u.spr.angle = 0; });
  }

  // ---- fluxo de turnos ----
  vivos(heroi) { return (heroi ? this.herois : this.inimigos).filter((u) => u.vivo); }

  proximoTurno() {
    if (this.fim) return;
    while (this.fila.length && !this.fila[0].vivo) this.fila.shift();
    if (!this.fila.length) {
      this.fila = this.todos.filter((u) => u.vivo).sort((a, b) => b.spd - a.spd || Math.random() - 0.5);
    }
    const u = this.fila.shift();
    this.ativo = u;
    this.seta.setVisible(true).setPosition(u.spr.x - 15, u.home.y - u.alt - 40).setDepth(6000);
    if (u.defendendo) { u.defendendo = false; u.spr.play?.(`${u.cls}-idle`); }
    if (u.heroi) {
      this.mostrarPainel(true);
      this.bHab.rotulo.setText(`Habilidade ${u.mp}`);
      this.bHab.setEnabled(u.mp > 0);
    } else {
      this.mostrarPainel(false);
      this.time.delayedCall(600, () => this.turnoInimigo(u));
    }
  }

  voltarMenu() {
    this.alvoCb = null; this.aneis.clear();
    this.mostrarPainel(true);
    this.bHab.setEnabled(this.ativo.mp > 0);
  }

  escolherAtaque(modo) {
    const u = this.ativo;
    if (modo === 'hab' && u.hab === 'chama') { this.mostrarPainel(false); this.executarHeroi(u, null, 'hab'); return; }
    this.mostrarPainel(false, true);
    this.alvoCb = (alvo) => {
      this.alvoCb = null; this.aneis.clear(); this.mostrarPainel(false);
      this.executarHeroi(u, alvo, modo);
    };
    this.pulsoAneis = 0;
  }

  defender() {
    const u = this.ativo;
    this.mostrarPainel(false);
    u.defendendo = true;
    u.spr.play(`${u.cls}-defend`);
    this.time.delayedCall(700, () => this.proximoTurno());
  }

  // ---- ações ----
  rolar(atk, mult = 1) { return Math.max(1, Math.round(atk * mult * (0.85 + Math.random() * 0.3))); }

  async receberDano(alvo, dano) {
    if (alvo.defendendo) dano = Math.max(1, Math.round(dano / 2));
    alvo.hp = Math.max(0, alvo.hp - dano);
    numeroDano(this, alvo.spr.x, alvo.spr.y - alvo.alt - 10, dano, alvo.heroi ? '#ff6a5a' : '#ffe14a');
    piscar(this, alvo.spr, 110);
    if (!alvo.heroi) quadroInimigo(this, alvo, alvo.hp > 0 ? 'dano' : 'derrotado');
    const x0 = alvo.spr.x;
    this.tweens.add({ targets: alvo.spr, x: x0 + 12, duration: 40, yoyo: true, repeat: 3, onComplete: () => { alvo.spr.x = x0; } });
    if (alvo.hp <= 0) {
      alvo.vivo = false;
      if (alvo.heroi) { alvo.spr.stop(); alvo.spr.setTint(0x666666).setAlpha(0.5); alvo.rotulo.setAlpha(0.5); }
      else if (temAcoes(alvo)) this.tweens.add({ targets: alvo.spr, alpha: 0, delay: 350, duration: 450 });
      else this.tweens.add({ targets: alvo.spr, alpha: 0, scaleY: alvo.spr.scaleY * 0.3, duration: 400 });
    }
    await this.espera(350);
    if (alvo.vivo && !alvo.heroi) quadroInimigo(this, alvo, 'parado');
  }

  async executarHeroi(u, alvo, modo) {
    this.seta.setVisible(false);
    const hab = modo === 'hab';
    if (hab) u.mp -= 1;
    if (hab && u.hab === 'chama') {
      const alvos = this.vivos(false);
      const mira = alvos.map((a) => ({ x: a.spr.x, y: a.spr.y - a.alt / 2, pe: a.spr.y, alvo: a }));
      await golpeHeroi(this, u, mira, (a) => this.receberDano(a, this.rolar(u.atk, 1.1)));
    } else {
      const mult = hab ? (u.hab === 'duplo' ? 0.85 : 1.9) : 1;
      const golpes = hab && u.hab === 'duplo' ? 2 : 1;
      const aDistancia = u.cls === 'mage' || u.cls === 'rogue';
      if (!aDistancia) {
        u.spr.setDepth(alvo.home.y + 1).play(`${u.cls}-walk`);
        await this.caminhar(u, alvo.home.x - 95, alvo.home.y, 480);
      }
      for (let i = 0; i < golpes; i++) {
        if (!alvo.vivo) break;
        const mira = [{ x: alvo.spr.x, y: alvo.spr.y - alvo.alt / 2, pe: alvo.spr.y, alvo }];
        await golpeHeroi(this, u, mira, (a) => this.receberDano(a, this.rolar(u.atk, mult)));
      }
      if (!aDistancia) {
        u.spr.play(`${u.cls}-walk`).setFlipX(true);
        await this.caminhar(u, u.home.x, u.home.y, 480);
        u.spr.setFlipX(false).setDepth(u.home.y).play(`${u.cls}-idle`);
      }
    }
    await this.espera(200);
    if (!this.checarFim()) this.proximoTurno();
  }

  orbe(x0, y0, x1, y1, cor) {
    const o = this.add.circle(x0, y0, 16, cor).setStrokeStyle(3, 0xffffff).setDepth(7500);
    this.tweens.add({ targets: o, x: x1, y: y1, duration: 380, onComplete: () => o.destroy() });
  }

  async turnoInimigo(u) {
    if (this.fim || !u.vivo) { this.proximoTurno(); return; }
    const alvo = Phaser.Utils.Array.GetRandom(this.vivos(true));
    if (!alvo) return;
    this.seta.setVisible(false);
    if (u.dist === 1) { // magos atacam à distância
      await this.mover(u.spr, u.spr.x + 25, u.spr.y, 160);
      await this.mover(u.spr, u.spr.x - 25, u.spr.y, 120);
      await projetil(this, PROJETIL_DE[u.tex], u.spr.x - 40, u.spr.y - u.alt * 0.6, alvo.spr.x, alvo.spr.y - alvo.alt / 2);
      await this.receberDano(alvo, this.rolar(u.atk));
    } else {
      u.spr.setDepth(alvo.home.y + 1);
      await this.caminhar(u, alvo.home.x + 110, alvo.home.y, 520);
      const ex = u.spr.x;
      quadroInimigo(this, u, 'preparo');
      await this.espera(220);
      quadroInimigo(this, u, 'golpe');
      await this.mover(u.spr, ex - 40, u.spr.y, 120, 'Quad.easeIn');
      await this.receberDano(alvo, this.rolar(u.atk));
      quadroInimigo(this, u, 'parado');
      await this.mover(u.spr, ex, u.spr.y, 150);
      await this.caminhar(u, u.home.x, u.home.y, 520);
      u.spr.setDepth(u.home.y);
    }
    await this.espera(200);
    if (!this.checarFim()) this.proximoTurno();
  }

  checarFim() {
    const venceu = this.vivos(false).length === 0;
    const perdeu = this.vivos(true).length === 0;
    if (!venceu && !perdeu) return false;
    this.fim = true; this.seta.setVisible(false); this.mostrarPainel(false);
    this.add.rectangle(640, 360, 1280, 720, 0x000000, 0.55).setDepth(20000);
    texto(this, 640, 280, venceu ? 'Vitória' : 'Derrota', 96, venceu ? '#ffe14a' : '#ff6a5a').setDepth(20001);
    const b = botao(this, 640, 440, 340, 100, 'Recomeçar', () => this.scene.restart(), { tam: 36 });
    b.setDepth(20001);
    return true;
  }

  update(time) {
    this.barras.clear();
    for (const u of this.todos) {
      if (!u.vivo && !u.heroi) { u.rotulo.setVisible(false); continue; }
      const w = 110, x = u.home.x - w / 2, y = u.home.y + 8;
      barraVida(this.barras, x, y, w, 10, u.hp / u.hpMax, u.heroi ? 0x44dd55 : 0xe0503c);
      u.rotulo.setPosition(u.home.x, y + 28).setText(`${u.nome} ${u.hp}/${u.hpMax}`);
    }
    this.aneis.clear();
    if (this.alvoCb) {
      const k = 1 + 0.08 * Math.sin(time / 120);
      for (const e of this.vivos(false)) {
        this.aneis.lineStyle(5, 0xffdd33, 1).strokeEllipse(e.home.x, e.home.y - 6, 130 * k, 36 * k);
      }
    }
    if (this.seta.visible && this.ativo) this.seta.x = this.ativo.spr.x - 15;
  }
}
