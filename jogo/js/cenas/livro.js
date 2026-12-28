// Livro dos monstros, aberto pela Mochila: os que o grupo já derrotou, as fraquezas descobertas e o Dano Mestre de cada região.
import { jogo } from '../progresso.js';
import { INIMIGOS, REGIOES, ABATES, reveladas, mestres, textoMestre, iconeDaParte, lugarDaEtapa } from '../dados.js';
import { L, COR } from '../cores.js';
import { texto, fundo, painel, botao, trocarCena, entrar, barra } from '../interface.js';
import { casaItem } from '../pecas.js';
import { icone } from '../icones.js';

const POR_PAGINA = 12;
// Só quem já caiu ao menos uma vez, para não contar o que vem adiante. O elite conta no monstro base, e chefe não entra.
export const vistos = () => Object.keys(INIMIGOS).filter((m) => INIMIGOS[m].fracos && !INIMIGOS[m].base && !INIMIGOS[m].chefe && jogo.abates[m] > 0);
// Área de toque mais alta que o botão: no iPhone com as barras do Safari, 94 daqui são 44 pontos na tela.
export function alvo(b, alto = 94) {
  const f = b.list[0], r = f.input.hitArea;
  r.setTo(r.x, (f.height - alto) / 2, r.width, alto);
  return b;
}

export class Livro extends Phaser.Scene {
  constructor() { super('Livro'); }
  // `volta`: os dados com que a Mochila reabre onde estava
  create({ volta } = {}) {
    entrar(this);
    fundo(this, lugarDaEtapa(jogo.etapa).fundo, 0x39426b);
    texto(this, L / 2, 42, 'Monstros', 44, { titulo: true, color: COR.ouro });
    alvo(botao(this, 1170, 42, 160, 60, 'Voltar', () => trocarCena(this, 'Mochila', volta), { principal: true }));
    painel(this, 330, 400, 580, 600); painel(this, 940, 330, 600, 460); painel(this, 940, 635, 600, 130);
    this.estado = { pagina: 0, foco: null };
    this.casas = this.add.container(); this.ficha = this.add.container();
    this.verMestre();
    this.desenhar();
  }
  desenhar() {
    const s = this.estado, lista = vistos(), paginas = Math.max(1, Math.ceil(lista.length / POR_PAGINA));
    s.foco ??= lista[s.pagina * POR_PAGINA] ?? null;
    this.casas.removeAll(true);
    for (let k = 0; k < POR_PAGINA; k++) {
      const m = lista[s.pagina * POR_PAGINA + k];
      const c = casaItem(this, 126 + (k % 4) * 136, 182 + Math.floor(k / 4) * 136, { lado: 120, img: m, cb: m && (() => { s.foco = m; this.desenhar(); }) });
      this.casas.add(c.focar(!!m && m === s.foco));
    }
    if (paginas > 1) {
      const virar = (d) => { Object.assign(s, { pagina: s.pagina + d, foco: null }); this.desenhar(); };
      this.casas.add([
        botao(this, 180, 628, 130, 96, '‹', () => virar(-1), { tam: 40 }).ligar(s.pagina > 0),
        texto(this, 330, 628, `${s.pagina + 1}/${paginas}`, 30),
        botao(this, 480, 628, 130, 96, '›', () => virar(1), { tam: 40 }).ligar(s.pagina < paginas - 1),
      ]);
    }
    this.verFicha();
  }
  verFicha() {
    const tex = this.estado.foco, ficha = this.ficha;
    ficha.removeAll(true);
    if (!tex) return;
    const { nome, fracos, forte } = INIMIGOS[tex], sabe = reveladas(jogo.abates, tex), n = jogo.abates[tex], y = 468;
    const g = this.add.graphics(), x0 = forte ? 790 : 940; // sem ponto forte (os da Mina), as fraquezas ficam no meio
    const im = this.add.image(790, 275, tex);
    im.setScale(Math.min(240 / im.width, 200 / im.height));
    ficha.add([g, im, texto(this, 940, 140, nome, 34, { titulo: true, color: COR.ouro }),
      texto(this, 1080, 240, 'Derrotados', 28), texto(this, 1080, 298, String(n), 56, { color: COR.ouro }),
      texto(this, x0, 408, 'Fraquezas', 28)]);
    // o mesmo desenho do painel da luta (cenas/turnos.js), com a barrinha do que falta para a próxima
    fracos.forEach((f, i) => {
      const x = x0 + (i - (fracos.length - 1) / 2) * 84;
      g.fillStyle(COR.noite, 0.75).fillCircle(x, y, 34).lineStyle(2, COR.ouroN, sabe[i] ? 1 : 0.35).strokeCircle(x, y, 34);
      ficha.add(sabe[i] ? icone(this, iconeDaParte(tex, f), x, y, 56) : texto(this, x, y, '?', 36, { color: '#9a939f' }));
      if (i === sabe.length) barra(g, x - 34, 517, 68, 14, (n % ABATES) / ABATES, 'xp');
    });
    if (!forte) return;
    g.fillStyle(COR.noite, 0.75).fillCircle(1100, y, 34).lineStyle(2, 0xff7d68, 1).strokeCircle(1100, y, 34);
    ficha.add([texto(this, 1100, 408, 'Ponto forte', 28), icone(this, forte, 1100, y, 56)]);
  }
  // A soma e uma marca por região, cheia quando já foi ganho. A região se reconhece pelos monstros dela que o grupo já derrotou.
  verMestre() {
    const regioes = REGIOES.filter((r) => r.monstros.some((m) => jogo.abates[m] > 0));
    // com cinco a sete regiões, o título e a soma sobem para uma linha e as colunas tomam a largura toda do quadro
    const largo = regioes.length > 4;
    texto(this, largo ? 885 : 740, largo ? 591 : 612, 'Dano Mestre', 28);
    texto(this, largo ? 1035 : 740, largo ? 591 : 660, textoMestre(mestres(jogo.abates)), largo ? 34 : 40, { color: COR.ouro });
    const [x0, passo, lado] = largo ? [940 - (regioes.length - 1) * 41, 82, 36] : regioes.length > 3 ? [865, 105, 48] : [890, 135, 54]; // com a Mina são quatro colunas
    this.regioes = regioes.map((r, i) => {
      const x = x0 + i * passo, ganho = r.monstros.every((m) => reveladas(jogo.abates, m).length === INIMIGOS[m].fracos.length);
      const quem = r.monstros.filter((m) => jogo.abates[m] > 0), duas = quem.length > 2; // os quatro da Mina, em duas fileiras
      quem.forEach((m, k) => {
        const naLinha = duas ? Math.min(2, quem.length - (k - k % 2)) : quem.length, t = duas ? (largo ? 26 : 34) : lado;
        const im = this.add.image(x + (k % 2 - (naLinha - 1) / 2) * (t + (largo ? 3 : 4)), duas ? (largo ? 620 : 598) + Math.floor(k / 2) * (largo ? 27 : 35) : (largo ? 633 : 617), m);
        im.setScale(t / Math.max(im.width, im.height));
      });
      const alto = largo ? 662 : 653, g = this.add.graphics(), pontos = [{ x, y: alto }, { x: x + 16, y: alto + 16 }, { x, y: alto + 32 }, { x: x - 16, y: alto + 16 }];
      g.fillStyle(ganho ? COR.ouroN : COR.noite, ganho ? 1 : 0.75).fillPoints(pontos, true).lineStyle(3, COR.ouroN, ganho ? 1 : 0.45).strokePoints(pontos, true, true);
      return { monstros: quem, ganho };
    });
  }
}
