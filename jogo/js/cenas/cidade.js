// As cidades: andar entre os moradores, conversar, pegar missão e entrar nas lojas. Chão e posições em CIDADES (cidades.js).
import { INIMIGOS } from '../dados.js';
import { CIDADES, lojaAberta } from '../cidades.js';
import { jogo, aOuvir, ouvir, missaoCom, tratar, emCurso } from '../progresso.js';
import { REVELAM, falaDe, revelaDe } from '../falas.js';
import { L, A, COR } from '../cores.js';
import { botao, conversar, trocarCena, entrar, texto, espera } from '../interface.js';
import { contador, ponto, acompanhar } from '../pecas.js';
import { criarInimigo, pular } from '../combate.js';
import { Caminhada } from '../andar.js';
import { fixar } from './mapa.js';
import { clima, tocar, botaoSom } from '../som.js';
import { explorar } from '../partidas.js';

const PERTO = 95, CASA = 20; // PERTO: distância para falar; CASA: lado da grade em que se procura o caminho
const ALTURA = 288; // altura do adulto na arte dos moradores

export class Cidade extends Phaser.Scene {
  constructor() { super('Cidade'); }

  // `cidade`: em qual se está; sem ela, a da última visita. `n`: morador de cuja loja se está saindo, ou o ponto [x, y] onde o grupo estava;
  // sem ele, o portão.
  create({ n, cidade = this.qual ?? 'vila' } = {}) {
    entrar(this);
    explorar();
    this.qual = cidade;
    const cfg = this.cfg = CIDADES[cidade], acesa = jogo.brasas >= cfg.forja.brasa;
    clima(this, acesa ? 'forja' : cidade === 'vila' ? 'misterio' : cidade);
    this.alvo = null; this.falando = false; this.segurando = false; this.rumo = [];
    const k = cfg.escala, larg = L * k, alt = A * k;
    this.add.image(0, 0, cfg.arte).setOrigin(0).setDisplaySize(larg, alt).setDepth(-10);
    const remendo = acesa ? cfg.forja.acesa : cfg.forja.apagada;
    if (remendo) this.add.image(...cfg.forja.em, remendo).setOrigin(0).setDepth(-9);
    const poligono = (p) => new Phaser.Geom.Polygon(p.flat());
    const chao = poligono(cfg.chao), buracos = cfg.buracos.map(poligono);
    this.livre = (x, y) => chao.contains(x / k, y / k) && !buracos.some((b) => b.contains(x / k, y / k));

    this.pontos = Object.entries(cfg.moradores).map(([quem, [mx, my]]) => {
      const x = mx * k, y = my * k, spr = this.add.image(x, y, quem).setOrigin(0.5, 1).setDepth(y);
      spr.setScale(cfg.alt / ALTURA * (quem === 'menina' ? 0.8 : 1));
      const p = { quem, x, y, spr, alt: spr.displayHeight };
      this.add.zone(x, y - p.alt / 2, 110, p.alt + 30).setInteractive({ useHandCursor: true }).setDepth(y)
        .on('pointerdown', (e, lx, ly, ev) => { ev.stopPropagation(); this.segurando = false; this.alvo = p; this.ir(p.x, p.y); });
      return p;
    });
    this.sinalizar();
    if (!acesa && cfg.mortos) this.anoitecer(larg, alt);

    const morador = this.pontos.find((p) => p.quem === n);
    const onde = morador ? this.junto(morador) : Array.isArray(n) && this.livre(...n) ? n : cfg.inicio.map((v) => v * k);
    this.passeio = new Caminhada(this, ...onde, { alt: cfg.alt, fila: cfg.alt / 2, vel: 0.24, livre: this.livre });
    this.enfileirar();
    jogo.grupo.slice(1).forEach((c) => this.passeio.juntar(c));
    // com a fila à direita, todos entram olhando para a esquerda, e não uns para os outros
    if (this.passeio.rastro[0].x > onde[0]) [this.passeio.lider, ...this.passeio.seguindo].forEach((u) => u.spr.setFlipX(true));
    this.cameras.main.setBounds(0, 0, larg, alt).startFollow(this.passeio.lider.spr, true, 0.12, 0.12);
    this.cameras.main.centerOn(...onde);

    const de = () => ({ de: 'Cidade', n: [Math.round(this.passeio.x), Math.round(this.passeio.y)] });
    [botao(this, 90, 50, 140, 60, 'Grupo', () => trocarCena(this, 'Grupo', de()), { tam: 26 }),
      botao(this, 250, 50, 160, 60, 'Mochila', () => trocarCena(this, 'Mochila', de()), { tam: 26 }),
      botao(this, L - 320, 50, 140, 60, 'Mapa', () => trocarCena(this, 'Mapa'), { tam: 26 }),
      botao(this, L - 90, 50, 140, 60, 'Início', () => trocarCena(this, 'Titulo'), { tam: 26 }), botaoSom(this, L - 205, 50),
      this.saldo = contador(this, 370, 50, 'moeda', jogo.moedas).setDepth(7000)].forEach(fixar);
    this.curso = acompanhar(this, emCurso());

    this.input.on('pointerdown', () => { this.segurando = true; this.alvo = null; this.ir(...this.tocado()); });
    this.input.on('pointerup', () => { this.segurando = false; });
  }

