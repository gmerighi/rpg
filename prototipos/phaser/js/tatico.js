import { NOMES, NOMES_INIMIGO, escalaHeroi, escalaInimigo, virar, piscar, texto, botao, botaoMenu, numeroDano, projetil, PROJETIL_DE, golpeHeroi, quadroInimigo, temAcoes } from './common.js';

const COLS = 12, LINHAS = 8, C = 72, OX = 208, OY = 22, MOVE = 4;
const OBST = [[4, 1], [4, 2], [3, 5], [5, 5], [6, 3], [6, 4], [7, 6], [8, 1], [8, 2], [9, 5], [2, 0], [5, 7]];
const HEROIS = [
  { cls: 'warrior', hp: 40, atk: 12, alc: 1, c: 0, r: 2 }, { cls: 'dwarf', hp: 48, atk: 14, alc: 1, c: 1, r: 3 },
  { cls: 'mage', hp: 26, atk: 11, alc: 3, c: 0, r: 4 }, { cls: 'rogue', hp: 30, atk: 9, alc: 3, c: 1, r: 5 },
];
const INIMIGOS = [
  { tex: 'goblin-scout', hp: 24, atk: 8, alc: 1, alt: 72, c: 11, r: 1 }, { tex: 'orc-warrior', hp: 34, atk: 10, alc: 1, alt: 90, c: 10, r: 2 },
  { tex: 'skeleton-warrior', hp: 36, atk: 10, alc: 1, alt: 86, c: 11, r: 4 }, { tex: 'green-slime', hp: 18, atk: 6, alc: 1, alt: 52, c: 10, r: 5 },
  { tex: 'skeleton-mage', hp: 22, atk: 9, alc: 3, alt: 88, c: 11, r: 6 },
];
const chave = (c, r) => `${c},${r}`;
const manh = (a, b) => Math.abs(a.c - b.c) + Math.abs(a.r - b.r);

export class Tatico extends Phaser.Scene {
  constructor() { super('Tatico'); }

  create() {
    this.fim = false; this.ocupado = false; this.sel = null; this.fase = null; this.alcance = new Map(); this.alvos = [];
    this.add.rectangle(640, 360, 1280, 720, 0x1d2238);
    const g = this.add.graphics();
    for (let r = 0; r < LINHAS; r++) for (let c = 0; c < COLS; c++) {
      g.fillStyle((r + c) % 2 ? 0x3f5a3a : 0x4a6a44, 1).fillRect(OX + c * C, OY + r * C, C, C);
    }
    g.lineStyle(2, 0x000000, 0.25);
    for (let c = 0; c <= COLS; c++) g.lineBetween(OX + c * C, OY, OX + c * C, OY + LINHAS * C);
    for (let r = 0; r <= LINHAS; r++) g.lineBetween(OX, OY + r * C, OX + COLS * C, OY + r * C);
    this.obst = new Set(OBST.map(([c, r]) => chave(c, r)));
    for (const [c, r] of OBST) {
      const p = this.centro(c, r);
      this.add.ellipse(p.x, p.y + 24, 60, 18, 0x000000, 0.3).setDepth(p.y);
      this.add.rectangle(p.x, p.y + 4, 54, 50, 0x7a7f8c).setStrokeStyle(4, 0x3d4049).setDepth(p.y + 1);
      this.add.rectangle(p.x, p.y - 14, 44, 10, 0x9ea4b2).setDepth(p.y + 2);
    }
    this.overlay = this.add.graphics().setDepth(4000);
    this.barras = this.add.graphics().setDepth(5000);
    this.herois = HEROIS.map((d) => this.criar(d, true));
    this.inimigos = INIMIGOS.map((d) => this.criar(d, false));
    this.todos = [...this.herois, ...this.inimigos];

    this.input.on('pointerdown', (p) => {
      if (this.fim || this.ocupado) return;
      const c = Math.floor((p.x - OX) / C), r = Math.floor((p.y - OY) / C);
      if (c < 0 || r < 0 || c >= COLS || r >= LINHAS) return;
      this.tocarCelula(c, r);
    });
    this.bFim = botao(this, 1130, 660, 250, 70, 'Fim de turno', () => { if (!this.fim && !this.ocupado) this.fimDeTurno(); }, { tam: 28 });
    this.info = texto(this, 640, 660, '', 26);
    botaoMenu(this);
  }

