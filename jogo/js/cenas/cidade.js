// A vila de dia: andar entre os moradores, conversar e entrar nas lojas. Chão e posições em CIDADE (dados.js).
import { CIDADE } from '../dados.js';
import { jogo, aOuvir, ouvir } from '../progresso.js';
import { REVELAM, falaDe } from '../falas.js';
import { L } from '../cores.js';
import { botao, conversar, trocarCena, entrar } from '../interface.js';
import { contador, ponto } from '../pecas.js';
import { Caminhada } from '../andar.js';
import { fixar } from './mapa.js';
import { clima, botaoSom } from '../som.js';
import { explorar } from '../partidas.js';

const PERTO = 95, CASA = 20; // PERTO: distância para falar; CASA: lado da grade em que se procura o caminho
const ALTURA = 1 / 3; // da arte do morador para a tela: o adulto fica com perto de 96 px
const LOJAS = ['taverneira', 'mercadora', 'maga', 'aprendiz']; // o aprendiz só atende com a forja acesa

export class Cidade extends Phaser.Scene {
  constructor() { super('Cidade'); }

  // `n`: morador de cuja loja se está saindo, ou o ponto [x, y] onde o grupo estava; sem ele, o portão.
  create({ n } = {}) {
    entrar(this);
    explorar();
    clima(this, jogo.brasas ? 'forja' : 'misterio');
    this.alvo = null; this.falando = false; this.segurando = false; this.rumo = [];
    const k = CIDADE.escala, larg = L * k, alt = 720 * k;
    this.add.image(0, 0, 'vila').setOrigin(0).setDepth(-10);
    if (!jogo.brasas) this.add.image(...CIDADE.forja, 'vila-forja-apagada').setOrigin(0).setDepth(-9);
    const poligono = (p) => new Phaser.Geom.Polygon(p.flat());
    const chao = poligono(CIDADE.chao), buracos = CIDADE.buracos.map(poligono);
    this.livre = (x, y) => chao.contains(x / k, y / k) && !buracos.some((b) => b.contains(x / k, y / k));

    this.pontos = Object.entries(CIDADE.moradores).map(([quem, [mx, my]]) => {
      const x = mx * k, y = my * k, spr = this.add.image(x, y, quem).setOrigin(0.5, 1).setDepth(y);
      spr.setScale(ALTURA * (quem === 'menina' ? 0.8 : 1));
      const p = { quem, x, y, spr, alt: spr.displayHeight };
      if (aOuvir(quem)) p.sinal = ponto(this, x, y - p.alt - 14).setDepth(6000); // tem o que contar
      this.add.zone(x, y - p.alt / 2, 110, p.alt + 30).setInteractive({ useHandCursor: true }).setDepth(y)
        .on('pointerdown', (e, lx, ly, ev) => { ev.stopPropagation(); this.segurando = false; this.alvo = p; this.ir(p.x, p.y); });
      return p;
    });

    const morador = this.pontos.find((p) => p.quem === n);
    const onde = morador ? this.junto(morador) : Array.isArray(n) && this.livre(...n) ? n : CIDADE.inicio.map((v) => v * k);
    this.passeio = new Caminhada(this, ...onde, { alt: 96, fila: 48, vel: 0.24, livre: this.livre });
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
      contador(this, 370, 50, 'moeda', jogo.moedas).setDepth(7000)].forEach(fixar);

    this.input.on('pointerdown', () => { this.segurando = true; this.alvo = null; this.ir(...this.tocado()); });
    this.input.on('pointerup', () => { this.segurando = false; });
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
    const colunas = Math.ceil(L * CIDADE.escala / CASA), centro = (i) => ({ x: (i % colunas + 0.5) * CASA, y: (Math.floor(i / colunas) + 0.5) * CASA });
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

  async agir(p) {
    const loja = LOJAS.includes(p.quem) && (p.quem !== 'aprendiz' || jogo.brasas > 0), nova = aOuvir(p.quem);
    if (loja && !nova) { trocarCena(this, 'Loja', { quem: p.quem }); return; }
    this.falando = true;
    await conversar(this, nova ? REVELAM[p.quem] : [[p.quem, falaDe(p.quem, jogo.brasas)]]);
    if (nova) { ouvir(p.quem); p.sinal.destroy(); }
    if (loja) { trocarCena(this, 'Loja', { quem: p.quem }); return; } // a loja abre em seguida
    this.falando = false;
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