  // Ponto dourado em quem tem o que contar, pedir ou receber.
  sinalizar() {
    for (const p of this.pontos) {
      const tem = aOuvir(revelaDe(p.quem, jogo.brasas)) || missaoCom(p.quem);
      if (tem && !p.sinal) p.sinal = ponto(this, p.x, p.y - p.alt - 14).setDepth(6000);
      else if (!tem && p.sinal) { p.sinal.destroy(); p.sinal = null; }
    }
  }
  // De noite, os esqueletos vagam pela praça; não atacam.
  anoitecer(larg, alt) {
    this.add.rectangle(0, 0, larg, alt, 0x5f72cc).setOrigin(0).setDepth(5500).setBlendMode(Phaser.BlendModes.MULTIPLY);
    for (const [x, y] of this.cfg.mortos) {
      const casa = { x: x * this.cfg.escala, y: y * this.cfg.escala }, u = criarInimigo(this, 'skeleton-warrior', casa.x, casa.y, this.cfg.alt * INIMIGOS['skeleton-warrior'].alt / 120);
      u.spr.setDepth(casa.y);
      this.vagar(u, casa);
    }
  }
  vagar(u, casa) {
    this.time.delayedCall(700 + Math.random() * 2600, async () => {
      const ang = Math.random() * Math.PI * 2, x = casa.x + Math.cos(ang) * 110, y = casa.y + Math.sin(ang) * 60;
      if (this.saindo) return;
      if (this.livre(x, y)) await pular(this, u, x, y, 6, 900, true);
      this.vagar(u, casa);
    });
  }

  tocado() { const p = this.input.activePointer, w = this.cameras.main.getWorldPoint(p.x, p.y); return [w.x, w.y]; }

  // Ao lado do morador, do lado em que houver chão.
  junto(p) {
    for (const g of [90, 45, 135, 0, 180, -45, -135, -90]) {
      const x = p.x + Math.cos(g * Math.PI / 180) * 70, y = p.y + Math.sin(g * Math.PI / 180) * 70;
      if (this.livre(x, y)) return [x, y];
    }
    return [p.x, p.y];
  }
  // Ao entrar, a fila se forma para o lado em que ela cabe no chão.
  enfileirar() {
    const e = this.passeio, fim = e.fila * 3;
    const lado = [[0.8, 0.6], [-0.9, 0.4], [1, 0], [-1, 0], [0, 1], [0.7, -0.7], [-0.7, -0.7], [0, -1]]
      .find(([dx, dy]) => [1, 2, 3].every((i) => this.livre(e.x + dx * fim * i / 3, e.y + dy * fim * i / 3))) ?? [0, 0];
    e.rastro = Array.from({ length: 60 }, (_, i) => ({ x: e.x + lado[0] * (59 - i) * 4, y: e.y + lado[1] * (59 - i) * 4 }));
  }

