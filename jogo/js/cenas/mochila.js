// Mochila: o boneco com o que cada herói veste, os itens guardados e as poções.
import { jogo, equipar, desequipar, podeEquipar, podeTirar, diferenca, usarPocao, condicao, nivelDoHeroi, feridos } from '../progresso.js';
import { ITENS, POCAO, LUGARES_EM_USO, DUAS_ARMAS, fixo, valorDe, nomeDe, efeitoDe, quemUsa } from '../itens.js';
import { L, COR, RARIDADE } from '../cores.js';
import { texto, fundo, painel, botao, trocarCena, entrar } from '../interface.js';
import { RUNAS, efeitoDaRuna } from '../runas.js';
import { lugarDaEtapa, atributos, exclusivoDe } from '../dados.js';
import { casaItem, boneco, abas, fumaca, contador, caber, ponto } from '../pecas.js';
import { ehMelhor, temMelhor, equiparMelhor } from '../melhor.js';
import { tocar } from '../som.js';
import { alvo } from './livro.js';

const TIPOS = [null, 'Armas', 'Roupas', 'Poções', 'Acessórios'], POR_PAGINA = 18;
const item = (i) => ({ ...ITENS[i.id], r: i.r }); // o salvo é só { id, r, m }: o resto vem da tabela

export class Mochila extends Phaser.Scene {
  constructor() { super('Mochila'); }
  // `tipo`, `pagina` e `foco`: onde estava quem volta do livro dos monstros
  create({ de = 'Mapa', n, cls, volta, tipo = null, pagina = 0, foco = null } = {}) {
    entrar(this);
    fundo(this, lugarDaEtapa(jogo.etapa).fundo, 0x39426b);
    texto(this, L / 2, 42, 'Mochila', 44, { titulo: true, color: COR.ouro });
    contador(this, 940, 42, 'moeda', jogo.moedas);
    botao(this, 1170, 42, 160, 60, 'Voltar', () => trocarCena(this, de, volta ?? { n }), { principal: true });
    this.bMelhor = botao(this, 180, 42, 270, 60, 'Equipar melhor', () => this.equiparMelhor(), { tam: 26 });
    alvo(botao(this, 420, 42, 180, 60, 'Monstros', () => {
      const { cls, tipo, pagina, foco } = this.estado;
      trocarCena(this, 'Livro', { volta: { de, n, volta, cls, tipo, pagina, foco } });
    }, { tam: 26 }));
    alvo(botao(this, 820, 42, 130, 60, 'Magias', () => {
      const { cls, tipo, pagina, foco } = this.estado;
      trocarCena(this, 'Magias', { cls, volta: { de, n, volta, cls, tipo, pagina, foco } });
    }, { tam: 26 }));
    painel(this, 285, 395, 510, 610); painel(this, 900, 395, 700, 610);
    // `foco`: o próprio item salvo (da bolsa ou vestido) ou o id de uma poção
    this.estado = { cls: jogo.liberados.includes(cls) ? cls : jogo.grupo[0], tipo, foco, pagina };
    this.esq = this.add.container(); this.casas = this.add.container(); this.ficha = this.add.container();
    abas(this, 555, 145, ['Tudo', 'Armas', 'Roupas', 'Poções', 'Acessórios'], (i) => { Object.assign(this.estado, { tipo: TIPOS[i], foco: null, pagina: 0 }); this.desenhar(); }, { larg: 132, alt: 60, ativa: TIPOS.indexOf(tipo) });
    this.desenhar();
  }
  // Só o que serve no herói (amuleto e fivela não têm dono: servem em todos), e as poções que ele tem.
  lista() {
    const { cls, tipo } = this.estado;
    const itens = jogo.bolsa.filter((i) => (quemUsa(i.id, cls) ?? cls) === cls && (!tipo || ITENS[i.id].tipo === tipo))
      .map((i) => ({ chave: i, img: ITENS[i.id].img, raridade: i.r }));
    const pocoes = !tipo || tipo === 'Poções' ? Object.keys(POCAO).filter((k) => jogo.pocoes[k] > 0).map((k) => ({ chave: k, img: k, qtd: jogo.pocoes[k] })) : [];
    // as pedras são de todos: aparecem em Tudo e em Armas, depois do resto
    const runas = !tipo || tipo === 'Armas' ? Object.keys(RUNAS).filter((k) => jogo.runas[k] > 0).map((k) => ({ chave: `runa-${k}`, img: `runa-${k}`, qtd: jogo.runas[k] })) : [];
    return itens.concat(pocoes, runas);
  }
  desenhar() {
    const s = this.estado, veste = jogo.veste[s.cls];
    this.esq.removeAll(true); this.casas.removeAll(true);
    // todos, inclusive quem está fora do grupo; com mais de quatro, as casas encolhem para caber no painel
    const passo = Math.min(120, 390 / Math.max(1, jogo.liberados.length - 1)), lado = Math.min(88, passo - 4);
    jogo.liberados.forEach((c, i) => {
      const h = casaItem(this, 105 + i * passo, 150, { lado, img: `retrato-${c}`, cb: () => { Object.assign(s, { cls: c, foco: null, pagina: 0 }); this.desenhar(); } });
      if (temMelhor(c)) h.add(ponto(this, lado / 2 - 8, 8 - lado / 2));
      this.esq.add(h.focar(c === s.cls));
    });
    const equipado = Object.fromEntries(Object.entries(veste).map(([l, i]) => [l, item(i)]));
    const duas = ITENS[veste.arma.id].duas;
    if (duas) equipado.apoio = { ...equipado.arma, apagado: true }; // a segunda casa mostra a mesma arma
    const tocado = (l) => { const i = veste[l] ?? (l === 'apoio' && duas ? veste.arma : null); if (i) { s.foco = i; this.desenhar(); } };
    this.boneco = boneco(this, 285, 418, { cls: s.cls, equipado, lugares: LUGARES_EM_USO, cb: tocado });
    this.esq.add(this.boneco);
    const at = atributos(s.cls, nivelDoHeroi(s.cls), veste);
    const agora = condicao(s.cls);
    // o Ladino tem um ataque para o arco e outro para a adaga
    const ataque = at.atkPerto === undefined ? [['Ataque', at.atk, 100, 678], ['Armadura', at.armadura, 320, 678]]
      : [['Arco', at.atk, 100, 678], ['Adaga', at.atkPerto, 232, 678], ['Armadura', at.armadura, 374, 678]];
    [['Vida', `${agora.vida}/${at.vida}`, 100, 646], ['MP', `${agora.mp}/${at.mp}`, 320, 646], ...ataque].forEach(([r, v, x, y]) => {
      const a = texto(this, x, y, r, 26).setOrigin(0, 0.5);
      this.esq.add([a, texto(this, a.x + a.width + 8, y, String(v), 26, { color: COR.ouro }).setOrigin(0, 0.5)]);
    });

    const lista = this.lista(), paginas = Math.max(1, Math.ceil(lista.length / POR_PAGINA));
    s.pagina = Math.min(s.pagina, paginas - 1);
    s.foco ??= lista[s.pagina * POR_PAGINA]?.chave ?? null;
    for (let k = 0; k < POR_PAGINA; k++) {
      const e = lista[s.pagina * POR_PAGINA + k];
      const c = casaItem(this, 620 + (k % 6) * 112, 244 + Math.floor(k / 6) * 108, { lado: 98, img: e?.img, qtd: e?.qtd, raridade: e?.raridade, cb: e && (() => { s.foco = e.chave; this.desenhar(); }) });
      if (e && typeof e.chave !== 'string' && ehMelhor(e.chave, s.cls)) c.add(ponto(this, 40, -40));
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
    const onde = Object.keys(veste).find((l) => veste[l] === s.foco); // em que mão ou parte do corpo está
    if (onde) this.boneco.casas[onde]?.focar(true);
    this.bMelhor.ligar(temMelhor(s.cls));
    this.verFicha(onde);
  }
  equiparMelhor() {
    if (!equiparMelhor(this.estado.cls)) return;
    Object.assign(this.estado, { foco: null, pagina: 0 });
    tocar(this, 'equipar', 0.4);
    this.desenhar();
    this.boneco.brilhar();
  }
  verFicha(onde) {
    const s = this.estado, foco = s.foco, ficha = this.ficha, y = 628;
    ficha.removeAll(true);
    if (!foco) return;
    const linha = (dy, str, tam, extra, x = 712) => { const t = texto(this, x, y + dy, str, tam, extra).setOrigin(0, 0.5); ficha.add(t); return t; };
    if (typeof foco === 'string' && foco.startsWith('runa-')) {
      const id = foco.slice(5);
      ficha.add(casaItem(this, 640, y, { lado: 108, img: foco, qtd: jogo.runas[id] }));
      linha(-24, RUNAS[id].nome, 29, { titulo: true, color: COR.ouro });
      linha(20, efeitoDaRuna(id), 27);
      return;
    }
    if (typeof foco === 'string') { // poção: aqui só as de vida e de mana se usam
      ficha.add(casaItem(this, 640, y, { lado: 108, img: foco, qtd: jogo.pocoes[foco] }));
      linha(-24, POCAO[foco].nome, 29, { titulo: true, color: COR.ouro });
      linha(20, efeitoDe(foco), 27);
      if (POCAO[foco].grupo) { ficha.add(botao(this, 1130, y, 190, 80, 'Usar', () => this.usar(foco), { principal: true, tam: 30 }).ligar(feridos().length > 0)); return; }
      const campo = POCAO[foco].cura ? 'vida' : POCAO[foco].mp ? 'mp' : null;
      if (!campo) return;
      const max = atributos(s.cls, nivelDoHeroi(s.cls), jogo.veste[s.cls])[campo];
      ficha.add(botao(this, 1130, y, 190, 80, 'Usar', () => this.usar(foco), { principal: true, tam: 30 }).ligar(condicao(s.cls)[campo] < max));
      return;
    }
    const it = item(foco), r = RARIDADE[it.r];
    if (r.marcas > 2) ficha.add(fumaca(this, 640, y - 20, it.r, 90, 0.8));
    ficha.add(casaItem(this, 640, y, { lado: 108, img: it.img, raridade: it.r }));
    const dono = exclusivoDe(foco.id, jogo.liberados), meio = dono ? 2 : 20; // com a terceira linha, as outras sobem
    linha(dono ? -36 : -24, nomeDe(foco), 29, { titulo: true, color: r.cor });
    if (dono) linha(36, dono, 24);
    const v = linha(meio, `${it.dado} ${valorDe(foco)}`, 27);
    const dif = onde ? 0 : diferenca(foco, undefined, s.cls);
    if (dif) linha(meio, dif > 0 ? `+${dif}` : String(dif), 27, { color: dif > 0 ? '#8ee07a' : '#ff7d68' }, 712 + v.width + 14);
    if (onde) {
      if (!fixo(foco, onde)) ficha.add(botao(this, 1130, y, 190, 80, 'Tirar', () => this.tirar(onde), { tam: 30 }).ligar(podeTirar(s.cls, onde)));
      return;
    }
    if (it.lugar === 'arma' && !it.duas && DUAS_ARMAS.includes(s.cls)) { // um botão por mão, na ordem das casas
      ['arma', 'apoio'].forEach((lugar, k) => {
        const b = botao(this, 1082 + k * 106, y, 96, 80, '', () => this.equipar(lugar), { principal: true });
        const mao = caber(this.add.image(0, -1, 'lugar-maos'), 52).setFlipX(k === 1).setTintMode(Phaser.TintModes.FILL).setTint(0xfff1d6);
        b.add(mao);
        ficha.add(b.ligar(podeEquipar(foco, lugar, s.cls)));
      });
      return;
    }
    ficha.add(botao(this, 1130, y, 190, 80, 'Equipar', () => this.equipar(), { principal: true, tam: 30 }).ligar(podeEquipar(foco, undefined, s.cls)));
  }
  usar(id) {
    if (!usarPocao(this.estado.cls, id)) return;
    tocar(this, 'item', 0.4);
    if (!jogo.pocoes[id]) this.estado.foco = null;
    this.desenhar();
  }
  equipar(lugar) {
    const { foco, cls } = this.estado;
    if (equipar(foco, lugar, cls)) this.trocou(foco);
  }
  tirar(lugar) {
    const s = this.estado, item = jogo.veste[s.cls][lugar];
    if (!desequipar(s.cls, lugar)) return;
    Object.assign(s, { foco: null, pagina: 0 });
    this.trocou(item);
  }
  trocou(item) {
    const arma = ITENS[item.id].tipo === 'Armas';
    tocar(this, arma ? 'espada' : 'equipar', 0.4);
    this.desenhar();
    if (!arma) this.boneco.brilhar();
  }
}
