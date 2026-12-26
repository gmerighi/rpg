// Um lugar da história: andar, conversar e ir até a luta que espera ali. Os lugares estão em LUGARES (dados.js).
import { LUGARES, AMANHECER, ETAPAS, ETAPA_FLORESTA, ETAPA_RUINAS, ETAPA_MINA, INIMIGOS } from '../dados.js';
import { jogo, gancho, fimPendente, lugarAtual, FINS, aOuvir, ouvir, liberar, turmaCompleta, faltaMissao } from '../progresso.js';
import { REVELAM } from '../falas.js';
import { ponto } from '../pecas.js';
import { L, A, COR } from '../cores.js';
import { fundo, botao, conversar, trocarCena, entrar } from '../interface.js';
import { criarHeroi, criarInimigo } from '../combate.js';
import { Caminhada } from '../andar.js';
import { clima, botaoSom } from '../som.js';
import { explorar } from '../partidas.js';

const PERTO = 95;
const COVEIRA = { lugar: ETAPA_RUINAS + 2, x: 290, y: 425 }; // à esquerda, fora do caminho até os esqueletos
const emPe = (t) => INIMIGOS[t].corpo; // goblins, esqueletos, orcs e golens: mais altos e mais afastados que os slimes

export class Vila extends Phaser.Scene {
  constructor() { super('Vila'); }

  // `n`: lugar visitado ('fim' = a vila ao amanhecer); sem ele, o de onde a história está.
  create({ n = lugarAtual() } = {}) {
    entrar(this);
    explorar();
    this.alvo = null; this.falando = false; this.n = n;
    const amanhecer = n === 'fim';
    clima(this, n >= ETAPA_MINA ? 'mina' : n >= ETAPA_RUINAS ? 'ruinas' : n >= ETAPA_FLORESTA ? 'floresta' : amanhecer || jogo.brasas ? 'forja' : 'misterio');
    botaoSom(this, L - 205, 50);
    const lugar = this.lugar = amanhecer ? AMANHECER : LUGARES[n];
    // acabada a fase 1, os lugares dela ficam com a luz do amanhecer
    fundo(this, lugar.fundo, n < ETAPA_FLORESTA && jogo.etapa >= ETAPA_FLORESTA ? AMANHECER.tom : lugar.tom);
    const chao = new Phaser.Geom.Polygon(lugar.chao.flat());
    this.passeio = new Caminhada(this, ...lugar.inicio, {
      alt: 125, fila: 62, vel: 0.24, quem: jogo.grupo[0], livre: (x, y) => x > 60 && x < L - 60 && y > 150 && y < A - 20 && chao.contains(x, y),
    });
    this.pontos = Object.entries(LUGARES[0].pessoas).filter(([cls]) => !jogo.liberados.includes(cls)).map(([cls, [x, y]]) => {
      const u = criarHeroi(this, cls, x, y, this.passeio.altura(cls));
      u.spr.setFlipX(x > lugar.inicio[0]);
      return { x, y, u, alt: u.alt, spr: u.spr, falta: () => !jogo.liberados.includes(cls), agir: () => this.chamar(cls) };
    });
    jogo.grupo.slice(1).forEach((cls) => this.passeio.juntar(cls));

    this.seta = this.add.triangle(0, 0, 0, 0, 30, 0, 15, 22, COR.ouroN).setStrokeStyle(3, COR.noite).setDepth(6000);
    botao(this, 90, 50, 140, 60, 'Grupo', () => trocarCena(this, 'Grupo', { de: 'Vila', n }), { tam: 26 });
    this.bMapa = botao(this, 245, 50, 140, 60, 'Mapa', () => trocarCena(this, 'Mapa'), { tam: 26 });
    botao(this, L - 90, 50, 140, 60, 'Início', () => trocarCena(this, 'Titulo'), { tam: 26 });
    this.bVila = botao(this, 400, 50, 140, 60, 'Vila', () => trocarCena(this, 'Cidade', { cidade: 'vila' }), { tam: 26 });
    this.input.on('pointerdown', (p) => { this.alvo = null; this.passeio.destino = { x: p.x, y: p.y }; });
    this.porInimigos();
    this.pontos.forEach((p) => this.tocavel(p));
    if (n === COVEIRA.lugar) this.porCoveira();

    if (ETAPAS[jogo.etapa]?.item && !jogo.itemContado) this.contar('item', 'itemContado');
    const fim = FINS.find((f) => f.chave === fimPendente());
    if (fim && n === fim.lugar) this.contar(fim.chave, fim.marca);
  }

