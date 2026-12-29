// A torre de arco da ponte (CHEFES['torre-arco'], dados.js): a torre, o arqueiro no alto e as barricadas.
// São métodos da cena Tatico (`this` é a cena), como as habilidades.
import { INIMIGOS, rolar, vidaDoChefe } from './dados.js';
import { forcaDosMonstros } from './progresso.js';
import { espera, tween } from './interface.js';
import { ferir, pular } from './combate.js';
import { tocar } from './som.js';
import { armarAparo } from './aparo.js';
import { COLS, C, OX, OY, chave, dist } from './grade.js';

// Tamanho na tela (a altura, em px) e apoio de cada arte: a troca das artes provisórias mexe só aqui.
// Todas se apoiam no meio de baixo, menos os efeitos, centrados.
const ARTE = {
  torre: { alt: 336, prof: OY + C }, // fundo o bastante para quem passa na linha de cima ficar na frente dela
  arqueiro: { alt: 84, sobe: 0.735 }, // `sobe`: onde ele pisa, em fração da altura da torre
  barricada: { alt: 66 },
  flecha: { alt: 16 },
  chuva: { alt: 96 },
  chao: { alt: 40 },
  fogo: { alt: 230, sobe: 0.04 },
};
const LINHAS_DA_PONTE = [1, 2, 3, 4, 5];
const sortear = (lista) => lista[Math.floor(Math.random() * lista.length)];
const medir = (im, alt) => im.setScale(alt / im.height);

