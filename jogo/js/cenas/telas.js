// Telas fora do mapa e das lutas: título, introdução, diálogo, resultado e grupo.
import { VERSAO } from '../versao.js';
import { HEROIS, ITENS, LUGARES, XP_NIVEL, alcanceDe, atributos, nivelDe } from '../dados.js';
import { INTRO, CONVERSAS } from '../falas.js';
import { jogo, lerSalvo, comecarNovo, continuar, salvar, ETAPA_FIM } from '../progresso.js';
import { L, A, COR } from '../cores.js';
import { texto, fundo, painel, botao, trocarCena, telaCheia, entrar } from '../interface.js';
import { clima, tocar, botaoSom } from '../som.js';

// O fim da história acontece na vila; no resto, o jogo volta para o mapa assim que o grupo está completo.
const aposLuta = () => (jogo.grupo.length < 4 || (jogo.etapa === ETAPA_FIM && !jogo.fimContado) ? 'Vila' : 'Mapa');

export class Titulo extends Phaser.Scene {
  constructor() { super('Titulo'); }
  create() {
    entrar(this);
    fundo(this, 'cidade-6', 0x8a6a62);
    this.add.rectangle(L / 2, A / 2, L, A, COR.noite, 0.35);
    clima(this, 'misterio');
    botaoSom(this);
    texto(this, L / 2, 230, 'A Última Forja', 104, { titulo: true, color: COR.ouro });
    texto(this, L - 60, A - 34, VERSAO, 24);
    const salvo = lerSalvo();
    const inicio = () => { telaCheia(); comecarNovo(); trocarCena(this, 'Intro'); };
    const menu = [];
    if (salvo?.intro) {
      menu.push(botao(this, L / 2, 440, 320, 76, 'Continuar', () => { telaCheia(); continuar(); trocarCena(this, aposLuta()); }, { principal: true, tam: 34 }));
      menu.push(botao(this, L / 2, 540, 320, 76, 'Novo jogo', () => {
        menu.forEach((b) => b.setVisible(false));
        texto(this, L / 2, 420, 'Apagar o progresso salvo?', 34);
        botao(this, L / 2 - 130, 510, 220, 76, 'Apagar', inicio, { tam: 32 });
        botao(this, L / 2 + 130, 510, 220, 76, 'Voltar', () => this.scene.restart(), { principal: true, tam: 32 });
      }, { tam: 34 }));
    } else botao(this, L / 2, 480, 320, 84, 'Novo jogo', inicio, { principal: true, tam: 36 });
  }
}

export class Intro extends Phaser.Scene {
  constructor() { super('Intro'); }
  create() {
    entrar(this);
    this.i = -1;
    this.imagem = null;
    clima(this, 'misterio');
    botaoSom(this, L - 205, 44);
    this.add.rectangle(L / 2, A - 80, L, 160, COR.noite, 0.82).setDepth(10);
    this.legenda = texto(this, L / 2, A - 80, '', 34, { wordWrap: { width: 1080 }, align: 'center' }).setDepth(11);
    botao(this, L - 90, 44, 140, 52, 'Pular', () => this.terminar(), { tam: 24 });
    this.input.on('pointerdown', () => this.avancar());
    this.input.keyboard.on('keydown', (e) => { if (!e.repeat && ['Space', 'Enter'].includes(e.code)) this.avancar(); });
    this.avancar();
  }
  avancar() {
    if (this.saindo) return;
    const q = INTRO[++this.i];
    if (!q) { this.terminar(); return; }
    const velha = this.imagem;
    if (velha) this.tweens.add({ targets: velha, alpha: 0, duration: 600, onComplete: () => velha.destroy() });
    this.imagem = fundo(this, q.fundo).setAlpha(0);
    this.tweens.add({ targets: this.imagem, alpha: 1, duration: 600 });
    this.tweens.add({ targets: this.imagem, scale: this.imagem.scale * 1.06, duration: 9000 });
    if (q.apaga) { // a luz some: as forjas se apagando
      const im = this.imagem, de = Phaser.Display.Color.ValueToColor(0xffffff), ate = Phaser.Display.Color.ValueToColor(0x4a5688);
      this.tweens.addCounter({ from: 0, to: 100, delay: 500, duration: 1400, onUpdate: (t) => {
        if (!im.active) return;
        const c = Phaser.Display.Color.Interpolate.ColorWithColor(de, ate, 100, t.getValue());
        im.setTint(Phaser.Display.Color.GetColor(c.r, c.g, c.b));
      } });
    }
    this.legenda.setText(q.texto);
  }
  terminar() {
    if (this.saindo) return;
    jogo.intro = true; salvar();
    trocarCena(this, 'Vila');
  }
}

