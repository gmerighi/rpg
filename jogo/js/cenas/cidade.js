// As cidades: andar entre os moradores, conversar, pegar missão e entrar nas lojas. Chão e posições em CIDADES (cidades.js).
import { INIMIGOS, lutaSolta } from '../dados.js';
import { CIDADES, LOJAS, lojaAberta } from '../cidades.js';
import { jogo, aOuvir, ouvir, missaoCom, tratar, emCurso, bandosEm, repeteDe, infestar, lutaDaqui } from '../progresso.js';
import { REVELAM, conversaDe, revelaDe } from '../falas.js';
import { L, A, COR } from '../cores.js';
import { botao, conversar, trocarCena, entrar, texto, espera } from '../interface.js';
import { contador, ponto, acompanhar } from '../pecas.js';
import { criarHeroi, criarInimigo, pular } from '../combate.js';
import { Caminhada } from '../andar.js';
import { fixar } from './mapa.js';
import { clima, tocar, botaoSom } from '../som.js';
import { explorar } from '../partidas.js';
import { Vida } from '../vida.js';

const PERTO = 95, CASA = 20; // PERTO: distância para falar; CASA: lado da grade em que se procura o caminho
const ALTURA = 288; // altura do adulto na arte dos moradores
const ENCOSTA = 55, FOLGA = 5000, LARGADA = 120; // px até o bando pegar; ms sem pegar depois da fuga; px para se afastar de quem já estava perto ao entrar
const MEMBROS = [[0, 0], [-34, -16], [32, -12]]; // onde fica cada um em volta do primeiro do bando
const fugidos = new Map(); // `cidade:n` -> quando se fugiu do bando

// A luta contra o bando `n` da cidade, com o grupo em `onde` (o título a remonta para retomar).
export const lutaDoBando = (cidade, n, onde, guardada) => ({
  solta: { ...(guardada ? lutaSolta(guardada.grupo, cidade, guardada) : lutaDaqui(CIDADES[cidade].bandos[n].grupo, cidade)), bando: { cidade, n } }, n, cidade, onde,
  aoFugir: () => fugidos.set(`${cidade}:${n}`, Date.now()),
});

export class Cidade extends Phaser.Scene {
  constructor() { super('Cidade'); }