export const torre = {
  montarTorre(nivel) {
    const { em, tam, tex, pecas } = this.cfg, k = vidaDoChefe(nivel, tex) / INIMIGOS[tex].vida; // a barricada cresce junto
    this.chefe = this.estrutura(tex, ...em, tam, ARTE.torre.alt, k, ARTE.torre.prof);
    this.pecas = pecas.em.map(([c, r]) => this.estrutura(pecas.tex, c, r, 1, ARTE.barricada.alt, k));
    const { x, y } = this.chefe.spr, topo = y - ARTE.torre.alt * ARTE.arqueiro.sobe;
    this.arqueiro = medir(this.add.image(x, topo, 'arqueiro-torre').setOrigin(0.5, 1), ARTE.arqueiro.alt).setDepth(ARTE.torre.prof + 1);
    this.labareda = medir(this.add.image(x, y - ARTE.torre.alt * ARTE.fogo.sobe, 'torre-fogo').setOrigin(0.5, 1), ARTE.fogo.alt).setDepth(ARTE.torre.prof + 2).setVisible(false);
    // `caido`: o arqueiro fica fora até o fim do próximo turno da torre; `firme`: turnos em que ele não cai de novo
    Object.assign(this, { caido: false, firme: 0, chamas: 0, adaga: false, autor: null });
  },
  // Torre e barricada: têm vida e casa, não agem, não se empurram nem se provocam.
  estrutura(tex, c, r, tam, alt, k, prof) {
    const p = this.pe({ tam }, c, r), forca = forcaDosMonstros(), m = INIMIGOS[tex];
    const spr = this.add.image(p.x, p.y, tex).setOrigin(0.5, 1).setDepth(prof ?? p.y);
    medir(spr, alt);
    const u = { tex, heroi: false, vivo: true, nome: m.nome, spr, alt, esc: spr.scaleY };
    u.estrutura = () => this.golpeada(u);
    Object.defineProperty(u, 'provocado', { get: () => null, set() {} });
    return this.por(u, { vida: Math.round(m.vida * k * forca.vida), atk: m.atk * forca.atk }, c, r, tam, 1, 0);
  },

  // Depois de cada golpe (combate.js): o desenho, o tremor e o que o golpe de cada herói faz na torre.
  golpeada(u) {
    const metade = u.vida <= u.max / 2;
    u.spr.setTexture(u.vivo ? (metade ? `${u.tex}-rachada` : u.tex) : `${u.tex}-caida`);
    if (u !== this.chefe) {
      if (!u.vivo) { u.spr.setDepth(u.spr.y - C); this.poeira(u.spr.x, u.spr.y - 20, 5); }
      return;
    }
    const x = this.pe(u, u.c, u.r).x;
    this.tweens.add({ targets: u.spr, x: x + 6, duration: 45, yoyo: true, repeat: 2 });
    if (!u.vivo) { this.cair(); return; }
    const autor = this.autor ?? this.sel; // nulo quando é o fogo que fere
    if (autor?.cls === 'mage') { this.chamas = this.cfg.fogo.turnos; this.acenderTorre(); }
    if (autor?.cls === 'rogue' && !this.adaga && !this.caido && !this.firme) {
      this.caido = true;
      this.arqueiro.setTexture('arqueiro-torre-caido');
      tocar(this, 'tapa');
    }
  },
  acenderTorre() {
    const acesa = this.chamas > 0 && this.chefe.vivo;
    this.tweens.killTweensOf(this.labareda);
    this.labareda.setVisible(acesa).setAlpha(1);
    if (!acesa) return;
    tocar(this, 'fogo', 0.6);
    this.tweens.add({ targets: this.labareda, alpha: 0.65, duration: 260, yoyo: true, repeat: -1 });
  },
  poeira(x, y, n) {
    for (let i = 0; i < n; i++) {
      const b = this.add.circle(x + (Math.random() - 0.5) * 60, y + (Math.random() - 0.5) * 20, 10 + Math.random() * 14, 0xb8a790, 0.8).setDepth(8400);
      this.tweens.add({ targets: b, x: b.x + (Math.random() - 0.5) * 90, y: b.y - Math.random() * 60, scale: 2, alpha: 0, duration: 700 + Math.random() * 300, onComplete: () => b.destroy() });
    }
  },
  cair() {
    const s = this.chefe.spr;
    this.chamas = 0; this.acenderTorre();
    this.tweens.add({ targets: this.arqueiro, y: s.y, angle: 90, alpha: 0, duration: 500, ease: 'Quad.easeIn' });
    for (const dy of [30, 120, 210]) this.poeira(s.x, s.y - dy, 9);
    tocar(this, 'explosao', 0.9);
    this.cameras.main.shake(350, 0.01);
  },

  // O fogo do Mago fere no começo de cada turno dos inimigos.
  async arderTorre() {
    if (this.chamas <= 0 || !this.chefe.vivo) return;
    this.autor = null; this.chamas -= 1;
    await ferir(this, this.chefe, Math.round(this.chefe.max * this.cfg.fogo.dano));
    this.acenderTorre();
  },
  // Fim do turno da torre: o arqueiro caído volta, protegido por um tempo.
  passarTorre() {
    if (this.caido) {
      this.caido = false; this.firme = this.cfg.queda.protegido;
      if (this.chefe.vivo) this.arqueiro.setTexture(this.marca ? 'arqueiro-torre-atirar' : 'arqueiro-torre');
    } else if (this.firme) this.firme -= 1;
  },

  // O caminho da flecha numa linha, da torre para a esquerda: passa pelos heróis e para na barricada ou no Guerreiro.
  trajeto(r) {
    const herois = [];
    for (let c = COLS - 1; c >= 0; c--) {
      const u = this.em(c, r);
      if (!u || u === this.chefe) continue;
      if (u.estrutura) return { herois, barricada: u, c };
      if (!u.heroi) continue;
      herois.push(u);
      if (u.cls === 'warrior') return { herois, barricada: null, c };
    }
    return { herois, barricada: null, c: 0 };
  },
  aVista(h) { return this.trajeto(h.r).herois.includes(h); },
  // `de`: de onde ela sai; sem ele, do arqueiro da torre (a defesa dos postos manda o dela)
  async flecha(x1, y1, de) {
    const { x: x0, y: y0 } = de ?? { x: this.arqueiro.x - 20, y: this.arqueiro.y - ARTE.arqueiro.alt / 2 };
    const f = medir(this.add.image(x0, y0, 'flecha-torre'), ARTE.flecha.alt).setDepth(8400).setRotation(Math.atan2(y1 - y0, x1 - x0));
    tocar(this, 'flecha');
    await tween(this, { targets: f, x: x1, y: y1, duration: Math.max(160, Math.hypot(x1 - x0, y1 - y0) / 1.6) });
    f.destroy();
  },
  puxar() { this.arqueiro.setTexture('arqueiro-torre-atirar'); },
  relaxar() { if (!this.caido) this.arqueiro.setTexture('arqueiro-torre'); },

  // Golpe de todo turno: um herói à vista, o mais fraco ou quem provocou. Dá para aparar.
  async tiroDaTorre() {
    if (this.caido || !this.chefe.vivo) return;
    const vista = this.vivos(true).filter((h) => this.aVista(h)), quem = this.provocador(this.chefe);
    const alvo = vista.includes(quem) ? quem : vista.sort((a, b) => a.vida - b.vida)[0];
    if (!alvo) return;
    const aparo = this.esquiva ? null : armarAparo(this, this.chefe, alvo); // na Fumaça, o que vai errar não se apara
    this.puxar();
    aparo?.anel(650);
    await espera(this, 400);
    await this.flecha(alvo.spr.x, alvo.spr.y - alvo.alt / 2);
    if (!aparo?.aparou()) await this.golpeDoMonstro(alvo, rolar(this.chefe.atk, this.cfg.basico.mult));
    this.relaxar();
    this.autor = alvo; this.adaga = dist(alvo, this.chefe) === 1; // o revide de quem está encostado é de adaga
    await aparo?.revidar();
    this.autor = null; this.adaga = false;
  },

  marcarTorre() {
    const { marcas, golpes } = this.cfg;
    let tipo = marcas[this.marcadas++ % marcas.length];
    if (tipo === 'chamar') {
      const { vivos, em } = golpes.chamar;
      if (this.batedores() < vivos && em.some(([c, r]) => !this.em(c, r))) return this.chamarDaTorre();
      tipo = marcas[this.marcadas++ % marcas.length];
    }
    const vivos = this.vivos(true), quem = this.provocador(this.chefe) ?? sortear(vivos), area = new Set();
    const por = (c, r) => { if (!this.obst.has(chave(c, r)) && this.em(c, r) !== this.chefe) area.add(chave(c, r)); };
    let linhas = null;
    if (tipo === 'rajada') {
      const outras = vivos.map((h) => h.r).filter((r) => r !== quem.r);
      linhas = [quem.r, sortear(outras.length ? outras : LINHAS_DA_PONTE.filter((r) => r !== quem.r))];
      for (const r of linhas) for (let c = 0; c < COLS; c++) por(c, r);
    } else {
      const outros = vivos.filter((h) => h !== quem).sort(() => Math.random() - 0.5);
      for (const h of [quem, ...outros].slice(0, golpes.chuva.herois)) por(h.c, h.r);
      for (let falta = golpes.chuva.soltas; falta > 0;) {
        const c = Math.floor(Math.random() * COLS), r = sortear(LINHAS_DA_PONTE), antes = area.size;
        por(c, r);
        if (area.size > antes) falta -= 1;
      }
    }
    this.marca = { tipo, area, linhas, passo: null, c: quem.c, r: quem.r };
    if (!this.caido) this.puxar();
    return undefined;
  },
  async soltarTorre() {
    const { tipo, area, linhas } = this.marca, golpe = this.cfg.golpes[tipo], { atk } = this.chefe;
    const dano = [];
    if (tipo === 'rajada') {
      // quem está no caminho se decide antes de qualquer barricada cair
      const caminhos = linhas.map((r) => ({ r, ...this.trajeto(r) }));
      await Promise.all(caminhos.map(({ r, c }) => this.flecha(OX + (c + 0.5) * C, OY + (r + 0.5) * C)));
      for (const { herois, barricada } of caminhos) {
        for (const h of herois) dano.push(ferir(this, h, rolar(atk, golpe.mult)));
        if (barricada && !this.esquiva) dano.push(ferir(this, barricada, rolar(atk, golpe.mult * golpe.barricada)));
      }
    } else {
      tocar(this, 'flecha', 0.9);
      await Promise.all([...area].map(async (k) => {
        const [c, r] = k.split(',').map(Number), x = OX + (c + 0.5) * C, y = OY + (r + 0.6) * C;
        // a arte é em diagonal: cai da direita para a esquerda
        const f = medir(this.add.image(x + 180, y - 260, 'chuva-flechas'), ARTE.chuva.alt).setDepth(8400);
        await tween(this, { targets: f, x, y: y - 20, duration: 260, ease: 'Quad.easeIn' });
        f.destroy();
        const chao = medir(this.add.image(x, y, 'flechas-chao'), ARTE.chao.alt).setDepth(2);
        this.tweens.add({ targets: chao, alpha: 0, delay: 700, duration: 400, onComplete: () => chao.destroy() });
      }));
      for (const h of this.vivos(true).filter((u) => area.has(chave(u.c, u.r)))) dano.push(ferir(this, h, rolar(atk, golpe.mult)));
    }
    this.cameras.main.shake(180, 0.005);
    this.marca = null;
    this.relaxar();
    await Promise.all([espera(this, 350), ...dano]);
  },
  // Até `vivos` defensores saem ao pé da torre.
  async chamarDaTorre() {
    const { tex, vivos, em, nome } = this.cfg.golpes.chamar;
    this.aviso = nome;
    tocar(this, 'pulo');
    let falta = vivos - this.batedores();
    for (const [c, r] of em) {
      if (falta <= 0 || this.em(c, r)) continue;
      falta -= 1;
      const u = this.inimigo(tex, c, r, 1, 3), { x, y } = u.spr;
      u.spr.setPosition(x + C * 2, y);
      await pular(this, u, x, y, 60);
    }
  },
};
