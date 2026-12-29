// Um lugar da história: andar, conversar e ir até a luta que espera ali. Os lugares estão em LUGARES (dados.js).
import { LUGARES, AMANHECER, ETAPAS, ETAPA_FLORESTA, ETAPA_RUINAS, ETAPA_MINA, ETAPA_POS_MONTANHA, INIMIGOS } from '../dados.js';
import { CONVERSAS } from '../falas.js';
import { jogo, gancho, fimPendente, lugarAtual, FINS, aOuvir, ouvir, liberar, turmaCompleta, faltaMissao } from '../progresso.js';
import { REVELAM } from '../falas.js';
import { ponto } from '../pecas.js';
import { L, A, COR } from '../cores.js';
import { fundo, botao, conversar, trocarCena, entrar, tween, espera } from '../interface.js';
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
    if (n === ETAPA_POS_MONTANHA - 1 && jogo.etapa >= ETAPA_POS_MONTANHA) this.porGuardiao();

    if (ETAPAS[jogo.etapa]?.item && !jogo.itemContado) this.contar('item', 'itemContado');
    const fim = FINS.find((f) => f.chave === fimPendente());
    if (fim && n === fim.lugar) this.contar(fim.chave, fim.marca);
  }

  async contar(chave, marca) {
    if (chave === 'f7-fim') { // a brasa gira sozinha antes do terceiro balão
      await this.falar(CONVERSAS[chave].slice(0, 2));
      await this.girarBrasa();
      await this.falar(CONVERSAS[chave].slice(2));
    } else await this.falar(chave);
    gancho.contar(marca);
  }
  // A 4ª brasa sobe acima do grupo, dá voltas e para apontando para o norte, onde fica a Cidade Arcana no mapa.
  async girarBrasa() {
    this.parar(); this.falando = true;
    const { x, y } = this.passeio, meio = { x, y: y - 190 }, brasa = this.add.sprite(x, y - 80, 'fx-brasa-1').setOrigin(0.5, 0.72).setScale(0.4).setDepth(6500).play({ key: 'fx-brasa', repeat: -1 });
    const volta = { a: 0 };
    await tween(this, { targets: brasa, y: meio.y, scale: 0.55, duration: 400, ease: 'Sine.easeOut' });
    await tween(this, { targets: volta, a: Math.PI * 6, duration: 1500, ease: 'Cubic.easeOut', onUpdate: () => brasa.setPosition(meio.x + Math.sin(volta.a) * 46, meio.y - (1 - Math.cos(volta.a)) * 12).setAngle(volta.a * 180 / Math.PI) });
    await tween(this, { targets: brasa, angle: 0, y: meio.y - 40, duration: 500, ease: 'Sine.easeIn' });
    await espera(this, 300);
    await tween(this, { targets: brasa, alpha: 0, duration: 250 });
    brasa.destroy();
    this.falando = false;
  }
  // O Golem Glacial depois de vencido: de pé no lugar dele, de costas para a serra, sem luta.
  porGuardiao() {
    const [x, y] = this.lugar.saida;
    this.guardiao = criarInimigo(this, 'glacial-golem', x, y + 40, INIMIGOS['glacial-golem'].alt * 0.95);
  }

  // Distância até o ponto. Nos inimigos, até o corpo mais perto, sem contar a largura que passa de um herói: o grupo para antes, e não em cima.
  longe(p) {
    const eu = this.passeio;
    if (!p.corpos) return eu.dist(p);
    return Math.min(...p.corpos.map((c) => Math.hypot(Math.max(0, Math.abs(c.x - eu.x) - c.folga), c.y - eu.y)));
  }
  tocavel(p) {
    if (p.tocavel) return;
    p.tocavel = true;
    this.add.zone(p.x, p.y - p.alt / 2, p.larg ?? 130, p.alt + 30).setInteractive({ useHandCursor: true })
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
    // `meia`: meia largura da figura, perto de 0,6 da altura na arte
    const corpos = lista.map((t, i) => {
      const cx = x + (i - (lista.length - 1) / 2) * (emPe(t) ? 95 : 75), cy = y + (i % 2) * 34, a = INIMIGOS[t].alt * (emPe(t) ? 0.95 : 0.8);
      criarInimigo(this, t, cx, cy, a);
      return { x: cx, y: cy, meia: a * 0.6, folga: Math.max(0, a * 0.6 - 40) };
    });
    // a seta passa por cima de quem for alto
    const alt = Math.max(110, ...lista.map((t) => INIMIGOS[t].alt * (emPe(t) ? 0.95 : 0.8)));
    // toca-se em qualquer um deles, e não só no meio: tocar no da ponta levava o grupo para cima dele
    const larg = Math.max(130, 2 * Math.max(...corpos.map((c) => Math.abs(c.x - x) + c.meia)));
    const p = { x, y, alt, larg, corpos, falta: () => true, agir: () => this.lutar() };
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
    const perto = this.alvo ?? (acao ? this.pontos.filter((p) => p.falta() && this.longe(p) < PERTO + 25).sort((a, b) => this.longe(a) - this.longe(b))[0] : null);
    if (perto && this.longe(perto) < PERTO + (acao ? 25 : 0)) {
      this.parar();
      eu.lider.spr.setFlipX(perto.x < eu.x);
      perto.spr?.setFlipX(eu.x < perto.x);
      perto.agir();
      return;
    }
    eu.passo(dt);
  }
}
