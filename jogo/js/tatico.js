// Luta do chefe, em casas: o Slime Vermelho ocupa 2x2, cospe fogo numa área marcada e chama reforço na metade da vida.
import { HEROIS, INIMIGOS, CHEFE, LUGARES, LUTAS, USOS_HABILIDADE, alcanceDe, atributos, nivelDe, rolar, rolarGolpe, ataquesDe } from './dados.js';
import { jogo, vencer } from './progresso.js';
import { COR, texto, fundo, botao, trocarCena, entrar, barraVida, espera, tween, criarHeroi, criarInimigo, pular, ferir, golpear, adagar, projetil, efeito, aDistancia } from './base.js';
import { clima, tocar, botaoSom } from './som.js';
import { derrota } from './turnos.js';

const { cols: COLS, linhas: LINHAS, casa: C, ox: OX, oy: OY } = CHEFE;
const chave = (c, r) => `${c},${r}`;
const casas = (u, c = u.c, r = u.r) => {
  const out = [];
  for (let i = 0; i < u.tam; i++) for (let j = 0; j < u.tam; j++) out.push([c + i, r + j]);
  return out;
};
// menor distância entre duas unidades, contando todas as casas que ocupam
const dist = (a, b, c = a.c, r = a.r) => Math.min(...casas(a, c, r).flatMap(([x, y]) => casas(b).map(([p, q]) => Math.abs(x - p) + Math.abs(y - q))));

export class Tatico extends Phaser.Scene {
  constructor() { super('Tatico'); }

  create() {
    entrar(this);
    Object.assign(this, { fim: false, ocupado: false, sel: null, moveu: false, alcance: new Map(), alvos: [], marca: null, mira: null, rodada: 0, reforcou: false });
    fundo(this, LUGARES[jogo.etapa].fundo, LUGARES[jogo.etapa].tomLuta);
    clima(this, 'chefe');
    botaoSom(this);
    this.obst = new Set(CHEFE.obst.map(([c, r]) => chave(c, r)));
    const g = this.add.graphics().lineStyle(1.5, COR.noite, 0.42);
    for (let r = 0; r < LINHAS; r++) for (let c = 0; c < COLS; c++) {
      if (this.obst.has(chave(c, r))) g.fillStyle(COR.noite, 0.4).fillRect(OX + c * C, OY + r * C, C, C);
      g.strokeRect(OX + c * C, OY + r * C, C, C);
    }
    this.marcas = this.add.graphics().setDepth(1);
    this.barras = this.add.graphics().setDepth(5000);
    const nivel = nivelDe(jogo.xp);
    this.todos = [];
    for (const cls of jogo.grupo) {
      const [c, r] = CHEFE.herois[cls], p = this.pe({ tam: 1 }, c, r);
      const u = criarHeroi(this, cls, p.x, p.y, cls === 'dwarf' ? 88 : 100);
      this.por(u, atributos(cls, nivel, jogo.armas[cls]), c, r, 1, alcanceDe(cls, nivel), HEROIS[cls].mov).usos = USOS_HABILIDADE;
    }
    this.chefe = this.inimigo('red-slime', ...CHEFE.chefe, 2, 3);
    this.input.on('pointerdown', (p) => {
      if (this.fim || this.ocupado) return;
      this.tocar(Math.floor((p.x - OX) / C), Math.floor((p.y - OY) / C));
    });
    this.nomeChefe = texto(this, 640, 34, this.chefe.nome, 34, { titulo: true, color: COR.ouro }).setDepth(5001);
    this.bFim = botao(this, 1140, 680, 220, 60, 'Fim do turno', () => { if (!this.fim && !this.ocupado) this.vezDosInimigos(); }, { tam: 26 });
    this.bHab = botao(this, 640, 680, 280, 60, '', () => this.mirarHab(), { tam: 26 });
    this.bOk = botao(this, 510, 680, 240, 60, 'Confirmar', () => this.confirmar(), { principal: true, tam: 26 });
    this.bVoltar = botao(this, 770, 680, 240, 60, 'Voltar', () => this.largarMira(), { tam: 26 });
    this.botoes();
  }

  pe(u, c, r) { return { x: OX + (c + u.tam / 2) * C, y: OY + (r + u.tam) * C - 10 }; }
  por(u, at, c, r, tam, alc, mov) {
    Object.assign(u, { vida: at.vida, max: at.vida, atk: at.atk, c, r, tam, alc, mov, agiu: false });
    this.todos.push(u);
    return u;
  }
  inimigo(tex, c, r, tam, mov) {
    const p = this.pe({ tam }, c, r);
    return this.por(criarInimigo(this, tex, p.x, p.y, tam === 2 ? INIMIGOS[tex].alt : 58), INIMIGOS[tex], c, r, tam, 1, mov);
  }
  vivos(heroi) { return this.todos.filter((u) => u.vivo && u.heroi === heroi); }
  em(c, r) { return this.todos.find((u) => u.vivo && casas(u).some(([x, y]) => x === c && y === r)); }
  cabe(u, c, r) {
    return casas(u, c, r).every(([x, y]) => {
      if (x < 0 || y < 0 || x >= COLS || y >= LINHAS || this.obst.has(chave(x, y))) return false;
      const o = this.em(x, y);
      return !o || o === u;
    });
  }