export class Dialogo extends Phaser.Scene {
  constructor() { super('Dialogo'); }
  create({ chave, fim }) {
    this.linhas = CONVERSAS[chave]; this.fim = fim; this.i = -1; this.digitando = null;
    this.input.enabled = true;
    painel(this, L / 2, A - 110, L - 80, 180, 0.94);
    this.retrato = this.add.image(170, A - 32, 'retrato-warrior').setOrigin(0.5, 1);
    this.nome = texto(this, 320, A - 170, '', 28, { titulo: true, color: COR.ouro }).setOrigin(0, 0.5);
    this.corpo = texto(this, 320, A - 142, '', 32, { wordWrap: { width: 850 }, align: 'left' }).setOrigin(0, 0);
    this.seta = this.add.triangle(L - 80, A - 45, 0, 0, 24, 0, 12, 16, COR.ouroN);
    this.tweens.add({ targets: this.seta, y: A - 37, duration: 400, yoyo: true, repeat: -1 });
    this.input.on('pointerdown', () => this.avancar());
    this.input.keyboard.on('keydown', (e) => { if (!e.repeat && ['Space', 'Enter'].includes(e.code)) this.avancar(); });
    this.avancar();
  }
  avancar() {
    if (this.digitando) { this.completar(); return; } // primeiro toque completa a frase
    const linha = this.linhas[++this.i];
    if (!linha) { const f = this.fim; this.scene.stop(); f(); return; }
    const [quem, frase] = linha;
    this.frase = frase;
    this.retrato.setTexture(`retrato-${quem}`).setScale(250 / this.retrato.height);
    this.nome.setText(HEROIS[quem].nome);
    this.seta.setVisible(false);
    let n = 0;
    this.digitando = this.time.addEvent({ delay: 22, repeat: this.frase.length - 1, callback: () => {
      this.corpo.setText(this.frase.slice(0, ++n));
      if (n >= this.frase.length) this.completar();
    } });
  }
  completar() { this.digitando?.remove(); this.digitando = null; this.corpo.setText(this.frase); this.seta.setVisible(true); }
}

export class Resultado extends Phaser.Scene {
  constructor() { super('Resultado'); }
  create({ ganho, lugar }) {
    entrar(this);
    fundo(this, LUGARES[lugar].fundo, 0x4a5688);
    painel(this, L / 2, 330, 720, 500);
    texto(this, L / 2, 135, 'Vitória', 76, { titulo: true, color: COR.ouro });
    jogo.grupo.forEach((c, i) => {
      const s = this.add.sprite(L / 2 + (i - (jogo.grupo.length - 1) / 2) * 130, 330, `${c}-idle-1`).setOrigin(0.5, 1).play(`${c}-idle`);
      s.setScale(120 / s.height);
    });
    const topo = XP_NIVEL.length, nivel = texto(this, L / 2 - 250, 370, `Nível ${ganho.nivelAntes}`, 30).setOrigin(0, 0.5);
    texto(this, L / 2 + 250, 370, `+${ganho.xp} XP`, 30, { color: COR.ouro }).setOrigin(1, 0.5);
    const g = this.add.graphics();
    this.tweens.addCounter({ from: ganho.antes, to: ganho.depois, delay: 400, duration: 1100, onUpdate: (t) => {
      const xp = t.getValue(), n = nivelDe(xp);
      const de = XP_NIVEL[n - 1], ate = XP_NIVEL[n];
      g.clear().fillStyle(0x000000, 0.7).fillRect(L / 2 - 252, 398, 504, 20)
        .fillStyle(COR.brasa, 1).fillRect(L / 2 - 250, 400, 500 * (n >= topo ? 1 : (xp - de) / (ate - de)), 16);
      if (n > ganho.nivelAntes && !this.subiu) {
        this.subiu = true;
        tocar(this, 'nivel');
        nivel.setText(`Nível ${n}`).setColor(COR.ouro);
        this.tweens.add({ targets: nivel, scale: 1.35, duration: 180, yoyo: true });
      }
    } });
    this.subiu = false;
    if (ganho.item) {
      this.time.delayedCall(1900, () => tocar(this, 'item'));
      const it = ITENS[ganho.item], im = this.add.image(L / 2 - 90, 490, it.img);
      im.setScale(100 / im.height);
      texto(this, L / 2 - 20, 490, it.nome, 32, { color: COR.ouro }).setOrigin(0, 0.5);
    }
    botao(this, L / 2, 640, 320, 76, 'Continuar', () => trocarCena(this, aposLuta()), { principal: true, tam: 34 });
  }
}

