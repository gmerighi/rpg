// Vitória: XP, nível e o que caiu na luta.
import { LUGARES, XP_NIVEL, DANO_MESTRE, nivelDe, iconeDaParte, exclusivoDe } from '../dados.js';
import { ITENS, POCAO } from '../itens.js';
import { casaItem, bau, fumaca, contador } from '../pecas.js';
import { jogo } from '../progresso.js';
import { L, COR, RARIDADE } from '../cores.js';
import { texto, fundo, painel, barra, botao, trocarCena, entrar } from '../interface.js';
import { tocar, musicaFinal } from '../som.js';
import { icone } from '../icones.js';
import { aposLuta } from './telas.js';

export class Resultado extends Phaser.Scene {
  constructor() { super('Resultado'); }
  create({ ganho, lugar }) {
    entrar(this);
    musicaFinal(this, 'vitoria');
    fundo(this, LUGARES[lugar].fundo, 0x4a5688);
    painel(this, L / 2, 330, 720, 500);
    texto(this, L / 2, 135, 'Vitória', 76, { titulo: true, color: COR.ouro });
    jogo.grupo.forEach((c, i) => {
      const s = this.add.sprite(L / 2 + (i - (jogo.grupo.length - 1) / 2) * 130, 330, `${c}-idle-1`).setOrigin(0.5, 1).play(`${c}-idle`);
      s.setScale(120 / s.height);
    });
    const topo = XP_NIVEL.length, nivel = texto(this, L / 2 - 250, 370, `Nível ${ganho.nivelAntes}`, 30).setOrigin(0, 0.5);
    const xpGanho = texto(this, L / 2 + 250, 370, `+${ganho.xp} XP`, 30, { color: COR.ouro }).setOrigin(1, 0.5);
    if (ganho.moedas) contador(this, L / 2 - 30, 370, 'moeda', `+${ganho.moedas}`).setDepth(2);
    const g = this.add.graphics();
    this.tweens.addCounter({ from: ganho.antes, to: ganho.depois, delay: 400, duration: 1100, onUpdate: (t) => {
      const xp = t.getValue(), n = nivelDe(xp);
      const de = XP_NIVEL[n - 1], ate = XP_NIVEL[n];
      barra(g.clear(), L / 2 - 250, 400, 500, 18, n >= topo ? 1 : (xp - de) / (ate - de), 'xp');
      if (n > ganho.nivelAntes && !this.subiu) {
        this.subiu = true;
        tocar(this, 'nivel');
        nivel.setText(`Nível ${n}`).setColor(COR.ouro);
        this.tweens.add({ targets: nivel, scale: 1.35, duration: 180, yoyo: true });
      }
    } });
    this.subiu = false;
    g.setDepth(2); nivel.setDepth(2); xpGanho.setDepth(2); // a fumaça do baú passa por trás da barra
    this.caiu(ganho);
    botao(this, L / 2, 640, 320, 76, 'Continuar', () => trocarCena(this, aposLuta()), { principal: true, tam: 34 });
  }
  // O que caiu e o que se descobriu, lado a lado: fraquezas, Dano Mestre, item, poção e, por último, o baú ainda fechado.
  caiu({ item, pocao, bau: caixa, fraquezas = [], mestre }) {
    const lista = [...fraquezas, mestre && 'mestre', item && 'item', pocao && 'pocao', caixa && 'bau'].filter(Boolean), passo = Math.min(220, 660 / lista.length);
    if (item || pocao || mestre || fraquezas.length) this.time.delayedCall(1900, () => tocar(this, 'item'));
    lista.forEach((que, i) => {
      const x = L / 2 + (i - (lista.length - 1) / 2) * passo;
      if (que.fraco) this.descoberta(x, que);
      else if (que === 'mestre') {
        icone(this, 'corte', x, 470, 92);
        texto(this, x, 546, `Dano Mestre\n+${mestre * DANO_MESTRE * 100}%`, 22, { color: COR.ouro, align: 'center' });
      } else if (que === 'item') this.peca(x, ITENS[item.id].img, ITENS[item.id].nome, item.r, exclusivoDe(item.id));
      else if (que === 'pocao') this.peca(x, pocao, POCAO[pocao].nome);
      else {
        // montado maior e reduzido, para a fumaça e o clarão encolherem junto
        const ct = bau(this, x, 528, caixa.tipo, 175, { raridade: caixa.item.r, aoAbrir: () => this.time.delayedCall(700, () => {
          this.tweens.killTweensOf(ct.list);
          ct.destroy();
          this.peca(x, ITENS[caixa.item.id].img, ITENS[caixa.item.id].nome, caixa.item.r, exclusivoDe(caixa.item.id));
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