  // Casas alcançáveis (busca em largura), com o caminho de volta em `pai`.
  alcancar(u, mov = u.mov) {
    const inicio = { c: u.c, r: u.r, d: 0, pai: null }, mapa = new Map([[chave(u.c, u.r), inicio]]), fila = [inicio];
    for (let n = fila.shift(); n; n = fila.shift()) {
      if (n.d >= mov) continue;
      for (const [dc, dr] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const c = n.c + dc, r = n.r + dr;
        if (mapa.has(chave(c, r)) || !this.cabe(u, c, r)) continue;
        const m = { c, r, d: n.d + 1, pai: n };
        mapa.set(chave(c, r), m); fila.push(m);
      }
    }
    return mapa;
  }
  noAlcance(u) { return this.vivos(!u.heroi).filter((o) => dist(u, o) <= u.alc); }

  // ---- jogador ----
  tocar(c, r) {
    const u = this.em(c, r), sel = this.sel;
    if (this.mira) { this.tocarMira(c, r, u); return; }
    if (sel) {
      if (u && this.alvos.includes(u)) { this.atacar(sel, u); return; }
      if (!u && this.alcance.has(chave(c, r))) { this.mover(sel, c, r); return; }
      if (u === sel) { if (this.moveu) this.gastar(sel); else this.soltar(); return; }
      if (this.moveu) return; // já andou: só resta atacar ou tocar em si para encerrar
    }
    if (u?.heroi && !u.agiu) { this.sel = u; this.moveu = false; this.alcance = this.alcancar(u); this.alvos = this.noAlcance(u); } else this.soltar();
  }
  soltar() { this.sel = null; this.moveu = false; this.mira = null; this.alcance = new Map(); this.alvos = []; }