  async contar(chave, marca) { await this.falar(chave); gancho.contar(marca); }

  tocavel(p) {
    if (p.tocavel) return;
    p.tocavel = true;
    this.add.zone(p.x, p.y - p.alt / 2, 130, p.alt + 30).setInteractive({ useHandCursor: true })
      .on('pointerdown', (e, lx, ly, ev) => { if (!p.falta()) return; ev.stopPropagation(); this.alvo = p; this.passeio.destino = { x: p.x, y: p.y }; });
  }

  // Com o grupo completo, abre o mapa e os inimigos da etapa esperam na saída.
  porInimigos() {
    const completo = turmaCompleta();
    this.bMapa.setVisible(completo);
    this.bVila.setVisible(completo && jogo.etapa === 0);
    const etapa = ETAPAS[jogo.etapa];
    if (!completo || !etapa || this.n !== etapa.lugar || faltaMissao()) return; // sem o mapa, o chefe não se acha
    const [x, y] = this.lugar.saida;
    const lista = etapa.chefe ? [etapa.chefe.tex] : etapa.luta.inimigos;
    lista.forEach((t, i) => criarInimigo(this, t, x + (i - (lista.length - 1) / 2) * (emPe(t) ? 95 : 75), y + (i % 2) * 34, INIMIGOS[t].alt * (emPe(t) ? 0.95 : 0.8)));
    // a seta passa por cima de quem for alto
    const alt = Math.max(110, ...lista.map((t) => INIMIGOS[t].alt * (emPe(t) ? 0.95 : 0.8)));
    const p = { x, y, alt, falta: () => true, agir: () => this.lutar() };
    this.pontos.push(p);
    this.tocavel(p);
  }

  // Mora nas Ruínas e conversa sempre que se toca nela; a seta não aponta para ela.
  porCoveira() {
    const { x, y } = COVEIRA, nome = jogo.brasas >= 2 ? 'coveira2' : 'coveira1';
    const spr = this.add.image(x, y, 'coveira').setOrigin(0.5, 1).setDepth(y).setScale(this.passeio.alt / 96 / 3); // a mesma escala dos moradores na vila de dia
    const sinal = aOuvir(nome) ? ponto(this, x, y - spr.displayHeight - 14).setDepth(6000) : null;
    const agir = async () => { await this.falar(REVELAM[nome]); ouvir(nome); sinal?.destroy(); };
    const p = { x, y, spr, alt: spr.displayHeight, opcional: true, falta: () => true, agir };
    this.pontos.push(p);
    this.tocavel(p);
  }

  async falar(chave) {
    this.parar(); this.falando = true;
    await conversar(this, chave);
    this.falando = false;
  }
  async chamar(cls) {
    await this.falar(cls);
    if (jogo.liberados.includes(cls)) return;
    const { u } = this.pontos.find((p) => p.u?.cls === cls);
    if (liberar(cls)) this.passeio.juntar(cls, u);
    else u.spr.destroy(); // grupo cheio: vai esperar na taverna
    this.porInimigos();
  }
  async lutar() {
    const { chefe, conversa } = ETAPAS[jogo.etapa];
    await this.falar(conversa);
    trocarCena(this, chefe ? 'Tatico' : 'Turnos');
  }
  parar() { this.alvo = null; this.passeio.parar(); }

  update(tempo, dt) {
    const eu = this.passeio, prox = this.pontos.find((p) => p.falta() && !p.opcional);
    this.seta.setVisible(!!prox && !this.falando);
    if (prox) this.seta.setPosition(prox.x, prox.y - prox.alt - 34 + Math.sin(tempo / 200) * 6);
    eu.acompanhar(dt);
    const acao = eu.acao();
    if (this.falando || this.saindo) return;
    if (eu.direcao()) this.alvo = null;
    const perto = this.alvo ?? (acao ? this.pontos.filter((p) => p.falta() && eu.dist(p) < PERTO + 25).sort((a, b) => eu.dist(a) - eu.dist(b))[0] : null);
    if (perto && eu.dist(perto) < PERTO + (acao ? 25 : 0)) {
      this.parar();
      eu.lider.spr.setFlipX(perto.x < eu.x);
      perto.spr?.setFlipX(eu.x < perto.x);
      perto.agir();
      return;
    }
    eu.passo(dt);
  }
}
