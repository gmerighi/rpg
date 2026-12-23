// Lutas comuns, em turnos: a velocidade decide a ordem.
import { HEROIS, INIMIGOS, GOLPES, PARTES, FECHADA, LUTAS, LUGARES, reveladas, USOS_HABILIDADE, atributos, nivelDe, rolar, rolarGolpe, ataquesDe } from '../dados.js';
import { jogo, vencer, rende } from '../progresso.js';
import { L, A, COR } from '../cores.js';
import { texto, fundo, painel, botao, trocarCena, entrar, barraVida, espera, tween } from '../interface.js';
import { criarHeroi, criarInimigo, ferir, golpear, adagar, aDistancia, auraDeItem } from '../combate.js';
import { temPocao, atkDe, rapido, beber, passarPocoes, fileiraPocoes, iconesPocao } from '../habilidades.js';
import { clima, tocar, botaoSom, musicaFinal } from '../som.js';
import { comecarLuta, terminarLuta } from '../partidas.js';
import { decidir } from '../monstros.js';
import { cuspir, chicotear, erguerMartelo, desfazerMartelo, martelar, engolir, digerir, devolver, fundir, desviar, respingar } from '../golpes.js';
import { desenhar } from '../icones.js';

const LUGAR_HEROI = { warrior: [430, 270], mage: [240, 350], rogue: [400, 470], dwarf: [230, 575] };
const LUGAR_INIMIGO = [[860, 300], [980, 420], [850, 540]];

export class Turnos extends Phaser.Scene {
  constructor() { super('Turnos'); }

  // `solta`: luta do mapa, fora da história; `aoVencer` avisa o mapa
  create({ solta = null, aoVencer = null } = {}) {
    entrar(this);
    this.volta = { solta, aoVencer };
    this.fim = false; this.fila = []; this.aoEscolher = null; this.ativo = null; this.frascos = null;
    this.alvo = null; this.escolherParte = null; this.ficha = null; this.fundiu = false;
    this.luta = solta ?? LUTAS[jogo.etapa];
    this.lugar = Math.min(jogo.etapa, LUTAS.length - 1);
    comecarLuta(solta ? 'mapa' : `luta-${jogo.etapa + 1}`);
    clima(this, 'luta');
    botaoSom(this);
    fundo(this, LUGARES[this.lugar].fundo, LUGARES[this.lugar].tomLuta);
    this.aneis = this.add.graphics().setDepth(1);
    this.barras = this.add.graphics().setDepth(5000);
    const nivel = nivelDe(jogo.xp);
    this.herois = jogo.grupo.map((c) => {
      const at = atributos(c, nivel, jogo.veste[c]);
      const u = criarHeroi(this, c, ...LUGAR_HEROI[c], c === 'dwarf' ? 108 : 122);
      auraDeItem(this, u, jogo.veste[c]);
      return this.completar(u, { ...at, usos: USOS_HABILIDADE });
    });
    this.inimigos = this.luta.inimigos.map((t, i) => {
      const u = this.completar(criarInimigo(this, t, ...LUGAR_INIMIGO[i]), { ...INIMIGOS[t], vida: Math.round(INIMIGOS[t].vida * (this.luta.vida ?? 1)), atk: INIMIGOS[t].atk * (this.luta.atk ?? 1) });
      this.add.zone(u.casa.x, u.casa.y - u.alt / 2, 180, u.alt + 30).setInteractive({ useHandCursor: true })
        .on('pointerdown', () => { if (u.vivo) this.aoEscolher?.(u); });
      return u;
    });
    this.todos = [...this.herois, ...this.inimigos];
    for (const e of this.inimigos) this.anunciar(e);
    this.seta = this.add.triangle(0, 0, 0, 0, 30, 0, 15, 22, COR.ouroN).setStrokeStyle(3, COR.noite).setDepth(6000).setVisible(false);
    const bt = (rotulo, cb, opc) => botao(this, 0, 665, 230, 76, rotulo, cb, opc); // cinco cabem lado a lado (Ladino)
    this.bs = [
      bt('', () => this.mirar(ataquesDe(this.ativo.cls)[0]), { principal: true, tam: 32 }),
      bt('', () => this.mirar(ataquesDe(this.ativo.cls)[1]), { principal: true, tam: 32 }),
      bt('Defender', () => this.defender(), { tam: 32 }),
      bt('', () => this.mirar(HEROIS[this.ativo.cls].hab), { tam: 27 }),
      bt('Poções', () => this.mirarPocoes(), { tam: 30 }),
    ];
    this.bPartes = Object.entries(PARTES).map(([p, { nome }], i) => botao(this, 265 + i * 250, 665, 235, 76, nome, () => this.escolherParte(p), { principal: true, tam: 32 }));
    this.bVoltar = botao(this, 640, 665, 250, 76, 'Voltar', () => this.menu(), { tam: 32 });
    this.esconder();
    this.time.delayedCall(500, () => this.proximo());
  }