  // `cidade`: em qual se está; sem ela, a da última visita. `n`: morador de cuja loja se está saindo, ou o ponto [x, y] onde o grupo estava;
  // sem ele, o portão.
  create({ n, cidade = this.qual ?? 'vila' } = {}) {
    entrar(this);
    explorar();
    this.qual = cidade;
    if (cidade === 'montanha') infestar(); // só começa com o nível e os chefes da Mina de pé (progresso.js)
    const cfg = this.cfg = CIDADES[cidade], acesa = jogo.brasas >= cfg.forja.brasa;
    clima(this, acesa ? 'forja' : cidade === 'vila' ? 'misterio' : cidade);
    this.alvo = null; this.falando = false; this.segurando = false; this.rumo = [];
    const k = cfg.escala, larg = L * k, alt = A * k;
    this.add.image(0, 0, cfg.arte).setOrigin(0).setDisplaySize(larg, alt).setDepth(-10);
    const remendo = acesa ? cfg.forja.acesa : cfg.forja.apagada;
    if (remendo) this.add.image(...cfg.forja.em, remendo).setOrigin(0).setDepth(-9);
    const poligono = (p) => new Phaser.Geom.Polygon(p.flat());
    const vizinhos = cfg.vizinhos && jogo.brasas >= cfg.vizinhos.brasas ? cfg.vizinhos : null;
    const chao = poligono(cfg.chao), buracos = [...cfg.buracos, ...(vizinhos ? [vizinhos.buraco] : [])].map(poligono);
    this.livre = (x, y) => chao.contains(x / k, y / k) && !buracos.some((b) => b.contains(x / k, y / k));

    if (vizinhos) {
      const [desenho, tx, ty, alto] = vizinhos.tenda, tenda = this.add.image(tx * k, ty * k, desenho).setOrigin(0.5, 1).setDepth(ty * k);
      tenda.setScale(alto / tenda.height);
    }
    this.pontos = Object.entries({ ...cfg.moradores, ...vizinhos?.moradores }).map(([quem, [mx, my]]) => {
      const x = mx * k, y = my * k, spr = this.add.image(x, y, quem).setOrigin(0.5, 1).setDepth(y);
      spr.setScale(cfg.alt / ALTURA * (quem === 'menina' ? 0.8 : 1));
      return this.tocavel({ quem, x, y, spr, alt: spr.displayHeight });
    });
    if (!acesa && cfg.bandos) this.anoitecer(larg, alt);
    this.bandos = bandosEm(cidade).map((b) => this.porBando(b));

    const morador = this.pontos.find((p) => p.quem === n);
    const onde = morador ? this.junto(morador) : Array.isArray(n) && this.livre(...n) ? n : cfg.inicio.map((v) => v * k);
    this.passeio = new Caminhada(this, ...onde, { alt: cfg.alt, fila: cfg.alt / 2, vel: 0.24, livre: this.livre, quem: jogo.grupo[0] });
    this.enfileirar();
    if (acesa && cfg.chega && !jogo.liberados.includes(cfg.chega.quem)) {
      const { quem, em } = cfg.chega, [x, y] = em.map((v) => v * k), u = criarHeroi(this, quem, x, y, this.passeio.altura(quem));
      u.spr.setDepth(y);
      this.pontos.push(this.tocavel({ quem, x, y, u, spr: u.spr, alt: this.passeio.altura(quem) }));
    }
    this.sinalizar();
    this.vida = new Vida(this);
    jogo.grupo.slice(1).forEach((c) => this.passeio.juntar(c));
    // com a fila à direita, todos entram olhando para a esquerda, e não uns para os outros
    if (this.passeio.rastro[0].x > onde[0]) [this.passeio.lider, ...this.passeio.seguindo].forEach((u) => u.spr.setFlipX(true));
    this.cameras.main.setBounds(0, 0, larg, alt).startFollow(this.passeio.lider.spr, true, 0.12, 0.12);
    this.cameras.main.centerOn(...onde);
    // quem já está encostado ao abrir a cidade não dispara: é preciso sair de perto primeiro
    this.trava = this.bandos.filter((b) => this.passeio.dist(b) < LARGADA);
    this.cacado = null; // o bando tocado

    const de = () => ({ de: 'Cidade', n: [Math.round(this.passeio.x), Math.round(this.passeio.y)] });
    [botao(this, 90, 50, 140, 60, 'Grupo', () => trocarCena(this, 'Grupo', de()), { tam: 26 }),
      botao(this, 250, 50, 160, 60, 'Mochila', () => trocarCena(this, 'Mochila', de()), { tam: 26 }),
      botao(this, L - 320, 50, 140, 60, 'Mapa', () => trocarCena(this, 'Mapa'), { tam: 26 }),
      botao(this, L - 90, 50, 140, 60, 'Início', () => trocarCena(this, 'Titulo'), { tam: 26 }), botaoSom(this, L - 205, 50),
      this.saldo = contador(this, 370, 50, 'moeda', jogo.moedas).setDepth(7000)].forEach(fixar);
    this.curso = acompanhar(this, emCurso(this.qual));

    this.input.on('pointerdown', () => {
      const [x, y] = this.tocado();
      this.segurando = true; this.alvo = null;
      this.cacado = this.bandos.find((b) => Math.abs(x - b.x) < 65 && y > b.y - 90 && y < b.y + 20) ?? null;
      this.ir(...(this.cacado ? [this.cacado.x, this.cacado.y] : [x, y]));
    });
    this.input.on('pointerup', () => { this.segurando = false; });
  }