  // Dá para ir em linha reta?
  reto(a, b) {
    const passos = Math.ceil(Math.hypot(b.x - a.x, b.y - a.y) / 6);
    for (let i = 1; i <= passos; i++) if (!this.livre(a.x + (b.x - a.x) * i / passos, a.y + (b.y - a.y) * i / passos)) return false;
    return true;
  }
  // Caminho até (x, y) contornando o que houver no meio: busca em largura numa grade, depois cortando as quinas. Se o ponto não é chão,
  // vai até a casa livre mais perto dele.
  caminho(x, y) {
    const eu = { x: this.passeio.x, y: this.passeio.y }, meta = { x, y };
    if (this.livre(x, y) && this.reto(eu, meta)) return [meta];
    const colunas = Math.ceil(L * this.cfg.escala / CASA), centro = (i) => ({ x: (i % colunas + 0.5) * CASA, y: (Math.floor(i / colunas) + 0.5) * CASA });
    const inicio = Math.floor(eu.y / CASA) * colunas + Math.floor(eu.x / CASA), veio = new Map([[inicio, null]]), fila = [inicio];
    let melhor = inicio, menor = Infinity;
    for (let f = 0; f < fila.length; f++) {
      const i = fila[f], c = centro(i), d = Math.hypot(c.x - x, c.y - y);
      if (d < menor) { menor = d; melhor = i; }
      for (const j of [i - 1, i + 1, i - colunas, i + colunas, i - colunas - 1, i - colunas + 1, i + colunas - 1, i + colunas + 1]) {
        if (veio.has(j) || j < 0 || Math.abs(j % colunas - i % colunas) > 1) continue;
        const q = centro(j);
        if (this.livre(q.x, q.y)) { veio.set(j, i); fila.push(j); }
      }
    }
    const pontos = this.livre(x, y) && this.reto(centro(melhor), meta) ? [meta] : [];
    for (let i = melhor; i !== null && i !== inicio; i = veio.get(i)) pontos.unshift(centro(i));
    const rota = [];
    for (let de = eu, i = 0; i < pontos.length; i++) {
      let j = pontos.length - 1;
      while (j > i && !this.reto(de, pontos[j])) j--;
      rota.push(de = pontos[j]);
      i = j;
    }
    return rota;
  }
  ir(x, y) {
    this.meta = [x, y];
    this.rumo = this.caminho(x, y);
    this.passeio.destino = this.rumo.shift() ?? null;
  }
  parar() { this.alvo = null; this.rumo = []; this.segurando = false; this.passeio.parar(); }

  // Um assunto por vez: primeiro o que revela a história, depois a missão, depois a fala de sempre. Quem tem loja a abre em seguida.
  async agir(p) {
    const { quem } = p, loja = lojaAberta(quem, jogo.brasas), revela = revelaDe(quem, jogo.brasas), nova = aOuvir(revela), missao = nova ? null : missaoCom(quem);
    if (loja && !nova && !missao) { trocarCena(this, 'Loja', { quem }); return; }
    this.falando = true;
    await conversar(this, nova ? REVELAM[revela] : missao?.falas ?? [[quem, falaDe(quem, jogo.brasas)]]);
    if (nova) ouvir(revela);
    const premio = missao && tratar(missao);
    this.sinalizar();
    this.curso.forEach((t) => t.destroy());
    this.curso = acompanhar(this, emCurso());
    if (premio) await this.premiar(p, premio);
    if (loja) { trocarCena(this, 'Loja', { quem }); return; }
    this.falando = false;
  }
  async premiar(p, { xp, moedas }) {
    tocar(this, 'item', 0.5);
    this.saldo.list[1].setText(String(jogo.moedas));
    const ganho = [texto(this, p.x, p.y - p.alt - 30, `+${xp} XP`, 34, { color: COR.ouro }), contador(this, p.x - 30, p.y - p.alt + 10, 'moeda', `+${moedas}`)];
    ganho.forEach((o) => o.setDepth(6500));
    this.tweens.add({ targets: ganho, y: '-=50', duration: 1300, ease: 'Quad.easeOut' });
    await espera(this, 1500);
    ganho.forEach((o) => o.destroy());
  }

  update(tempo, dt) {
    const eu = this.passeio;
    eu.acompanhar(dt);
    const acao = eu.acao();
    if (this.falando || this.saindo) return;
    if (eu.direcao()) { this.alvo = null; this.rumo = []; }
    const perto = this.alvo ?? (acao ? this.pontos.filter((p) => eu.dist(p) < PERTO + 25).sort((a, b) => eu.dist(a) - eu.dist(b))[0] : null);
    if (perto && eu.dist(perto) < PERTO + (acao ? 25 : 0)) {
      this.parar();
      eu.lider.spr.setFlipX(perto.x < eu.x);
      this.agir(perto);
      return;
    }
    // dedo arrastando: o grupo segue atrás dele
    const p = this.input.activePointer;
    if (this.segurando && p.isDown && p.getDistance() > 12) this.ir(...this.tocado());
    // troca de trecho antes de chegar, para o passo não parar em cada quina
    if (eu.destino && this.rumo.length && eu.dist(eu.destino) < 7) eu.destino = this.rumo.shift();
    eu.passo(dt);
    // raspou numa quina e parou no meio do caminho: procura de novo de onde está
    if (!eu.destino && this.rumo.length) this.ir(...this.meta);
  }
}
