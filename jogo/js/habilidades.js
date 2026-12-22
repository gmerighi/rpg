// Habilidades no modo tático: escolher o alvo ou a área, confirmar e aplicar. São métodos da cena Tatico (`this` é a cena).
import { HEROIS, rolar } from './dados.js';
import { espera, tween } from './interface.js';
import { tocar } from './som.js';
import { ferir, golpear, efeito, aDistancia } from './combate.js';
import { COLS, LINHAS, C, OX, OY, casas } from './grade.js';

export const habilidades = {
  // Casas onde a habilidade em área pode ser centrada.
  centros(u) {
    const { area } = HEROIS[u.cls].hab.tatico, out = [];
    if (area === 'volta') return [[u.c, u.r]];
    for (let c = 0; c < COLS; c++) for (let r = 0; r < LINHAS; r++) if (Math.abs(c - u.c) + Math.abs(r - u.r) <= u.alc) out.push([c, r]);
    return out;
  },
  // Todos os que estão na área, dos dois lados. Só a martelada poupa quem golpeia.
  naArea(u, [c, r]) {
    const { area, raio } = HEROIS[u.cls].hab.tatico;
    return this.todos.filter((o) => o.vivo && !(area === 'volta' && o === u) && casas(o).some(([x, y]) => Math.abs(x - c) <= raio && Math.abs(y - r) <= raio));
  },
  podeHab(u) {
    if (!u?.usos) return false;
    if (!HEROIS[u.cls].hab.tatico) return this.noAlcance(u).length > 0;
    return this.centros(u).some((p) => this.naArea(u, p).some((o) => !o.heroi));
  },
  mirarHab() {
    const u = this.sel;
    if (this.ocupado || this.fim || !this.podeHab(u)) return;
    const t = HEROIS[u.cls].hab.tatico;
    this.alcance = new Map();
    this.alvos = t ? [] : this.noAlcance(u);
    this.mira = { area: !!t, centros: t ? this.centros(u) : [], centro: t?.area === 'volta' ? [u.c, u.r] : null };
  },
  largarMira() {
    const u = this.sel;
    this.mira = null;
    if (!u) return;
    this.alcance = this.moveu ? new Map() : this.alcancar(u);
    this.alvos = this.noAlcance(u);
  },
  tocarMira(c, r, u) {
    const m = this.mira;
    if (m.apoio) { if (u && this.alvosApoio(m.apoio).includes(u)) this.confirmar(); return; }
    if (!m.area) { if (this.alvos.includes(u)) this.usarHab([u]); return; }
    if (m.centro && m.centro[0] === c && m.centro[1] === r) { this.confirmar(); return; } // segundo toque na mesma casa
    if (HEROIS[this.sel.cls].hab.tatico.area === 'mira' && m.centros.some(([x, y]) => x === c && y === r)) m.centro = [c, r];
  },
  miraVale() { return !!this.mira?.apoio || !!this.mira?.centro && this.naArea(this.sel, this.mira.centro).some((o) => !o.heroi); },
  confirmar() {
    if (this.ocupado || !this.miraVale()) return;
    if (this.mira.apoio) this.usarApoio(this.mira.apoio);
    else this.usarHab(this.naArea(this.sel, this.mira.centro), this.mira.centro);
  },

  // ---- apoio: vale para um lado inteiro, sem escolher casa ----
  podeApoio(u, a) { return !!a && u.apoios.includes(a) && u.usosApoio[a.id] > 0; },
  alvosApoio(a) { return this.vivos(a.em === 'amigos'); },
  mirarApoio(a) {
    if (this.ocupado || this.fim || !this.sel || !this.podeApoio(this.sel, a)) return;
    this.alcance = new Map(); this.alvos = [];
    this.mira = { area: true, apoio: a, centros: [], centro: null };
  },
  async usarApoio(a) {
    const u = this.sel, alvos = this.alvosApoio(a);
    this.ocupado = true; this.mira = null; this.alcance = new Map(); this.alvos = [];
    u.usosApoio[a.id] -= 1;
    u.spr.play(`${u.cls}-defend`);
    tocar(this, a.id === 'muralha' ? 'martelo' : 'espada', 0.7);
    await tween(this, { targets: u.spr, scaleX: u.esc * 1.12, scaleY: u.esc * 1.12, duration: 160, yoyo: true });
    for (const o of alvos) {
      if (a.id === 'muralha') o.armadura = { corte: a.corte, turnos: a.turnos };
      else o.provocado = { por: u, turnos: a.turnos };
    }
    await espera(this, 420);
    u.spr.setScale(u.esc).play(`${u.cls}-idle`);
    this.ocupado = false;
    this.gastar(u);
  },
  provocador(e) { return e.provocado?.por.vivo ? e.provocado.por : null; },
  // Fim da vez dos inimigos: cada efeito perde um turno e some no zero.
  passarEfeitos() {
    for (const u of this.todos) for (const k of ['armadura', 'provocado']) if (u[k] && (u[k].turnos -= 1) <= 0) u[k] = null;
  },
  // Escudo em quem está com a Muralha e exclamação em quem foi provocado, ao lado da barra de vida.
  desenharEfeitos(g) {
    for (const u of this.todos) {
      if (!u.vivo) continue;
      if (u.armadura) {
        const x = u.spr.x - 38, y = u.spr.y + 3;
        g.fillStyle(0x0a0708, 1).fillRect(x - 11, y - 13, 22, 14).fillTriangle(x - 11, y + 1, x + 11, y + 1, x, y + 15);
        g.fillStyle(0x7fc4ff, 1).fillRect(x - 8, y - 10, 16, 11).fillTriangle(x - 8, y + 1, x + 8, y + 1, x, y + 11);
      }
      if (this.provocador(u)) {
        const x = u.spr.x, y = u.spr.y - u.alt - 24;
        g.fillStyle(0x0a0708, 1).fillCircle(x, y, 16).fillStyle(0xff4a2a, 1).fillCircle(x, y, 13);
        g.fillStyle(0xffffff, 1).fillRect(x - 2, y - 8, 4, 10).fillRect(x - 2, y + 4, 4, 4);
      }
    }
  },

  async usarHab(alvos, centro = null) {
    const u = this.sel, hab = HEROIS[u.cls].hab;
    this.ocupado = true; this.mira = null; this.alcance = new Map(); this.alvos = [];
    u.usos -= 1;
    if (centro) {
      const p = { x: OX + (centro[0] + 0.5) * C, y: OY + (centro[1] + 0.5) * C };
      if (p.x !== u.spr.x) u.spr.setFlipX(p.x < u.spr.x);
      await golpear(this, u, [{ spr: p, alt: 0 }], async () => {
        efeito(this, u.cls, p.x, p.y, 1.9);
        this.cameras.main.shake(180, 0.006);
        await Promise.all(alvos.map((a) => ferir(this, a, rolar(u.atk, hab.tatico.mult))));
      });
    } else {
      const [a] = alvos, dx = a.spr.x - u.spr.x, dy = a.spr.y - u.spr.y;
      if (dx) u.spr.setFlipX(dx < 0);
      for (let i = 0; i < hab.golpes && a.vivo; i++) {
        await golpear(this, u, [a], (o) => ferir(this, o, rolar(u.atk, hab.mult)), aDistancia(u.cls) ? null : { dx: dx * 0.35, dy: dy * 0.35 });
      }
    }
    this.ocupado = false;
    if (!this.acabou()) this.gastar(u);
  },

  // Casas onde dá para centrar, a área escolhida e quem está nela.
  desenharMira(casa, pulso) {
    if (!this.mira?.area) return;
    if (this.mira.apoio) {
      const a = this.mira.apoio;
      for (const o of this.alvosApoio(a)) for (const [c, r] of casas(o)) casa(c, r, a.em === 'amigos' ? 0x57c25a : 0xff9a3c, pulso + 0.1);
      return;
    }
    for (const [c, r] of this.mira.centros) casa(c, r, 0xb06bff, 0.22);
    if (this.mira.centro) {
      const [cc, cr] = this.mira.centro, { raio } = HEROIS[this.sel.cls].hab.tatico;
      for (let c = cc - raio; c <= cc + raio; c++) for (let r = cr - raio; r <= cr + raio; r++) if (c >= 0 && r >= 0 && c < COLS && r < LINHAS) casa(c, r, 0xb06bff, pulso + 0.1);
      // quem vai ser atingido, amigo ou inimigo, fica com a casa vermelha
      for (const o of this.naArea(this.sel, this.mira.centro)) for (const [c, r] of casas(o)) casa(c, r, 0xff3b3b, pulso + 0.15);
    }
  },
};
