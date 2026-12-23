// Lutas comuns, em turnos: a velocidade decide a ordem.
import { HEROIS, INIMIGOS, LUTAS, LUGARES, USOS_HABILIDADE, atributos, nivelDe, rolar, rolarGolpe, ataquesDe } from '../dados.js';
import { jogo, vencer } from '../progresso.js';
import { L, A, COR } from '../cores.js';
import { texto, fundo, botao, trocarCena, entrar, barraVida, espera, tween } from '../interface.js';
import { criarHeroi, criarInimigo, pular, ferir, golpear, adagar, aDistancia, auraDeItem } from '../combate.js';
import { temPocao, atkDe, rapido, beber, passarPocoes, fileiraPocoes, iconesPocao } from '../habilidades.js';
import { clima, tocar, botaoSom } from '../som.js';

const LUGAR_HEROI = { warrior: [430, 270], mage: [240, 350], rogue: [400, 470], dwarf: [230, 575] };
const LUGAR_INIMIGO = [[860, 300], [980, 420], [850, 540]];

export class Turnos extends Phaser.Scene {
  constructor() { super('Turnos'); }

  // `solta`: luta do mapa, fora da história; `aoVencer` avisa o mapa
  create({ solta = null, aoVencer = null } = {}) {
    entrar(this);
    this.volta = { solta, aoVencer };
    this.fim = false; this.fila = []; this.aoEscolher = null; this.ativo = null; this.frascos = null;
    this.luta = solta ?? LUTAS[jogo.etapa];
    this.lugar = Math.min(jogo.etapa, LUTAS.length - 1);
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
      const u = this.completar(criarInimigo(this, t, ...LUGAR_INIMIGO[i]), INIMIGOS[t]);
      this.add.zone(u.casa.x, u.casa.y - u.alt / 2, 180, u.alt + 30).setInteractive({ useHandCursor: true })
        .on('pointerdown', () => { if (u.vivo) this.aoEscolher?.(u); });
      return u;
    });
    this.todos = [...this.herois, ...this.inimigos];
    this.seta = this.add.triangle(0, 0, 0, 0, 30, 0, 15, 22, COR.ouroN).setStrokeStyle(3, COR.noite).setDepth(6000).setVisible(false);
    const bt = (rotulo, cb, opc) => botao(this, 0, 665, 230, 76, rotulo, cb, opc); // cinco cabem lado a lado (Ladino)
    this.bs = [
      bt('', () => this.mirar(ataquesDe(this.ativo.cls)[0]), { principal: true, tam: 32 }),
      bt('', () => this.mirar(ataquesDe(this.ativo.cls)[1]), { principal: true, tam: 32 }),
      bt('Defender', () => this.defender(), { tam: 32 }),
      bt('', () => this.mirar(HEROIS[this.ativo.cls].hab), { tam: 27 }),
      bt('Poções', () => this.mirarPocoes(), { tam: 30 }),
    ];
    this.bVoltar = botao(this, 640, 665, 250, 76, 'Voltar', () => this.menu(), { tam: 32 });
    this.esconder();
    this.time.delayedCall(500, () => this.proximo());
  }

  completar(u, at) {
    Object.assign(u, { pocao: {}, vida: at.vida, max: at.vida, atk: at.atk, vel: at.vel, usos: at.usos, protecao: at.protecao, casa: { x: u.spr.x, y: u.spr.y } });
    u.rotulo = texto(this, u.casa.x, u.casa.y + 34, '', 19).setDepth(5001);
    return u;
  }
  vivos(heroi) { return (heroi ? this.herois : this.inimigos).filter((u) => u.vivo); }
  esconder() { this.bs.forEach((b) => b.setVisible(false)); this.bVoltar.setVisible(false); this.aoEscolher = null;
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
    if (!this.fila.length) this.fila = this.todos.filter((u) => u.vivo).sort((a, b) => rapido(b) - rapido(a) || b.vel - a.vel);
    const u = this.ativo = this.fila.shift();
    if (u.defendendo) { u.defendendo = false; u.spr.play(`${u.cls}-idle`); }
    this.seta.setVisible(true).setPosition(u.casa.x, u.casa.y - u.alt - 24);
    if (u.heroi) this.menu(); else this.time.delayedCall(450, () => this.vezDoInimigo(u));
  }

  mirar(golpe) {
    const u = this.ativo;
    this.esconder();
    if (golpe.todos) { this.agir(u, this.vivos(false), golpe); return; }
    this.bVoltar.setVisible(true).x = L / 2;
    this.aoEscolher = (alvo) => { this.esconder(); this.agir(u, [alvo], golpe); };
  }
  async defender() {
    this.esconder();
    this.ativo.defendendo = true;
    this.ativo.spr.play(`${this.ativo.cls}-defend`);
    await espera(this, 500);
    this.proximo();
  }

  async agir(u, alvos, golpe) {
    this.seta.setVisible(false);
    if (golpe === HEROIS[u.cls].hab) u.usos -= 1;
    const corpo = golpe.perto || !aDistancia(u.cls), avanco = { dx: 30, dy: 0 };
    const acertar = (a) => { const { dano, critico } = rolarGolpe(atkDe(u), golpe); return ferir(this, a, dano, critico); };
    if (corpo) await this.caminhar(u, alvos[0].casa.x - 115, alvos[0].casa.y + 1);
    for (let i = 0; i < golpe.golpes && alvos.some((a) => a.vivo); i++) {
      if (u.cls === 'rogue' && golpe.perto) await adagar(this, u, alvos[0], acertar, avanco);
      else await golpear(this, u, alvos.filter((a) => a.vivo), acertar, corpo ? avanco : null);
    }
    if (corpo) { u.spr.setFlipX(true); await this.caminhar(u, u.casa.x, u.casa.y); u.spr.setFlipX(false); }
    await this.encerrar();
  }
  async caminhar(u, x, y) {
    u.spr.setDepth(y).play(`${u.cls}-walk`);
    await tween(this, { targets: u.spr, x, y, duration: 420, ease: 'Sine.easeInOut' });
    u.spr.play(`${u.cls}-idle`);
  }

  async vezDoInimigo(u) {
    this.seta.setVisible(false);
    const alvo = Phaser.Utils.Array.GetRandom(this.vivos(true));
    await pular(this, u, alvo.casa.x + 75, alvo.casa.y + 1);
    await ferir(this, alvo, rolar(u.atk));
    await pular(this, u, u.casa.x, u.casa.y);
    u.spr.setDepth(u.casa.y);
    await this.encerrar();
  }

  async encerrar() {
    await espera(this, 180);
    if (!this.vivos(false).length) {
      this.fim = true;
      const ganho = vencer(this.luta);
      this.volta.aoVencer?.();
      await espera(this, 500);
      trocarCena(this, 'Resultado', { ganho, lugar: this.lugar });
    } else if (!this.vivos(true).length) { this.fim = true; derrota(this); } else this.proximo();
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
    if (this.aoEscolher) {
      const k = 1 + 0.06 * Math.sin(tempo / 130);
      this.aneis.lineStyle(5, COR.ouroN, 1);
      for (const e of this.vivos(false)) this.aneis.strokeEllipse(e.casa.x, e.casa.y - 8, 150 * k, 44 * k);
    }
  }
}

// Tela de derrota, usada também na luta do chefe. Nada se perde: a luta recomeça do início.
export function derrota(scene) {
  tocar(scene, 'derrota');
  scene.add.rectangle(L / 2, A / 2, L, A, COR.noite, 0.7).setDepth(20000);
  texto(scene, L / 2, 270, 'Derrota', 92, { titulo: true, color: '#ff8a70' }).setDepth(20001);
  botao(scene, L / 2 - 180, 430, 320, 80, 'Tentar de novo', () => trocarCena(scene, scene.scene.key, scene.volta), { principal: true, tam: 32, prof: 20001 });
  botao(scene, L / 2 + 180, 430, 320, 80, 'Voltar', () => trocarCena(scene, 'Mapa'), { tam: 32, prof: 20001 });
}