  centro(c, r) { return { x: OX + c * C + C / 2, y: OY + r * C + C / 2 }; }

  criar(d, heroi) {
    const u = { ...d, heroi, vivo: true, hpMax: d.hp, acted: false };
    const p = this.centro(d.c, d.r);
    if (heroi) {
      u.nome = NOMES[d.cls]; u.alt = 84;
      u.spr = this.add.sprite(p.x, p.y + 30, `${d.cls}-idle-1`).setOrigin(0.5, 1).play(`${d.cls}-idle`);
      u.spr.setScale(escalaHeroi(this, d.cls, u.alt));
    } else {
      u.nome = NOMES_INIMIGO[d.tex];
      u.spr = this.add.sprite(p.x, p.y + 30, d.tex).setOrigin(0.5, 1).setScale(escalaInimigo(this, d.tex, d.alt));
      quadroInimigo(this, u, 'parado');
    }
    u.spr.setDepth(p.y + 30);
    u.num = texto(this, p.x, p.y, '', 11).setDepth(5001);
    return u;
  }

  unidadeEm(c, r) { return this.todos.find((u) => u.vivo && u.c === c && u.r === r); }
  livre(c, r) { return c >= 0 && r >= 0 && c < COLS && r < LINHAS && !this.obst.has(chave(c, r)) && !this.unidadeEm(c, r); }

  bfs(u) {
    const mapa = new Map([[chave(u.c, u.r), { c: u.c, r: u.r, d: 0, pai: null }]]);
    const fila = [mapa.get(chave(u.c, u.r))];
    while (fila.length) {
      const n = fila.shift();
      if (n.d >= MOVE) continue;
      for (const [dc, dr] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const c = n.c + dc, r = n.r + dr, k = chave(c, r);
        if (mapa.has(k) || !this.livre(c, r)) continue;
        const m = { c, r, d: n.d + 1, pai: n };
        mapa.set(k, m); fila.push(m);
      }
    }
    return mapa;
  }
  caminho(mapa, c, r) {
    const out = []; let n = mapa.get(chave(c, r));
    while (n && n.pai) { out.unshift({ c: n.c, r: n.r }); n = n.pai; }
    return out;
  }

  alvosDe(u) {
    return this.todos.filter((o) => o.vivo && o.heroi !== u.heroi && manh(u, o) <= u.alc);
  }

  // ---- toque do jogador ----
  tocarCelula(c, r) {
    const u = this.unidadeEm(c, r);
    if (this.sel && this.fase === 'mover') {
      if (u === this.sel) { this.entrarAtaque(); return; }
      if (u && !u.heroi && this.alvos.includes(u)) { this.atacarJogador(u); return; }
      if (!u && this.alcance.has(chave(c, r))) { this.moverJogador(c, r); return; }
    } else if (this.sel && this.fase === 'atacar') {
      if (u === this.sel) { this.terminarUnidade(); return; }
      if (u && !u.heroi && this.alvos.includes(u)) { this.atacarJogador(u); return; }
    }
    if (u && u.heroi && !u.acted) { this.selecionar(u); return; }
    this.limparSel();
  }

  selecionar(u) {
    this.sel = u; this.fase = 'mover';
    this.alcance = this.bfs(u);
    this.alvos = this.alvosDe(u);
    this.info.setText(`${u.nome} ${u.hp}/${u.hpMax}`);
  }
  limparSel() { this.sel = null; this.fase = null; this.alcance = new Map(); this.alvos = []; this.info.setText(''); }

  entrarAtaque() {
    this.fase = 'atacar'; this.alcance = new Map(); this.alvos = this.alvosDe(this.sel);
    if (!this.alvos.length) this.terminarUnidade();
  }