  completar(u, at) {
    Object.assign(u, { pocao: {}, vida: at.vida, max: at.vida, atk: at.atk, vel: at.vel, usos: at.usos, protecao: at.protecao, casa: { x: u.spr.x, y: u.spr.y } });
    u.rotulo = texto(this, u.casa.x, u.casa.y + 34, '', 19).setDepth(5001);
    if (!u.heroi) { // o golpe anunciado, ao lado do monstro: nome, ícone e o retrato de quem vai receber
      Object.assign(u, { golpes: at.golpes, fechadas: new Set(), golpe: null, tonto: false, atraso: false, dentro: null });
      u.aviso = texto(this, u.casa.x + 66, u.casa.y - 16, '', 21, { color: COR.ouro }).setOrigin(0, 0.5).setDepth(5002);
      u.rosto = this.add.image(u.casa.x + 158, u.casa.y - 52, 'retrato-warrior').setDepth(5002);
    }
    return u;
  }
  vivos(heroi) { return (heroi ? this.herois : this.inimigos).filter((u) => u.vivo); }
  esconder() { this.bs.forEach((b) => b.setVisible(false)); this.bPartes.forEach((b) => b.setVisible(false)); this.bVoltar.setVisible(false); this.aoEscolher = null;
    this.alvo = null; this.escolherParte = null; this.ficha?.destroy(); this.ficha = null;
    this.frascos?.casas.forEach((c) => c.destroy()); this.frascos = null;
  }
  mirarPocoes() {
    this.esconder();
    this.frascos = fileiraPocoes(this, 665, 92, (id) => this.tomar(id));
    this.bVoltar.setVisible(true).x = this.frascos.voltar;
  }
  async tomar(id) {
    this.esconder();
    this.seta.setVisible(false);
    await beber(this, this.ativo, id);
    await this.encerrar();
  }
  menu() {
    this.esconder();
    const u = this.ativo, ataques = ataquesDe(u.cls);
    const usados = this.bs.filter((b, i) => i !== 1 || ataques[1]);
    usados.forEach((b, i) => { b.setVisible(true).x = L / 2 + (i - (usados.length - 1) / 2) * 244; });
    ataques.forEach((a, i) => this.bs[i].rotular(a.nome));
    this.bs[3].rotular(`${HEROIS[u.cls].hab.nome} (${u.usos})`).ligar(u.usos > 0);
    this.bs[4].ligar(temPocao());
  }

  proximo() {
    if (this.fim) return;
    if (this.ativo?.heroi) passarPocoes(this.ativo);
    this.fila = this.fila.filter((u) => u.vivo);
    if (!this.fila.length) this.fila = this.todos.filter((u) => u.vivo).sort((a, b) => rapido(b) - rapido(a) || !!a.atraso - !!b.atraso || b.vel - a.vel);
    const u = this.ativo = this.fila.shift();
    u.atraso = false;
    if (u.defendendo) { u.defendendo = false; u.spr.play(`${u.cls}-idle`); }
    this.seta.setVisible(true).setPosition(u.casa.x, u.casa.y - u.alt - 24);
    if (u.heroi) this.vezDoHeroi(u); else this.time.delayedCall(450, () => this.vezDoInimigo(u));
  }

