// Mapa-múndi: viajar entre os lugares da história e enfrentar os slimes que andam soltos, para ganhar nível e armas.
// Regiões, estradas, lugares e slimes estão em dados/mapa.json, que também desenha a arte (ferramentas/mapa_mundi.py).
import { INIMIGOS, lutaSolta } from '../dados.js';
import { jogo, salvar, ETAPA_FIM } from '../progresso.js';
import { L, A, COR } from '../cores.js';
import { texto, botao, trocarCena, entrar } from '../interface.js';
import { criarInimigo, pular } from '../combate.js';
import { Caminhada } from '../andar.js';
import { clima, botaoSom } from '../som.js';

const VOLTA = 45000; // ms até o grupo de slimes vencido reaparecer
const RONDA = 85; // até onde o slime se afasta do ponto dele, em px
const vencidos = new Map(); // índice do grupo -> quando foi vencido (só nesta sessão)

export class Mapa extends Phaser.Scene {
  constructor() { super('Mapa'); }

  create() {
    entrar(this);
    const m = this.cache.json.get('mapa'), final = jogo.etapa === ETAPA_FIM;
    clima(this, final ? 'forja' : 'misterio');
    this.add.image(0, 0, 'mapa').setOrigin(0).setDisplaySize(m.largura, m.altura).setDepth(-10);
    const abertas = m.regioes.filter((r) => r.aberta).map((r) => new Phaser.Geom.Polygon(r.terra.flat()));
    const livre = (x, y) => abertas.some((p) => p.contains(x, y));
    this.livre = livre;
    this.lugares = m.lugares.map(([x, y], i) => ({ x, y, i, aberto: i <= jogo.etapa }));
    for (const r of m.regioes) {
      const [x, y] = r.cidade;
      if (!r.aberta) this.add.image(x, y, `cidade-mapa-${r.id}`).setScale(0.9).setDepth(0);
      texto(this, x, y + 88, r.nome, 26, { titulo: true, color: r.aberta ? COR.ouro : '#a79c94' }).setDepth(1);
    }
    for (const p of this.lugares) {
      const im = this.add.image(p.x, p.y, `lugar-mapa-${p.i}`).setScale(p.i ? 0.62 : 0.9).setDepth(0);
      if (!p.aberto) im.setTint(0x5a5a6a);
      else im.setInteractive({ useHandCursor: true }).on('pointerdown', (e, lx, ly, ev) => { ev.stopPropagation(); this.segurando = false; this.passeio.destino = { x: p.x, y: p.y }; this.rumo = p; });
    }

    const guardado = jogo.mapa && livre(...jogo.mapa) ? jogo.mapa : m.lugares[0];
    this.passeio = new Caminhada(this, ...guardado, { alt: 66, fila: 34, vel: 0.21, livre });
    jogo.grupo.slice(1).forEach((c) => this.passeio.juntar(c));
    this.rumo = null;

    const agora = Date.now();
    this.soltos = [];
    m.slimes.forEach((s, i) => { if (agora - (vencidos.get(i) ?? 0) > VOLTA) this.soltar(s, i); });
    // quem já está encostado ao abrir o mapa não dispara: é preciso sair de perto primeiro
    this.trava = [...this.lugares.filter((p) => p.aberto), ...this.soltos].filter((p) => this.passeio.dist(p) < 120);

    this.seta = this.add.triangle(0, 0, 0, 0, 30, 0, 15, 22, COR.ouroN).setStrokeStyle(3, COR.noite).setDepth(6000);
    this.cameras.main.setBounds(0, 0, m.largura, m.altura).startFollow(this.passeio.lider.spr, true, 0.12, 0.12);
    this.cameras.main.centerOn(...guardado);
    const fixos = [botao(this, 90, 50, 140, 60, 'Grupo', () => this.sair('Grupo', { de: 'Mapa' }), { tam: 26 }),
      botao(this, L - 90, 50, 140, 60, 'Início', () => this.sair('Titulo'), { tam: 26 }), botaoSom(this, L - 205, 50)];
    // o clique dos filhos segue o fator de rolagem de cada um, e não só o do conjunto
    for (const ct of fixos) { ct.setScrollFactor(0); ct.list.forEach((o) => o.setScrollFactor(0)); }

    this.segurando = false;
    this.input.on('pointerdown', () => { this.segurando = true; this.rumo = null; });
    this.input.on('pointerup', () => { this.segurando = false; });
  }

  soltar({ em: [x, y], grupo }, i) {
    const maior = grupo.reduce((a, b) => (INIMIGOS[b].vida > INIMIGOS[a].vida ? b : a));
    const u = criarInimigo(this, maior, x, y, 40 + grupo.length * 7);
    const s = { u, i, grupo, casa: { x, y }, get x() { return u.spr.x; }, get y() { return u.spr.y; } };
    this.soltos.push(s);
    this.rondar(s);
  }
  // De tempos em tempos, o slime dá um pulo para outro ponto em volta da casa dele.
  rondar(s) {
    this.time.delayedCall(900 + Math.random() * 2200, async () => {
      const ang = Math.random() * Math.PI * 2, d = Math.random() * RONDA, x = s.casa.x + Math.cos(ang) * d, y = s.casa.y + Math.sin(ang) * d * 0.7;
      if (this.saindo) return;
      if (this.livre(x, y)) await pular(this, s.u, x, y, 26, 380, true);
      this.rondar(s);
    });
  }

  sair(cena, dados) {
    this.passeio.parar();
    jogo.mapa = [Math.round(this.passeio.x), Math.round(this.passeio.y)];
    salvar();
    trocarCena(this, cena, dados);
  }

  update(tempo, dt) {
    const eu = this.passeio, prox = jogo.etapa < ETAPA_FIM ? this.lugares[jogo.etapa] : null;
    this.seta.setVisible(!!prox);
    if (prox) this.seta.setPosition(prox.x, prox.y - (prox.i ? 72 : 92) + Math.sin(tempo / 200) * 6);
    eu.acompanhar(dt);
    if (this.saindo) return;
    const p = this.input.activePointer;
    if (this.segurando && p.isDown) { const w = this.cameras.main.getWorldPoint(p.x, p.y); eu.destino = { x: w.x, y: w.y }; }
    if (eu.direcao()) this.rumo = null;
    eu.passo(dt);

    this.trava = this.trava.filter((q) => eu.dist(q) < 120);
    const s = this.soltos.find((q) => eu.dist(q) < 46 && !this.trava.includes(q));
    if (s) { this.sair('Turnos', { solta: lutaSolta(s.grupo), aoVencer: () => vencidos.set(s.i, Date.now()) }); return; }
    const acao = eu.acao();
    const l = this.lugares.find((q) => q.aberto && eu.dist(q) < 44);
    // entra quem clicou no lugar, chegou andando até ele, ou apertou a tecla em cima dele
    if (l && (acao || this.rumo === l || !this.trava.includes(l))) this.sair('Vila', { n: jogo.etapa === ETAPA_FIM && l.i === 0 ? ETAPA_FIM : l.i });
  }
}