  async moverJogador(c, r) {
    const u = this.sel, cam = this.caminho(this.alcance, c, r);
    this.ocupado = true; this.alcance = new Map(); this.alvos = [];
    await this.andar(u, cam);
    this.ocupado = false;
    this.entrarAtaque();
  }

  async atacarJogador(alvo) {
    const u = this.sel;
    this.ocupado = true; this.alvos = []; this.alcance = new Map();
    await this.atacar(u, alvo);
    this.ocupado = false;
    if (this.checarFim()) return;
    this.terminarUnidade();
  }

  terminarUnidade() {
    const u = this.sel;
    if (u) { u.acted = true; u.spr.setTint(0x777777); }
    this.limparSel();
    if (!this.fim && this.herois.filter((h) => h.vivo).every((h) => h.acted)) this.fimDeTurno();
  }

  // ---- animação ----
  espera(ms) { return new Promise((r) => this.time.delayedCall(ms, r)); }
  tween(cfg) { return new Promise((r) => this.tweens.add({ ...cfg, onComplete: r })); }

  async andar(u, cam) {
    if (!cam.length) return;
    if (u.heroi) u.spr.play(`${u.cls}-walk`);
    for (const p of cam) {
      const dest = this.centro(p.c, p.r);
      virar(u.spr, dest.x - u.spr.x, u.heroi);
      u.spr.setDepth(dest.y + 30);
      u.c = p.c; u.r = p.r;
      await this.tween({ targets: u.spr, x: dest.x, y: dest.y + 30, duration: 170, ease: 'Linear' });
    }
    if (u.heroi) u.spr.play(`${u.cls}-idle`);
  }

  // dano, número, reação e morte do alvo
  async acertar(u, alvo) {
    const dano = Math.max(1, Math.round(u.atk * (0.85 + Math.random() * 0.3)));
    alvo.hp = Math.max(0, alvo.hp - dano);
    numeroDano(this, alvo.spr.x, alvo.spr.y - alvo.alt - 8, dano, alvo.heroi ? '#ff6a5a' : '#ffe14a');
    piscar(this, alvo.spr, 100);
    if (!alvo.heroi) quadroInimigo(this, alvo, alvo.hp > 0 ? 'dano' : 'derrotado');
    const ax = alvo.spr.x;
    this.tweens.add({ targets: alvo.spr, x: ax + 8, duration: 40, yoyo: true, repeat: 3, onComplete: () => { alvo.spr.x = ax; } });
    if (alvo.hp <= 0) {
      alvo.vivo = false; alvo.num.setVisible(false);
      this.tweens.add({ targets: alvo.spr, alpha: 0, y: alvo.spr.y + 10, delay: temAcoes(alvo) ? 350 : 0, duration: 400 });
    } else {
      await this.espera(300);
      if (!alvo.heroi) quadroInimigo(this, alvo, 'parado');
    }
  }

  async atacar(u, alvo) {
    virar(u.spr, alvo.spr.x - u.spr.x, u.heroi);
    const x0 = u.spr.x, y0 = u.spr.y;
    const acerto = () => this.acertar(u, alvo);
    if (u.heroi) {
      const mira = [{ x: alvo.spr.x, y: alvo.spr.y - alvo.alt / 2, pe: alvo.spr.y, alvo }];
      const avanco = u.alc === 1 ? { dx: (alvo.spr.x - x0) * 0.5, dy: (alvo.spr.y - y0) * 0.5 } : null;
      await golpeHeroi(this, u, mira, acerto, avanco);
    } else if (u.alc > 1) {
      await this.espera(150);
      await projetil(this, PROJETIL_DE[u.tex], u.spr.x, u.spr.y - u.alt * 0.6, alvo.spr.x, alvo.spr.y - alvo.alt / 2);
      await acerto();
      await this.espera(200);
    } else {
      quadroInimigo(this, u, 'preparo');
      await this.espera(220);
      quadroInimigo(this, u, 'golpe');
      const dx = (alvo.spr.x - x0) * 0.5, dy = (alvo.spr.y - y0) * 0.5;
      await this.tween({ targets: u.spr, x: x0 + dx, y: y0 + dy, duration: 120, ease: 'Quad.easeIn' });
      await acerto();
      await this.tween({ targets: u.spr, x: x0, y: y0, duration: 140 });
      quadroInimigo(this, u, 'parado');
    }
    await this.espera(150);
  }

