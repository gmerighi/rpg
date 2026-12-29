// Vitória: XP, nível e o que caiu na luta.
import { LUGARES, XP_NIVEL, textoMestre, nivelDe, iconeDaParte, exclusivoDe } from '../dados.js';
import { ITENS, POCAO } from '../itens.js';
import { jogo } from '../progresso.js';
import { RUNAS } from '../runas.js';
import { casaItem, bau, fumaca, contador } from '../pecas.js';
import { L, COR, RARIDADE } from '../cores.js';
import { texto, fundo, painel, barra, botao, trocarCena, entrar } from '../interface.js';
import { tocar, musicaFinal } from '../som.js';
import { chapa } from '../chapas.js';
import { icone } from '../icones.js';
import { aposLuta } from './telas.js';

export class Resultado extends Phaser.Scene {
  constructor() { super('Resultado'); }
  create({ ganho, lugar, volta = null, fundoDaRegiao = null }) { // `volta`: a cidade para onde se volta, depois de um bando
    entrar(this);
    musicaFinal(this, 'vitoria');
    fundo(this, fundoDaRegiao ?? LUGARES[lugar].fundo, 0x4a5688);
    painel(this, L / 2, 330, 720, 500);
    texto(this, L / 2, 135, 'Vitória', 76, { titulo: true, color: COR.ouro });
    if (ganho.moedas) contador(this, L / 2 + 210, 135, 'moeda', `+${ganho.moedas}`).setDepth(2);
    this.experiencia(ganho.herois);
    this.bau = null;
    this.caiu(ganho);
    // com o baú ainda fechado, o primeiro toque abre e mostra o item, que já está guardado; o seguinte sai
    botao(this, L / 2, 640, 320, 76, 'Continuar', () => (this.bau?.fechado ? this.bau.abrir() : volta ? trocarCena(this, 'Cidade', volta) : trocarCena(this, aposLuta())), { principal: true, tam: 34 });
  }
  // Uma linha por herói que lutou: retrato, nível, barra de experiência e o ganho. O caído aparece escurecido e sem ganho.
  experiencia(herois) {
    const topo = XP_NIVEL.length, g = this.add.graphics().setDepth(2); // a fumaça do baú passa por trás das linhas
    // com mais de quatro (lugares comprados), as linhas se apertam entre o título e o que caiu
    const n = herois.length, muitos = n > 4, passo = muitos ? 222 / (n - 1) : 58, lado = Math.min(52, passo - 2), letra = muitos ? 23 : 28;
    const linhas = herois.map(({ cls, vivo, antes, depois }, i) => {
      const y = (muitos ? 295 : 287) + (i - (n - 1) / 2) * passo, alfa = vivo ? 1 : 0.45;
      this.add.image(L / 2 - 300, y, chapa(this, lado, lado, 'casa-cheia')).setDepth(2).setAlpha(alfa);
      const rosto = this.add.image(L / 2 - 300, y, `retrato-${cls}`).setDepth(2).setAlpha(alfa);
      const { width: w, height: h } = rosto.frame, r = 0.46; // só a cabeça e os ombros, como na ordem das vezes
      rosto.setOrigin(0.5, r / 2).setScale((lado * 0.82) / (Math.max(w, h) * r)).setCrop(w * (1 - r) / 2, 0, w * r, h * r);
      if (!vivo) rosto.setTint(0x6a6470);
      const nivel = texto(this, L / 2 - 258, y, `Nível ${nivelDe(antes)}`, letra).setOrigin(0, 0.5).setDepth(2).setAlpha(alfa);
      if (vivo) texto(this, L / 2 + 325, y, `+${depois - antes} XP`, letra, { color: COR.ouro }).setOrigin(1, 0.5).setDepth(2);
      return { y, alfa, antes, depois, nivel, subiu: false };
    });
    const pintar = (k) => {
      g.clear();
      for (const l of linhas) {
        const xp = l.antes + (l.depois - l.antes) * k, n = nivelDe(xp), de = XP_NIVEL[n - 1], ate = XP_NIVEL[n];
        barra(g, L / 2 - 130, l.y - 8, 320, 16, n >= topo ? 1 : (xp - de) / (ate - de), 'xp');
        if (l.alfa < 1) g.fillStyle(COR.noite, 1 - l.alfa).fillRect(L / 2 - 133, l.y - 11, 326, 22);
        if (n > nivelDe(l.antes) && !l.subiu) {
          l.subiu = true;
          if (!this.subiu) tocar(this, 'nivel'); // um som só, por mais heróis que subam
          this.subiu = true;
          l.nivel.setText(`Nível ${n}`).setColor(COR.ouro);
          this.tweens.add({ targets: l.nivel, scale: 1.3, duration: 180, yoyo: true });
        }
      }
    };
    this.subiu = false;
    pintar(0);
    this.tweens.addCounter({ from: 0, to: 1, delay: 400, duration: 1100, onUpdate: (t) => pintar(t.getValue()) });
  }
  // O que caiu e o que se descobriu, lado a lado: fraquezas, Dano Mestre, item, poção e, por último, o baú ainda fechado.
  caiu({ item, pocao, runa, bau: caixa, fraquezas = [], mestre }) {
    const lista = [...fraquezas, mestre && 'mestre', item && 'item', pocao && 'pocao', runa && 'runa', caixa && 'bau'].filter(Boolean), passo = Math.min(220, 660 / lista.length);
    if (item || pocao || runa || mestre || fraquezas.length) this.time.delayedCall(1900, () => tocar(this, 'item'));
    lista.forEach((que, i) => {
      const x = L / 2 + (i - (lista.length - 1) / 2) * passo;
      if (que.fraco) this.descoberta(x, que);
      else if (que === 'mestre') {
        icone(this, 'corte', x, 470, 92);
        texto(this, x, 546, `Dano Mestre\n${textoMestre(mestre)}`, 22, { color: COR.ouro, align: 'center' });
      } else if (que === 'item') this.peca(x, ITENS[item.id].img, ITENS[item.id].nome, item.r, exclusivoDe(item.id, jogo.liberados));
      else if (que === 'pocao') this.peca(x, pocao, POCAO[pocao].nome);
      else if (que === 'runa') this.peca(x, `runa-${runa}`, RUNAS[runa].nome);
      else {
        // montado maior e reduzido, para a fumaça e o clarão encolherem junto
        const ct = this.bau = bau(this, x, 528, caixa.tipo, 175, { raridade: caixa.item.r, aoAbrir: () => this.time.delayedCall(700, () => {
          this.tweens.killTweensOf(ct.list);
          ct.destroy();
          this.peca(x, ITENS[caixa.item.id].img, ITENS[caixa.item.id].nome, caixa.item.r, exclusivoDe(caixa.item.id, jogo.liberados));
        }) }).setScale(0.55);
      }
    });
  }
  descoberta(x, { tex, fraco }) {
    casaItem(this, x, 478, { lado: 100, img: tex });
    const g = this.add.graphics().setDepth(5);
    g.fillStyle(COR.noite, 0.95).fillCircle(x + 42, 512, 24).lineStyle(2, COR.ouroN, 1).strokeCircle(x + 42, 512, 24);
    icone(this, iconeDaParte(tex, fraco), x + 42, 512, 40).setDepth(5);
    texto(this, x, 553, 'Fraquezas', 24, { color: COR.ouro });
  }
  peca(x, img, nome, raridade, dono) {
    if (RARIDADE[raridade]?.marcas > 2) fumaca(this, x, 505, raridade, 80, 0.5);
    casaItem(this, x, 478, { lado: 100, img, raridade });
    texto(this, x, dono ? 543 : 553, nome, 24, { color: RARIDADE[raridade]?.cor ?? COR.osso, align: 'center', wordWrap: { width: 215 } });
    if (dono) texto(this, x, 567, dono, 21);
  }
}