  // O ácido queima no começo da vez; atordoado ou engolido, a vez passa.
  async vezDoHeroi(u) {
    if (u.acido) {
      const a = u.acido;
      if ((a.turnos -= 1) <= 0) u.acido = null;
      respingar(this, 'acido', u.spr.x, u.spr.y, 0.42);
      await ferir(this, u, a.dano);
      if (!u.vivo) { await this.encerrar(); return; }
    }
    if (u.preso || u.atordoado) {
      u.atordoado = false;
      this.seta.setVisible(false);
      await espera(this, 450);
      this.proximo();
      return;
    }
    this.menu();
  }

  mirar(golpe) {
    const u = this.ativo;
    this.esconder();
    if (golpe.todos) { this.agir(u, this.vivos(false), golpe); return; }
    this.bVoltar.setVisible(true).x = L / 2;
    this.aoEscolher = (alvo) => this.mirarParte(u, alvo, golpe);
    const vivos = this.vivos(false);
    if (vivos.length === 1) this.aoEscolher(vivos[0]);
  }
  // Escolhido o monstro, mostra o que se sabe dele e as partes; tocar em outro monstro troca o alvo.
  mirarParte(u, alvo, golpe) {
    this.alvo = alvo;
    this.escolherParte = (p) => { this.esconder(); this.agir(u, [alvo], golpe, p); };
    const todas = alvo.fechadas.size === this.bPartes.length;
    Object.keys(PARTES).forEach((p, i) => this.bPartes[i].setVisible(true).ligar(todas || !alvo.fechadas.has(p)));
    this.bVoltar.setVisible(true).x = 1015;
    this.ficha?.destroy();
    this.ficha = fichaDoMonstro(this, alvo.tex);
  }
  async defender() {
    this.esconder();
    this.ativo.defendendo = true;
    this.ativo.spr.play(`${this.ativo.cls}-defend`);
    await espera(this, 500);
    this.proximo();
  }

  async agir(u, alvos, golpe, parte = null) {
    this.seta.setVisible(false);
    if (golpe === HEROIS[u.cls].hab) u.usos -= 1;
    const corpo = golpe.perto || !aDistancia(u.cls), avanco = { dx: 30, dy: 0 };
    const acertar = (a) => { const { dano, critico } = rolarGolpe(atkDe(u), golpe); return ferir(this, a, dano * rende(a.tex, HEROIS[u.cls].tipo, parte) * peso, critico); };
    const peso = parte ? PARTES[parte].mult * (alvos[0].fechadas.has(parte) ? FECHADA : 1) : 1;
    if (corpo) await this.caminhar(u, alvos[0].casa.x - 115, alvos[0].casa.y + 1);
    for (let i = 0; i < golpe.golpes && alvos.some((a) => a.vivo); i++) {
      if (u.cls === 'rogue' && golpe.perto) await adagar(this, u, alvos[0], acertar, avanco);
      else await golpear(this, u, alvos.filter((a) => a.vivo), acertar, corpo ? avanco : null);
    }
    if (corpo) { u.spr.setFlipX(true); await this.caminhar(u, u.casa.x, u.casa.y); u.spr.setFlipX(false); }
    await this.sentir(alvos[0], parte);
    await this.encerrar();
  }
  async caminhar(u, x, y) {
    u.spr.setDepth(y).play(`${u.cls}-walk`);
    await tween(this, { targets: u.spr, x, y, duration: 420, ease: 'Sine.easeInOut' });
    u.spr.play(`${u.cls}-idle`);
  }

