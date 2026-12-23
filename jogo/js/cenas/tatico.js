// Luta do chefe, em casas: o Slime Vermelho ocupa 2x2, cospe fogo numa área marcada e chama reforço na metade da vida.
import { HEROIS, INIMIGOS, CHEFE, LUGARES, LUTAS, USOS_HABILIDADE, DANO_MESTRE, mestres, alcanceDe, apoiosDe, atributos, nivelDe, rolar, rolarGolpe, ataquesDe, vidaDoChefe } from '../dados.js';
import { jogo, vencer, rende } from '../progresso.js';
import { COR } from '../cores.js';
import { texto, fundo, botao, trocarCena, entrar, barraVida, espera, tween } from '../interface.js';
import { criarHeroi, criarInimigo, pular, ferir, golpear, adagar, projetil, efeito, aDistancia, auraDeItem } from '../combate.js';
import { clima, tocar, botaoSom } from '../som.js';
import { COLS, LINHAS, C, OX, OY, chave, casas, dist } from '../grade.js';
import { habilidades, temPocao, atkDe, rapido, passarPocoes, iconesPocao } from '../habilidades.js';
import { comecarLuta, terminarLuta } from '../partidas.js';
import { chicotear, erguerMartelo, martelar, punho, chover, soprar } from '../golpes.js';
import { derrota } from './turnos.js';

export class Tatico extends Phaser.Scene {
  constructor() { super('Tatico'); }