// Ficha do grupo. Tocar na arma troca pela próxima que o herói tiver.
export class Grupo extends Phaser.Scene {
  constructor() { super('Grupo'); }
  create({ de = 'Vila', n: lugar } = {}) {
    this.volta = { de, n: lugar };
    entrar(this);
    fundo(this, LUGARES[jogo.etapa].fundo, 0x39426b);
    const n = nivelDe(jogo.xp);
    texto(this, 60, 60, 'Grupo', 56, { titulo: true, color: COR.ouro }).setOrigin(0, 0.5);
    const prox = XP_NIVEL[n];
    texto(this, 640, 60, `Nível ${n}    XP ${jogo.xp}${prox ? `/${prox}` : ''}`, 32);
    botao(this, 1170, 60, 160, 60, 'Voltar', () => trocarCena(this, de, { n: lugar }), { principal: true });
    jogo.grupo.forEach((c, i) => this.ficha(c, 175 + i * 310, n));
  }
  ficha(c, x, n) {
    painel(this, x, 410, 290, 560);
    const h = this.add.sprite(x, 330, `${c}-idle-1`).setOrigin(0.5, 1).play(`${c}-idle`);
    h.setScale(170 / h.height);
    texto(this, x, 362, HEROIS[c].nome, 32, { titulo: true, color: COR.ouro });
    const at = atributos(c, n, jogo.armas[c]);
    [['Vida', at.vida], ['Ataque', at.atk], ['Velocidade', at.vel], ['Alcance', alcanceDe(c, n)]].forEach(([r, v], k) => {
      texto(this, x - 110, 402 + k * 28, r, 25).setOrigin(0, 0.5);
      texto(this, x + 110, 402 + k * 28, String(v), 25, { color: COR.ouro }).setOrigin(1, 0.5);
    });
    const minhas = jogo.itens.filter((i) => ITENS[i].de === c), arma = ITENS[jogo.armas[c]];
    const troca = minhas.length > 1;
    const caixa = this.add.rectangle(x, 588, 250, 160, 0x33232a, 0.9).setStrokeStyle(2, COR.ouroN, troca ? 1 : 0.25);
    const im = this.add.image(x, 568, arma.img);
    im.setScale(96 / im.height);
    texto(this, x, 644, arma.nome, 23);
    if (!troca) return;
    texto(this, x + 104, 530, `${minhas.indexOf(jogo.armas[c]) + 1}/${minhas.length}`, 20, { color: COR.ouro });
    caixa.setInteractive({ useHandCursor: true }).on('pointerup', () => {
      jogo.armas[c] = minhas[(minhas.indexOf(jogo.armas[c]) + 1) % minhas.length];
      salvar();
      tocar(this, 'espada', 0.4);
      this.scene.restart(this.volta);
    });
  }
}