  // ---- vez dos monstros: cada um executa o golpe que já tinha anunciado e anuncia o próximo ----
  livres() { return this.vivos(true).filter((h) => !h.preso); }
  anunciar(e) {
    const herois = this.livres();
    e.golpe = herois.length ? decidir(e, { herois, monstros: this.vivos(false), fundiu: this.fundiu }) : null;
  }
  async vezDoInimigo(u) {
    this.seta.setVisible(false);
    u.fechadas.clear();
    if (u.dentro) await digerir(this, u, u.dentro, (h) => ferir(this, h, rolar(u.atk, GOLPES.engolir.digere)));
    else {
      const g = u.golpe, fica = g ? await this.executar(u, g) : u; // sem golpe: foi interrompido e só se recompõe
      if (fica.vivo && !fica.dentro && !fica.golpe?.erguido) this.anunciar(fica);
    }
    await this.encerrar();
  }
  // Devolve quem fica em campo: na fusão pode ser o outro.
  async executar(u, g) {
    const cfg = GOLPES[g.id];
    if (g.id === 'fusao') {
      if (g.par.vivo && !g.par.dentro) return this.unir(u, g.par);
      return u;
    }
    if (g.id === 'martelo' && !g.erguido) { g.erguido = true; await erguerMartelo(this, u); return u; }
    if (!this.livres().includes(g.alvo)) g.alvo = this.livres().sort((a, b) => a.vida - b.vida)[0];
    const alvo = g.alvo, errou = u.tonto && Math.random() < PARTES.cabeca.erro;
    u.tonto = false; g.erguido = false;
    if (g.id === 'engolir' && this.livres().length < 2) g.id = 'martelo'; // o último de pé não some da luta
    const acertar = errou ? (h) => desviar(this, h) : async (h) => {
      if (g.id === 'chicote' && h.defendendo) { h.defendendo = false; h.spr.play(`${h.cls}-idle`); }
      const defendeu = h.defendendo;
      await ferir(this, h, rolar(u.atk, GOLPES[g.id].mult));
      if (!h.vivo || defendeu) return; // defender anula o ácido e o atordoamento
      if (g.id === 'acido') h.acido = { turnos: cfg.turnos, dano: u.atk * cfg.queima };
      if (g.id === 'martelo') h.atordoado = true;
    };
    if (g.id === 'engolir' && !errou) {
      await engolir(this, u, alvo, acertar);
      u.dentro = alvo; alvo.preso = u; alvo.defendendo = false;
    } else await { acido: cuspir, chicote: chicotear, martelo: martelar, engolir: chicotear }[g.id](this, u, alvo, acertar);
    return u;
  }
  async unir(a, b) {
    const [fica, some] = a.tex === 'blue-slime' ? [a, b] : [b, a], cfg = GOLPES.fusao;
    this.fundiu = true;
    for (const e of [a, b]) { desfazerMartelo(this, e); e.golpe = null; }
    some.vivo = false;
    fica.vida = fica.max = Math.round((fica.vida + some.vida) * cfg.vida);
    fica.atk = Math.round(Math.max(a.atk, b.atk) * cfg.atk);
    fica.golpes = [...new Set([...fica.golpes, ...some.golpes])];
    await fundir(this, fica, some, 1.35);
    return fica;
  }
  async soltar(e) {
    const h = e.dentro;
    if (!h) return;
    e.dentro = null; h.preso = null;
    await devolver(this, e, h);
  }

  // O que acontece com o monstro conforme a parte atingida.
  async sentir(e, parte) {
    if (!parte || e.fechadas.has(parte)) return;
    e.fechadas.add(parte);
    if (!e.vivo) return;
    if (parte === 'cabeca') e.tonto = true;
    if (parte === 'base') {
      if (this.fila.includes(e)) this.fila = [...this.fila.filter((u) => u !== e), e]; else e.atraso = true;
    }
    if (parte === 'nucleo') {
      if (e.golpe?.erguido) { desfazerMartelo(this, e); e.golpe = null; }
      if (e.dentro) { e.golpe = null; await this.soltar(e); }
      for (const m of this.vivos(false)) if (m.golpe?.id === 'fusao' && (m === e || m.golpe.par === e)) m.golpe = null;
    }
  }

  async encerrar() {
    for (const e of this.inimigos) if (!e.vivo) { desfazerMartelo(this, e); await this.soltar(e); }
    // só sobraram engolidos: o slime devolve, senão ninguém mais teria vez
    if (!this.livres().length) for (const e of this.vivos(false)) await this.soltar(e);
    await espera(this, 180);
    if (!this.vivos(false).length) {
      this.fim = true;
      terminarLuta('vitoria');
      const ganho = vencer(this.luta);
      this.volta.aoVencer?.();
      await espera(this, 500);
      trocarCena(this, 'Resultado', { ganho, lugar: this.lugar });
    } else if (!this.vivos(true).length) { this.fim = true; derrota(this); } else this.proximo();
  }

