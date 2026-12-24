// Mochila: o boneco com o que cada herói veste, os itens guardados e as poções.
import { jogo, equipar, desequipar, usarPocao, condicao } from '../progresso.js';
import { ITENS, POCAO, LUGARES_EM_USO, valorDe, nomeDe } from '../itens.js';
import { L, COR, RARIDADE } from '../cores.js';
import { texto, fundo, painel, botao, trocarCena, entrar } from '../interface.js';
import { lugarDaEtapa, atributos, nivelDe } from '../dados.js';
import { casaItem, boneco, abas, fumaca, contador } from '../pecas.js';
import { tocar } from '../som.js';

const TIPOS = [null, 'Armas', 'Roupas', 'Poções'], POR_PAGINA = 18;
const item = (i) => ({ ...ITENS[i.id], r: i.r }); // o salvo é só { id, r, m }: o resto vem da tabela

export class Mochila extends Phaser.Scene {
  constructor() { super('Mochila'); }
  create({ de = 'Mapa', n, cls, volta } = {}) {
    entrar(this);
    fundo(this, lugarDaEtapa(jogo.etapa).fundo, 0x39426b);
    texto(this, L / 2, 42, 'Mochila', 44, { titulo: true, color: COR.ouro });
    contador(this, 940, 42, 'moeda', jogo.moedas);
    botao(this, 1170, 42, 160, 60, 'Voltar', () => trocarCena(this, de, volta ?? { n }), { principal: true });
    painel(this, 285, 395, 510, 610); painel(this, 900, 395, 700, 610);
    // `foco`: o próprio item salvo (da bolsa ou vestido) ou o id de uma poção
    this.estado = { cls: jogo.grupo.includes(cls) ? cls : jogo.grupo[0], tipo: null, foco: null, pagina: 0 };
    this.esq = this.add.container(); this.casas = this.add.container(); this.ficha = this.add.container();
    abas(this, 572, 145, ['Tudo', 'Armas', 'Roupas', 'Poções'], (i) => { Object.assign(this.estado, { tipo: TIPOS[i], foco: null, pagina: 0 }); this.desenhar(); }, { larg: 156, alt: 60 });
    this.desenhar();
  }
  // Só o que serve no herói, e as poções que ele tem.
  lista() {
    const { cls, tipo } = this.estado;
    const itens = jogo.bolsa.filter((i) => ITENS[i.id].de === cls && (!tipo || ITENS[i.id].tipo === tipo))
      .map((i) => ({ chave: i, img: ITENS[i.id].img, raridade: i.r }));
    const pocoes = !tipo || tipo === 'Poções' ? Object.keys(POCAO).filter((k) => jogo.pocoes[k] > 0).map((k) => ({ chave: k, img: k, qtd: jogo.pocoes[k] })) : [];
    return itens.concat(pocoes);
  }
  desenhar() {
    const s = this.estado, veste = jogo.veste[s.cls];
    this.esq.removeAll(true); this.casas.removeAll(true);
    jogo.grupo.forEach((c, i) => {
      const h = casaItem(this, 105 + i * 120, 150, { lado: 88, img: `retrato-${c}`, cb: () => { Object.assign(s, { cls: c, foco: null, pagina: 0 }); this.desenhar(); } });
      this.esq.add(h.focar(c === s.cls));
    });
    const equipado = Object.fromEntries(Object.entries(veste).map(([l, i]) => [l, item(i)]));
    this.boneco = boneco(this, 285, 418, { cls: s.cls, equipado, lugares: LUGARES_EM_USO, cb: (l) => { if (veste[l]) { s.foco = veste[l]; this.desenhar(); } } });
    this.esq.add(this.boneco);
    const at = atributos(s.cls, nivelDe(jogo.xp), veste);
    const agora = condicao(s.cls);
    [['Vida', `${agora.vida}/${at.vida}`, 0, 646], ['MP', `${agora.mp}/${at.mp}`, 1, 646], ['Ataque', at.atk, 0, 678], ['Armadura', at.armadura, 1, 678]].forEach(([r, v, col, y]) => {
      const a = texto(this, 100 + col * 220, y, r, 26).setOrigin(0, 0.5);
      this.esq.add([a, texto(this, a.x + a.width + 8, y, String(v), 26, { color: COR.ouro }).setOrigin(0, 0.5)]);
    });

    const lista = this.lista(), paginas = Math.max(1, Math.ceil(lista.length / POR_PAGINA));
    s.pagina = Math.min(s.pagina, paginas - 1);
    s.foco ??= lista[s.pagina * POR_PAGINA]?.chave ?? null;
    for (let k = 0; k < POR_PAGINA; k++) {
      const e = lista[s.pagina * POR_PAGINA + k];
      const c = casaItem(this, 620 + (k % 6) * 112, 244 + Math.floor(k / 6) * 108, { lado: 98, img: e?.img, qtd: e?.qtd, raridade: e?.raridade, cb: e && (() => { s.foco = e.chave; this.desenhar(); }) });
      this.casas.add(c.focar(!!e && e.chave === s.foco));
    }
    if (paginas > 1) {
      const virar = (d) => { Object.assign(s, { pagina: s.pagina + d, foco: null }); this.desenhar(); };
      this.casas.add([
        botao(this, 790, 540, 110, 50, '‹', () => virar(-1), { tam: 34 }).ligar(s.pagina > 0),
        texto(this, 900, 540, `${s.pagina + 1}/${paginas}`, 28),
        botao(this, 1010, 540, 110, 50, '›', () => virar(1), { tam: 34 }).ligar(s.pagina < paginas - 1),
      ]);
    }
    const usando = Object.values(veste).includes(s.foco);
    if (usando) this.boneco.casas[ITENS[s.foco.id].lugar].focar(true);
    this.verFicha(usando);
  }
  verFicha(usando) {
    const s = this.estado, foco = s.foco, ficha = this.ficha, y = 628;
    ficha.removeAll(true);
    if (!foco) return;
    const linha = (dy, str, tam, extra, x = 712) => { const t = texto(this, x, y + dy, str, tam, extra).setOrigin(0, 0.5); ficha.add(t); return t; };
    if (typeof foco === 'string') { // poção: aqui só as de vida e de mana se usam
      ficha.add(casaItem(this, 640, y, { lado: 108, img: foco, qtd: jogo.pocoes[foco] }));
      linha(-24, POCAO[foco].nome, 29, { titulo: true, color: COR.ouro });
      linha(20, POCAO[foco].dado, 27);
      const campo = POCAO[foco].cura ? 'vida' : POCAO[foco].mp ? 'mp' : null;
      if (!campo) return;
      const max = atributos(s.cls, nivelDe(jogo.xp), jogo.veste[s.cls])[campo];
      ficha.add(botao(this, 1130, y, 190, 80, 'Usar', () => this.usar(foco), { principal: true, tam: 30 }).ligar(condicao(s.cls)[campo] < max));
      return;
    }
    const it = item(foco), r = RARIDADE[it.r];
    if (r.marcas > 2) ficha.add(fumaca(this, 640, y - 20, it.r, 90, 0.8));
    ficha.add(casaItem(this, 640, y, { lado: 108, img: it.img, raridade: it.r }));
    linha(-24, nomeDe(foco), 29, { titulo: true, color: r.cor });
    const v = linha(20, `${it.dado} ${valorDe(foco)}`, 27);
    const dif = valorDe(foco) - valorDe(jogo.veste[s.cls][it.lugar]);
    if (!usando && dif) linha(20, dif > 0 ? `+${dif}` : String(dif), 27, { color: dif > 0 ? '#8ee07a' : '#ff7d68' }, 712 + v.width + 14);
    if (usando && it.lugar === 'arma') return; // a arma só se troca
    ficha.add(botao(this, 1130, y, 190, 80, usando ? 'Tirar' : 'Equipar', () => this.trocar(it.lugar, usando), { principal: !usando, tam: 30 }));
  }
  usar(id) {
    if (!usarPocao(this.estado.cls, id)) return;
    tocar(this, 'item', 0.4);
    if (!jogo.pocoes[id]) this.estado.foco = null;
    this.desenhar();
  }
  trocar(lugar, usando) {
    const s = this.estado;
    if (!(usando ? desequipar(s.cls, lugar) : equipar(s.foco))) return;
    tocar(this, lugar === 'arma' ? 'espada' : 'martelo', 0.4);
    if (usando) Object.assign(s, { foco: null, pagina: 0 });
    this.desenhar();
    if (lugar !== 'arma') this.boneco.brilhar();
  }
}