  // Tocar em quem está na cidade leva o grupo até lá e abre a conversa.
  tocavel(p) {
    p.zona = this.add.zone(p.x, p.y - p.alt / 2, 110, p.alt + 30).setInteractive({ useHandCursor: true }).setDepth(p.y)
      .on('pointerdown', (e, lx, ly, ev) => { ev.stopPropagation(); this.segurando = false; this.alvo = p; this.ir(p.x, p.y); });
    return p;
  }
  // Ponto dourado em quem tem o que contar, pedir ou receber.
  sinalizar() {
    for (const p of this.pontos) {
      const tem = aOuvir(revelaDe(p.quem, jogo.brasas, jogo.ouvidas)) || missaoCom(p.quem);
      if (tem && !p.sinal) p.sinal = ponto(this, p.x, p.y - p.alt - 14).setDepth(6000);
      else if (!tem && p.sinal) { p.sinal.destroy(); p.sinal = null; }
    }
  }
  // Cidade tomada é noite até a forja acender.
  anoitecer(larg, alt) {
    this.add.rectangle(0, 0, larg, alt, 0x5f72cc).setOrigin(0).setDepth(5500).setBlendMode(Phaser.BlendModes.MULTIPLY);
  }
  porBando({ em: [ax, ay], grupo, i }) {
    const casa = { x: ax * this.cfg.escala, y: ay * this.cfg.escala };
    const membros = grupo.map((t, k) => {
      const [dx, dy] = MEMBROS[k], u = criarInimigo(this, t, casa.x + dx, casa.y + dy, this.cfg.alt * INIMIGOS[t].alt / 120);
      u.spr.setDepth(casa.y + dy);
      return u;
    });
    const s = { i, casa, membros, get x() { return membros[0].spr.x; }, get y() { return membros[0].spr.y; } };
    this.rondar(s);
    return s;
  }
  // De tempos em tempos, o bando anda junto para outro ponto em volta do dele.
  rondar(s) {
    this.time.delayedCall(700 + Math.random() * 2600, async () => {
      const ang = Math.random() * Math.PI * 2, x = s.casa.x + Math.cos(ang) * 60, y = s.casa.y + Math.sin(ang) * 35;
      if (this.saindo) return;
      if (this.livre(x, y)) await Promise.all(s.membros.map((u, k) => pular(this, u, x + MEMBROS[k][0], y + MEMBROS[k][1], 6, 900, true)));
      this.rondar(s);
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
    const inicio = Math.floor(eu.y / CASA) * colunas + Math.floor(eu.x / CASA), veio = new Map([[inicio, null]]), fila = [inicio], ocultas = [];
    let melhor = inicio, menor = Infinity;
    for (let f = 0; f < fila.length; f++) {
      const i = fila[f], c = centro(i), d = Math.hypot(c.x - x, c.y - y);
      if (d < menor) { menor = d; melhor = i; }
      for (const j of [i - 1, i + 1, i - colunas, i + colunas, i - colunas - 1, i - colunas + 1, i + colunas - 1, i + colunas + 1]) {
        if (veio.has(j) || j < 0 || Math.abs(j % colunas - i % colunas) > 1) continue;
        const q = centro(j);
        if (!this.livre(q.x, q.y)) continue;
        if (i === inicio && !this.reto(eu, q)) ocultas.push(j); else { veio.set(j, i); fila.push(j); }
      }
      // sair por uma casa que não está à vista, atrás de uma quina, só para onde não se chega pelas outras
      if (f === fila.length - 1) for (const j of ocultas.splice(0)) if (!veio.has(j)) { veio.set(j, inicio); fila.push(j); }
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
  parar() { this.alvo = this.cacado = null; this.rumo = []; this.segurando = false; this.passeio.parar(); }

  // Um assunto por vez: primeiro o que revela a história, depois a missão, depois a fala de sempre. Quem tem loja a abre em seguida.
  async agir(p) {
    const { quem } = p, fechada = bandosEm(this.qual).length > 0 && LOJAS[quem]?.tipo !== 'descanso'; // cidade tomada: só a estalagem atende
    const loja = !fechada && lojaAberta(quem, jogo.brasas), revela = revelaDe(quem, jogo.brasas, jogo.ouvidas), nova = aOuvir(revela), missao = nova ? null : missaoCom(quem);
    if (loja && !nova && !missao) { trocarCena(this, 'Loja', { quem }); return; }
    this.falando = true;
    await conversar(this, nova ? REVELAM[revela] : missao?.falas ?? (p.u ? [[quem, repeteDe(quem)]] : conversaDe(quem, jogo.brasas, jogo.infesta)));
    if (nova) ouvir(revela);
    const premio = missao && tratar(missao);
    this.sinalizar();
    this.curso.forEach((t) => t.destroy());
    this.curso = acompanhar(this, emCurso(this.qual));
    if (premio) await this.premiar(p, premio);
    if (premio && p.u) this.entra(p);
    if (loja) { trocarCena(this, 'Loja', { quem }); return; }
    this.falando = false;
  }
  // O herói da praça, com a missão entregue: entra na fila ou, com o grupo cheio, vai esperar na taverna.
  entra(p) {
    this.pontos = this.pontos.filter((o) => o !== p);
    p.sinal?.destroy(); p.zona.destroy();
    if (jogo.grupo.includes(p.quem)) this.passeio.juntar(p.quem, p.u); else p.u.spr.destroy();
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
    if (!this.saindo) this.vida.passar(dt);
    if (this.falando || this.saindo) return;
    if (eu.direcao()) { this.alvo = this.cacado = null; this.rumo = []; }
    const perto = this.alvo ?? (acao ? this.pontos.filter((p) => eu.dist(p) < PERTO + 25).sort((a, b) => eu.dist(a) - eu.dist(b))[0] : null);
    if (perto && eu.dist(perto) < PERTO + (acao ? 25 : 0)) {
      this.parar();
      eu.lider.spr.setFlipX(perto.x < eu.x);
      this.agir(perto);
      return;
    }
    const bando = this.bandos.find((b) => eu.dist(b) < ENCOSTA && (b === this.cacado || !this.trava.includes(b))
      && !(Date.now() - fugidos.get(`${this.qual}:${b.i}`) < FOLGA));
    if (bando) {
      const onde = [Math.round(eu.x), Math.round(eu.y)];
      this.parar();
      trocarCena(this, 'Turnos', lutaDoBando(this.qual, bando.i, onde));
      return;
    }
    this.trava = this.trava.filter((b) => eu.dist(b) < LARGADA);
    // dedo arrastando: o grupo segue atrás dele
    const p = this.input.activePointer;
    if (this.segurando && p.isDown && p.getDistance() > 12) this.ir(...this.tocado());
    // troca de trecho antes de chegar, para o passo não parar em cada quina
    if (eu.destino && this.rumo.length && eu.dist(eu.destino) < 7) eu.destino = this.rumo.shift();
    eu.passo(dt, true);
    // raspou numa quina e parou no meio do caminho: procura de novo de onde está
    if (!eu.destino && this.rumo.length) this.ir(...this.meta);
  }
}