  // ---- habilidades ----
  // Casas onde a habilidade em área pode ser centrada.
  centros(u) {
    const { area } = HEROIS[u.cls].hab.tatico, out = [];
    if (area === 'volta') return [[u.c, u.r]];
    for (let c = 0; c < COLS; c++) for (let r = 0; r < LINHAS; r++) if (Math.abs(c - u.c) + Math.abs(r - u.r) <= u.alc) out.push([c, r]);
    return out;
  }
  // Todos os que estão na área, dos dois lados. Só a martelada poupa quem golpeia.
  naArea(u, [c, r]) {
    const { area, raio } = HEROIS[u.cls].hab.tatico;
    return this.todos.filter((o) => o.vivo && !(area === 'volta' && o === u) && casas(o).some(([x, y]) => Math.abs(x - c) <= raio && Math.abs(y - r) <= raio));
  }
  podeHab(u) {
    if (!u?.usos) return false;
    if (!HEROIS[u.cls].hab.tatico) return this.noAlcance(u).length > 0;
    return this.centros(u).some((p) => this.naArea(u, p).some((o) => !o.heroi));
  }
  mirarHab() {
    const u = this.sel;
    if (this.ocupado || this.fim || !this.podeHab(u)) return;
    const t = HEROIS[u.cls].hab.tatico;
    this.alcance = new Map();
    this.alvos = t ? [] : this.noAlcance(u);
    this.mira = { area: !!t, centros: t ? this.centros(u) : [], centro: t?.area === 'volta' ? [u.c, u.r] : null };
  }
  largarMira() {
    const u = this.sel;
    this.mira = null;
    if (!u) return;
    this.alcance = this.moveu ? new Map() : this.alcancar(u);
    this.alvos = this.noAlcance(u);
  }
  tocarMira(c, r, u) {
    const m = this.mira;
    if (!m.area) { if (this.alvos.includes(u)) this.usarHab([u]); return; }
    if (m.centro && m.centro[0] === c && m.centro[1] === r) { this.confirmar(); return; } // segundo toque na mesma casa
    if (HEROIS[this.sel.cls].hab.tatico.area === 'mira' && m.centros.some(([x, y]) => x === c && y === r)) m.centro = [c, r];
  }
  miraVale() { return !!this.mira?.centro && this.naArea(this.sel, this.mira.centro).some((o) => !o.heroi); }
  confirmar() { if (!this.ocupado && this.miraVale()) this.usarHab(this.naArea(this.sel, this.mira.centro), this.mira.centro); }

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
  }
  // Mostra só os botões que valem agora.
  botoes() {
    const u = this.ocupado || this.fim ? null : this.sel, area = !!u && !!this.mira?.area;
    this.bHab.setVisible(!!u && !this.mira);
    this.bOk.setVisible(area);
    this.bVoltar.setVisible(!!u && !!this.mira).x = area ? 770 : 640;
    if (u && !this.mira) this.bHab.rotular(`${HEROIS[u.cls].hab.nome} (${u.usos})`).ligar(this.podeHab(u));
    if (area) this.bOk.ligar(this.miraVale());
  }
  async mover(u, c, r) {
    this.ocupado = true;
    const mapa = this.alcance;
    this.alcance = new Map(); this.alvos = [];
    await this.andar(u, mapa, c, r);
    this.ocupado = false; this.moveu = true;
    this.alvos = this.noAlcance(u);
    if (!this.alvos.length && !this.podeHab(u)) this.gastar(u);
  }
  async atacar(u, alvo) {
    this.ocupado = true; this.alcance = new Map(); this.alvos = [];
    const dx = alvo.spr.x - u.spr.x, dy = alvo.spr.y - u.spr.y;
    if (dx) u.spr.setFlipX(dx < 0);
    const lista = ataquesDe(u.cls), encostado = dist(u, alvo) === 1, avanco = { dx: dx * 0.35, dy: dy * 0.35 };
    const golpe = lista.find((g) => !!g.perto === encostado) ?? lista[0];
    const acertar = (a) => { const { dano, critico } = rolarGolpe(u.atk, golpe); return ferir(this, a, dano, critico); };
    if (golpe.perto) await adagar(this, u, alvo, acertar, avanco);
    else await golpear(this, u, [alvo], acertar, aDistancia(u.cls) ? null : avanco);
    this.ocupado = false;
    if (!this.acabou()) this.gastar(u);
  }
  gastar(u) {
    u.agiu = true; u.spr.setTint(0x8a8a9a);
    this.soltar();
    if (this.vivos(true).every((h) => h.agiu)) this.vezDosInimigos();
  }

  async andar(u, mapa, c, r) {
    const passos = [];
    for (let n = mapa.get(chave(c, r)); n?.pai; n = n.pai) passos.unshift(n);
    if (!passos.length) return;
    if (!u.heroi) { // slime pula direto até a casa
      const p = this.pe(u, c, r);
      u.c = c; u.r = r;
      await pular(this, u, p.x, p.y, u.tam === 2 ? 120 : 60);
      return;
    }
    u.spr.play(`${u.cls}-walk`);
    for (const n of passos) {
      const p = this.pe(u, n.c, n.r);
      if (p.x !== u.spr.x) u.spr.setFlipX(p.x < u.spr.x);
      u.c = n.c; u.r = n.r;
      u.spr.setDepth(p.y);
      await tween(this, { targets: u.spr, x: p.x, y: p.y, duration: 160 });
    }
    u.spr.play(`${u.cls}-idle`);
  }

  // ---- inimigos ----
  async vezDosInimigos() {
    this.soltar();
    this.ocupado = true; this.bFim.ligar(false);
    this.rodada += 1;
    await espera(this, 300);
    if (this.marca) { await this.cuspir(); if (this.acabou()) return; }
    for (const e of this.vivos(false)) {
      const alvo = this.vivos(true).sort((a, b) => dist(e, a) - dist(e, b))[0];
      const mapa = this.alcancar(e);
      const nota = (n) => { const d = dist(e, alvo, n.c, n.r); return (d <= e.alc ? 1000 : 0) - d * 10 - n.d * 0.1; };
      const melhor = [...mapa.values()].reduce((a, b) => (nota(b) > nota(a) ? b : a));
      await this.andar(e, mapa, melhor.c, melhor.r);
      const vitima = this.noAlcance(e).sort((a, b) => a.vida - b.vida)[0];
      if (vitima) { await this.bater(e, vitima); if (this.acabou()) return; }
      await espera(this, 120);
    }
    if (!this.reforcou && this.chefe.vivo && this.chefe.vida <= this.chefe.max * CHEFE.reforco.com) await this.reforcar();
    if (this.chefe.vivo && this.rodada % 2) this.marcar();
    this.vivos(true).forEach((h) => { h.agiu = false; h.spr.clearTint(); });
    this.ocupado = false; this.bFim.ligar(true);
  }
  async bater(e, alvo) {
    const { x, y } = e.spr;
    await pular(this, e, x + (alvo.spr.x - x) * 0.4, y + (alvo.spr.y - y) * 0.4, e.tam === 2 ? 70 : 40, 260);
    await ferir(this, alvo, rolar(e.atk));
    await pular(this, e, x, y, 30, 220);
    e.spr.setDepth(y);
  }
  // Marca a área em volta de um herói; o fogo só cai no turno seguinte, para dar tempo de sair.
  marcar() {
    const h = Phaser.Utils.Array.GetRandom(this.vivos(true));
    this.marca = { c: h.c, r: h.r };
  }
  naMarca(c, r) { return this.marca && Math.abs(c - this.marca.c) <= CHEFE.fogo.raio && Math.abs(r - this.marca.r) <= CHEFE.fogo.raio; }
  async cuspir() {
    const p = { x: OX + (this.marca.c + 0.5) * C, y: OY + (this.marca.r + 0.5) * C }, s = this.chefe.spr;
    if (this.chefe.vivo) {
      tocar(this, 'fogo', 0.8);
      await projetil(this, 'bola-de-fogo', s.x, s.y - this.chefe.alt * 0.6, p.x, p.y, 1.6);
      efeito(this, 'mage', p.x, p.y, 1.9);
      tocar(this, 'explosao', 0.9);
      this.cameras.main.shake(180, 0.006);
      const pegos = this.vivos(true).filter((h) => this.naMarca(h.c, h.r));
      this.marca = null;
      await Promise.all([espera(this, 350), ...pegos.map((h) => ferir(this, h, rolar(this.chefe.atk, CHEFE.fogo.mult)))]);
    }
    this.marca = null;
  }
  async reforcar() {
    this.reforcou = true;
    for (const [c, r] of CHEFE.reforco.em) {
      if (this.em(c, r)) continue;
      const u = this.inimigo(CHEFE.reforco.tex, c, r, 1, 3), { x, y } = u.spr;
      u.spr.setPosition(x + 260, y);
      await pular(this, u, x, y, 80);
    }
  }

  // Vence ao derrubar o chefe; os slimes que sobrarem somem com ele.
  acabou() {
    if (this.fim) return true;
    if (!this.chefe.vivo) {
      this.fim = true; this.soltar(); this.marca = null; this.bFim.setVisible(false);
      this.vivos(false).forEach((e) => { e.vivo = false; e.respiro?.remove(); this.tweens.add({ targets: e.spr, alpha: 0, duration: 400 }); });
      const ganho = vencer(CHEFE);
      this.time.delayedCall(900, () => trocarCena(this, 'Resultado', { ganho, lugar: LUTAS.length }));
    } else if (!this.vivos(true).length) { this.fim = true; this.soltar(); derrota(this); }
    return this.fim;
  }

  update(tempo) {
    const m = this.marcas.clear(), casa = (c, r, cor, alfa) => m.fillStyle(cor, alfa).fillRect(OX + c * C + 3, OY + r * C + 3, C - 6, C - 6);
    this.botoes();
    const pulso = 0.4 + 0.14 * Math.sin(tempo / 140);
    if (this.marca) for (let c = 0; c < COLS; c++) for (let r = 0; r < LINHAS; r++) if (this.naMarca(c, r)) {
      casa(c, r, 0xff4a12, pulso + 0.15);
      m.lineStyle(3, 0xffd76a, 0.95).strokeRect(OX + c * C + 3, OY + r * C + 3, C - 6, C - 6);
    }
    for (const n of this.alcance.values()) if (n.d) casa(n.c, n.r, 0x5fb0ff, 0.42);
    for (const a of this.alvos) for (const [c, r] of casas(a)) casa(c, r, 0xff3b3b, pulso + 0.1);
    if (this.mira?.area) {
      for (const [c, r] of this.mira.centros) casa(c, r, 0xb06bff, 0.22);
      if (this.mira.centro) {
        const [cc, cr] = this.mira.centro, { raio } = HEROIS[this.sel.cls].hab.tatico;
        for (let c = cc - raio; c <= cc + raio; c++) for (let r = cr - raio; r <= cr + raio; r++) if (c >= 0 && r >= 0 && c < COLS && r < LINHAS) casa(c, r, 0xb06bff, pulso + 0.1);
        // quem vai ser atingido, amigo ou inimigo, fica com a casa vermelha
        for (const o of this.naArea(this.sel, this.mira.centro)) for (const [c, r] of casas(o)) casa(c, r, 0xff3b3b, pulso + 0.15);
      }
    }
    if (this.sel) m.lineStyle(4, COR.ouroN, 1).strokeRect(OX + this.sel.c * C + 2, OY + this.sel.r * C + 2, C - 4, C - 4);
    this.barras.clear();
    for (const u of this.todos) if (u.vivo && u !== this.chefe) barraVida(this.barras, u.spr.x - 26, u.spr.y + 1, 52, 7, u.vida / u.max, u.heroi);
    barraVida(this.barras, 440, 62, 400, 16, this.chefe.vida / this.chefe.max, false);
  }
}