  create() {
    entrar(this);
    Object.assign(this, { fim: false, ocupado: false, sel: null, moveu: false, alcance: new Map(), alvos: [], marca: null, mira: null, frascos: null, rodada: 0, reforcou: false, marcadas: 0 });
    fundo(this, LUGARES[jogo.etapa].fundo, LUGARES[jogo.etapa].tomLuta);
    comecarLuta('chefe');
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
      this.por(u, atributos(cls, nivel, jogo.veste[cls]), c, r, 1, alcanceDe(cls, nivel), HEROIS[cls].mov).usos = USOS_HABILIDADE;
      auraDeItem(this, u, jogo.veste[cls]);
      u.apoios = apoiosDe(cls, nivel);
      u.usosApoio = Object.fromEntries(u.apoios.map((a) => [a.id, a.usos]));
    }
    this.chefe = this.inimigo('red-slime', ...CHEFE.chefe, 2, 3, vidaDoChefe(nivel));
    this.input.on('pointerdown', (p) => {
      if (this.fim || this.ocupado) return;
      this.tocar(Math.floor((p.x - OX) / C), Math.floor((p.y - OY) / C));
    });
    this.nomeChefe = texto(this, 640, 34, this.chefe.nome, 34, { titulo: true, color: COR.ouro }).setDepth(5001);
    this.nomeMarca = texto(this, 640, 102, '', 25, { color: COR.ouro }).setDepth(5001);
    const m = mestres(jogo.abates);
    if (m) texto(this, 40, 34, `Dano Mestre +${m * DANO_MESTRE * 100}%`, 25, { color: COR.ouro }).setOrigin(0, 0.5).setDepth(5001);
    this.bFim = botao(this, 1140, 680, 220, 60, 'Fim do turno', () => { if (!this.fim && !this.ocupado) this.vezDosInimigos(); }, { tam: 26 });
    this.bHab = botao(this, 640, 680, 280, 60, '', () => this.mirarHab(), { tam: 26 });
    this.bApoio = [375, 135].map((x, i) => botao(this, x, 680, 220, 60, '', () => this.mirarApoio(this.sel?.apoios[i]), { tam: 26 }));
    this.bOk = botao(this, 510, 680, 240, 60, 'Confirmar', () => this.confirmar(), { principal: true, tam: 26 });
    this.bVoltar = botao(this, 770, 680, 240, 60, 'Voltar', () => this.largarMira(), { tam: 26 });
    this.bPocoes = botao(this, 900, 680, 200, 60, 'Poções', () => this.mirarPocoes(), { tam: 26 });
    this.botoes();
  }

  pe(u, c, r) { return { x: OX + (c + u.tam / 2) * C, y: OY + (r + u.tam) * C - 10 }; }
  por(u, at, c, r, tam, alc, mov) {
    Object.assign(u, { pocao: {}, vida: at.vida, max: at.vida, atk: at.atk, protecao: at.protecao, c, r, tam, alc, mov, agiu: false });
    this.todos.push(u);
    return u;
  }
  inimigo(tex, c, r, tam, mov, vida = INIMIGOS[tex].vida) {
    const p = this.pe({ tam }, c, r);
    return this.por(criarInimigo(this, tex, p.x, p.y, tam === 2 ? INIMIGOS[tex].alt : 58), { ...INIMIGOS[tex], vida }, c, r, tam, 1, mov);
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
  alcancar(u, mov = u.mov + 2 * rapido(u)) { // poção de rapidez: +2 casas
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
  soltar() { this.fecharPocoes(); this.sel = null; this.moveu = false; this.mira = null; this.alcance = new Map(); this.alvos = []; }

  // Mostra só os botões que valem agora.
  botoes() {
    const u = this.ocupado || this.fim ? null : this.sel, area = !!u && !!this.mira?.area;
    this.bHab.setVisible(!!u && !this.mira);
    this.bApoio.forEach((b, i) => {
      const a = u?.apoios[i];
      b.setVisible(!!a && !this.mira);
      if (a && !this.mira) b.rotular(`${a.nome} (${u.usosApoio[a.id]})`).ligar(this.podeApoio(u, a));
    });
    this.bPocoes.setVisible(!!u && !this.mira);
    this.bOk.setVisible(area);
    this.bVoltar.setVisible(!!u && !!this.mira).x = area ? 770 : this.frascos?.voltar ?? 640;
    if (u && !this.mira) this.bPocoes.ligar(temPocao());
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
    if (!this.alvos.length && !this.podeHab(u) && !u.apoios.some((a) => this.podeApoio(u, a)) && !temPocao()) this.gastar(u);
  }
  async atacar(u, alvo) {
    this.ocupado = true; this.alcance = new Map(); this.alvos = [];
    const dx = alvo.spr.x - u.spr.x, dy = alvo.spr.y - u.spr.y;
    if (dx) u.spr.setFlipX(dx < 0);
    const lista = ataquesDe(u.cls), encostado = dist(u, alvo) === 1, avanco = { dx: dx * 0.35, dy: dy * 0.35 };
    const golpe = lista.find((g) => !!g.perto === encostado) ?? lista[0];
    const acertar = (a) => { const { dano, critico } = rolarGolpe(atkDe(u), golpe); return ferir(this, a, dano * rende(a.tex, HEROIS[u.cls].tipo), critico); };
    if (golpe.perto) await adagar(this, u, alvo, acertar, avanco);
    else await golpear(this, u, [alvo], acertar, aDistancia(u.cls) ? null : avanco);
    this.ocupado = false;
    if (!this.acabou()) this.gastar(u);
  }
  gastar(u) {
    u.agiu = true; u.spr.setTint(0x8a8a9a);
    passarPocoes(u);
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
    this.vivos(true).filter((h) => !h.agiu).forEach(passarPocoes); // quem não agiu também gastou a vez
    this.ocupado = true; this.bFim.ligar(false);
    this.rodada += 1;
    await espera(this, 300);
    if (this.marca) { await this.cuspir(); if (this.acabou()) return; }
    for (const e of this.vivos(false)) {
      const provocou = this.provocador(e), alvo = provocou ?? this.vivos(true).sort((a, b) => dist(e, a) - dist(e, b))[0];
      const mapa = this.alcancar(e);
      const nota = (n) => { const d = dist(e, alvo, n.c, n.r); return (d <= e.alc ? 1000 : 0) - d * 10 - n.d * 0.1; };
      const melhor = [...mapa.values()].reduce((a, b) => (nota(b) > nota(a) ? b : a));
      await this.andar(e, mapa, melhor.c, melhor.r);
      const perto = this.noAlcance(e).sort((a, b) => a.vida - b.vida), vitima = perto.includes(provocou) ? provocou : perto[0]; // sem chegar em quem provocou, bate em quem alcançar
      if (vitima) { await this.bater(e, vitima); if (this.acabou()) return; }
      await espera(this, 120);
    }
    if (!this.reforcou && this.chefe.vivo && this.chefe.vida <= this.chefe.max * CHEFE.reforco.com) await this.reforcar();
    if (this.chefe.vivo && this.rodada % 2) this.marcar();
    this.passarEfeitos();
    this.vivos(true).forEach((h) => { h.agiu = false; h.spr.clearTint(); });
    this.ocupado = false; this.bFim.ligar(true);
  }
  async bater(e, alvo) {
    const acertar = (h) => ferir(this, h, rolar(e.atk));
    if (e !== this.chefe) { await chicotear(this, e, alvo, acertar, 18); return; }
    await erguerMartelo(this, e);
    await martelar(this, e, alvo, acertar);
  }
  // Marca a área em volta de um herói; o fogo só cai no turno seguinte, para dar tempo de sair.
  marcar() {
    const h = this.provocador(this.chefe) ?? Phaser.Utils.Array.GetRandom(this.vivos(true));
    const tipo = CHEFE.marcas[this.marcadas++ % CHEFE.marcas.length], area = new Set(), por = (c, r) => { if (c >= 0 && r >= 0 && c < COLS && r < LINHAS) area.add(chave(c, r)); };
    let passo = null;
    if (tipo === 'fogo') for (let i = -CHEFE.fogo.raio; i <= CHEFE.fogo.raio; i++) for (let j = -CHEFE.fogo.raio; j <= CHEFE.fogo.raio; j++) por(h.c + i, h.r + j);
    if (tipo === 'punho') { // da borda do chefe até o fim do campo, na direção do herói
      const b = this.chefe, dc = h.c - b.c - 0.5, dr = h.r - b.r - 0.5;
      passo = Math.abs(dc) >= Math.abs(dr) ? [Math.sign(dc), 0] : [0, Math.sign(dr)];
      for (let n = 1; n < COLS; n++) for (const [c, r] of casas(b)) if (!casas(b).some(([x, y]) => x === c + passo[0] * n && y === r + passo[1] * n)) por(c + passo[0] * n, r + passo[1] * n);
    }
    if (tipo === 'chuva') {
      for (const u of this.vivos(true)) por(u.c, u.r);
      for (let i = 0; i < CHEFE.chuva.soltas; i++) por(Math.floor(Math.random() * COLS), Math.floor(Math.random() * LINHAS));
    }
    this.marca = { tipo, area, passo, c: h.c, r: h.r };
  }
  naMarca(c, r) { return !!this.marca?.area.has(chave(c, r)); }
  async cuspir() {
    const { tipo, area, passo } = this.marca, centro = (c, r) => ({ x: OX + (c + 0.5) * C, y: OY + (r + 0.5) * C }), p = centro(this.marca.c, this.marca.r), s = this.chefe.spr;
    if (this.chefe.vivo) {
      tocar(this, 'fogo', 0.8);
      const casasDela = [...area].map((k) => k.split(',').map(Number));
      if (tipo === 'fogo') {
        await soprar(this, this.chefe, p.x, () => projetil(this, 'bola-de-fogo', s.x, s.y - this.chefe.alt * 0.6, p.x, p.y, 1.6));
        efeito(this, 'mage', p.x, p.y, 1.9);
      } else if (tipo === 'punho') {
        const de = { x: s.x, y: s.y - this.chefe.alt * 0.45 }, longe = (k) => k[0] * passo[0] + k[1] * passo[1], fim = centro(...casasDela.sort((a, b) => longe(b) - longe(a))[0] ?? [this.chefe.c, this.chefe.r]);
        await punho(this, this.chefe, de, passo[0] ? { x: fim.x, y: de.y } : { x: de.x, y: fim.y });
      } else {
        await chover(this, this.chefe, casasDela.map(([c, r]) => centro(c, r)));
      }
      tocar(this, 'explosao', 0.9);
      this.cameras.main.shake(180, 0.006);
      const pegos = this.vivos(true).filter((h) => this.naMarca(h.c, h.r));
      this.marca = null;
      await Promise.all([espera(this, 350), ...pegos.map((h) => ferir(this, h, rolar(this.chefe.atk, CHEFE[tipo].mult)))]);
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
      terminarLuta('vitoria');
      const ganho = vencer(CHEFE);
      this.time.delayedCall(900, () => trocarCena(this, 'Resultado', { ganho, lugar: LUTAS.length }));
    } else if (!this.vivos(true).length) { this.fim = true; this.soltar(); derrota(this); }
    return this.fim;
  }

  update(tempo) {
    const m = this.marcas.clear(), casa = (c, r, cor, alfa) => m.fillStyle(cor, alfa).fillRect(OX + c * C + 3, OY + r * C + 3, C - 6, C - 6);
    this.botoes();
    const pulso = 0.4 + 0.14 * Math.sin(tempo / 140);
    this.nomeMarca.setText((this.marca && CHEFE[this.marca.tipo].nome) || '');
    if (this.marca) for (let c = 0; c < COLS; c++) for (let r = 0; r < LINHAS; r++) if (this.naMarca(c, r)) {
      casa(c, r, 0xff4a12, pulso + 0.15);
      m.lineStyle(3, 0xffd76a, 0.95).strokeRect(OX + c * C + 3, OY + r * C + 3, C - 6, C - 6);
    }
    for (const n of this.alcance.values()) if (n.d) casa(n.c, n.r, 0x5fb0ff, 0.42);
    for (const a of this.alvos) for (const [c, r] of casas(a)) casa(c, r, 0xff3b3b, pulso + 0.1);
    this.desenharMira(casa, pulso);
    if (this.sel) m.lineStyle(4, COR.ouroN, 1).strokeRect(OX + this.sel.c * C + 2, OY + this.sel.r * C + 2, C - 4, C - 4);
    this.barras.clear();
    for (const u of this.todos) if (u.vivo && u !== this.chefe) barraVida(this.barras, u.spr.x - 26, u.spr.y + 1, 52, 7, u.vida / u.max, u.heroi);
    this.desenharEfeitos(this.barras);
    for (const u of this.todos) if (u.heroi) iconesPocao(this, u, u.spr.x + 37, u.spr.y + 3, 22, 0, -21);
    barraVida(this.barras, 440, 62, 400, 16, this.chefe.vida / this.chefe.max, false);
  }
}

Object.assign(Tatico.prototype, habilidades);