  // Golpe anunciado de cada monstro e estados dos dois lados.
  avisos() {
    const g = this.barras;
    for (const e of this.inimigos) {
      const v = e.vivo && !this.fim && this.ativo !== e, a = v && !e.dentro ? e.golpe : null, x = e.casa.x + e.alt * 0.62 - 60, y = e.casa.y - 52; // acompanha quem cresceu na fusão
      e.aviso.setVisible(!!a).setX(x + 66); e.rosto.setVisible(!!a?.alvo);
      if (a) {
        e.aviso.setText(GOLPES[a.id].nome);
        desenhar(g, a.id, x + 86, y, 19);
        if (a.alvo) { desenhar(g, 'alvo', x + 121, y, 14); e.rosto.setX(x + 158).setTexture(`retrato-${a.alvo.cls}`).setDisplaySize(46, 46); }
      }
      if (v && e.tonto) desenhar(g, 'atordoado', e.casa.x - e.alt * 0.62 - 16, e.casa.y - 20, 16);
    }
    for (const h of this.herois) {
      if (!h.vivo) continue;
      ['acido', h.atordoado && 'atordoado', h.preso && 'engolir'].filter((k) => k && (k !== 'acido' || h.acido)).forEach((k, i) => desenhar(g, k, h.casa.x - 76 - i * 32, h.casa.y + 10, 14));
    }
  }

  update(tempo) {
    this.barras.clear(); this.aneis.clear();
    for (const u of this.todos) {
      u.rotulo.setVisible(u.vivo || u.heroi);
      if (!u.vivo && !u.heroi) continue;
      iconesPocao(this, u, u.casa.x + 72, u.casa.y + 10, 27, 25, 0);
      barraVida(this.barras, u.casa.x - 55, u.casa.y + 8, 110, 10, u.vida / u.max, u.heroi);
      u.rotulo.setText(`${u.nome} ${u.vida}/${u.max}`);
    }
    this.avisos();
    if (this.aoEscolher) {
      const k = 1 + 0.06 * Math.sin(tempo / 130);
      this.aneis.lineStyle(5, COR.ouroN, 1);
      for (const e of this.alvo ? [this.alvo] : this.vivos(false)) this.aneis.strokeEllipse(e.casa.x, e.casa.y - 8, 150 * k, 44 * k);
    }
  }
}

// O que se sabe do monstro: as fraquezas já reveladas (as outras com "?") e o ponto forte.
function fichaDoMonstro(scene, tex) {
  const { fracos, forte } = INIMIGOS[tex], sabe = reveladas(jogo.abates, tex), y = 56;
  const ct = scene.add.container(0, 0).setDepth(6500), g = scene.add.graphics();
  ct.add([painel(scene, L / 2, y, 660, 88), g, texto(scene, 388, y, 'Fraquezas', 25), texto(scene, 768, y, 'Ponto forte', 25)]);
  fracos.forEach((f, i) => {
    const x = 488 + i * 64;
    g.fillStyle(COR.noite, 0.75).fillCircle(x, y, 28).lineStyle(2, COR.ouroN, sabe[i] ? 1 : 0.35).strokeCircle(x, y, 28);
    if (sabe[i]) desenhar(g, f, x, y, 19); else ct.add(texto(scene, x, y, '?', 30, { color: '#9a939f' }));
  });
  g.fillStyle(COR.noite, 0.75).fillCircle(872, y, 28).lineStyle(2, 0xff7d68, 1).strokeCircle(872, y, 28);
  desenhar(g, forte, 872, y, 19);
  return ct;
}

// Tela de derrota, usada também na luta do chefe. Nada se perde: a luta recomeça do início.
export function derrota(scene) {
  terminarLuta('derrota');
  tocar(scene, 'derrota');
  musicaFinal(scene, 'derrota');
  scene.add.rectangle(L / 2, A / 2, L, A, COR.noite, 0.7).setDepth(20000);
  texto(scene, L / 2, 270, 'Derrota', 92, { titulo: true, color: '#ff8a70' }).setDepth(20001);
  botao(scene, L / 2 - 180, 430, 320, 80, 'Tentar de novo', () => trocarCena(scene, scene.scene.key, scene.volta), { principal: true, tam: 32, prof: 20001 });
  botao(scene, L / 2 + 180, 430, 320, 80, 'Voltar', () => trocarCena(scene, 'Mapa'), { tam: 32, prof: 20001 });
}