  // ---- turno inimigo ----
  async fimDeTurno() {
    this.limparSel();
    this.ocupado = true; this.bFim.setEnabled(false);
    this.herois.forEach((h) => { h.acted = false; h.spr.clearTint(); });
    await this.espera(400);
    for (const e of this.inimigos) {
      if (!e.vivo || this.fim) continue;
      const hs = this.herois.filter((h) => h.vivo);
      if (!hs.length) break;
      const alvo = hs.reduce((a, b) => (manh(e, b) < manh(e, a) ? b : a));
      const mapa = this.bfs(e);
      let melhor = null;
      for (const n of mapa.values()) {
        const d = manh(n, alvo);
        const pontos = (d <= e.alc ? 1000 - n.d : 0) - d * 10 - n.d * 0.1;
        if (!melhor || pontos > melhor.pontos) melhor = { n, pontos };
      }
      await this.andar(e, this.caminho(mapa, melhor.n.c, melhor.n.r));
      const alvos = this.alvosDe(e);
      if (alvos.length) {
        const a = alvos.reduce((x, y) => (y.hp < x.hp ? y : x));
        await this.atacar(e, a);
        if (this.checarFim()) return;
      }
      await this.espera(150);
    }
    this.ocupado = false; this.bFim.setEnabled(true);
  }

  checarFim() {
    const venceu = this.inimigos.every((e) => !e.vivo);
    const perdeu = this.herois.every((h) => !h.vivo);
    if (!venceu && !perdeu) return false;
    this.fim = true; this.limparSel();
    this.add.rectangle(640, 360, 1280, 720, 0x000000, 0.55).setDepth(20000);
    texto(this, 640, 280, venceu ? 'Vitória' : 'Derrota', 96, venceu ? '#ffe14a' : '#ff6a5a').setDepth(20001);
    botao(this, 640, 440, 340, 100, 'Recomeçar', () => this.scene.restart(), { tam: 36 }).setDepth(20001);
    return true;
  }

  update(time) {
    const o = this.overlay; o.clear();
    for (const n of this.alcance.values()) {
      if (n.d === 0) continue;
      o.fillStyle(0x4aa3ff, 0.45).fillRect(OX + n.c * C + 3, OY + n.r * C + 3, C - 6, C - 6);
      o.lineStyle(3, 0x9fd0ff, 0.9).strokeRect(OX + n.c * C + 3, OY + n.r * C + 3, C - 6, C - 6);
    }
    const piscaR = 0.35 + 0.15 * Math.sin(time / 130);
    for (const a of this.alvos) {
      o.fillStyle(0xff3b3b, piscaR + 0.15).fillRect(OX + a.c * C + 3, OY + a.r * C + 3, C - 6, C - 6);
      o.lineStyle(4, 0xff8080, 1).strokeRect(OX + a.c * C + 3, OY + a.r * C + 3, C - 6, C - 6);
    }
    if (this.sel) o.lineStyle(5, 0xffdd33, 1).strokeRect(OX + this.sel.c * C + 2, OY + this.sel.r * C + 2, C - 4, C - 4);

    this.barras.clear();
    for (const u of this.todos) {
      if (!u.vivo) continue;
      const x = u.spr.x - 30, y = u.spr.y - 12;
      this.barras.fillStyle(0x000000, 0.8).fillRect(x - 1, y - 1, 62, 15);
      this.barras.fillStyle(0x5a1d1d, 1).fillRect(x, y, 60, 13);
      this.barras.fillStyle(u.heroi ? 0x3ecb55 : 0xe0503c, 1).fillRect(x, y, 60 * u.hp / u.hpMax, 13);
      u.num.setPosition(u.spr.x, y + 7).setText(`${u.hp}/${u.hpMax}`);
    }
  }
}
