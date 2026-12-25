// Catálogo do design system: usa as mesmas peças do jogo. Os itens, números e quantidades daqui são só amostra.
// No site: /design/ (cópia de jogo/, com design.html no lugar do index.html). No Mac: jogo/rodar.sh e http://127.0.0.1:8766/design.html (#1 a #5 abre direto numa página).
import { L, A, COR, BARRA, RARIDADE } from './cores.js';
import { CLASSES, atributos } from './dados.js';
import { ITENS as TABELA, DUAS_ARMAS, aoVestir, fixo, valorDe } from './itens.js';
import { texto, fundo, painel, botao, barra } from './interface.js';
import { tocar } from './som.js';
import { POCOES, BAUS, ICONES, carregarPecas, carregarRoupas, caber, casaItem, abas, botaoIcone, contador, bau, boneco, fumaca } from './pecas.js';
import { Carga } from './cenas/carga.js';
import { caberNaTela } from './aparelho.js';

const PAGINAS = ['Peças', 'Itens', 'Mochila', 'Baú', 'Menu'];
const ITENS = [
  { nome: 'Espada de aço', img: 'arma-warrior-5', r: 'raro', tipo: 'Armas', dado: 'Ataque', v: '+5' },
  { nome: 'Cajado de cristal', img: 'arma-mage-5', r: 'epico', tipo: 'Armas', dado: 'Ataque', v: '+4' },
  { nome: 'Arco reforçado', img: 'arma-rogue-5', r: 'raro', tipo: 'Armas', dado: 'Ataque', v: '+4' },
  { nome: 'Martelo de ferro', img: 'arma-dwarf-5', r: 'lendario', tipo: 'Armas', dado: 'Ataque', v: '+4' },
  { nome: 'Espada gasta', img: 'arma-warrior-1', r: 'comum', tipo: 'Armas', dado: 'Ataque', v: '+0' },
  { nome: 'Arco simples', img: 'arma-rogue-1', r: 'comum', tipo: 'Armas', dado: 'Ataque', v: '+0', em: true },
  { nome: 'Poção de vida', img: 'pocao-vida', tipo: 'Poções', dado: 'Vida', qtd: 5 },
  { nome: 'Poção de força', img: 'pocao-forca', tipo: 'Poções', dado: 'Ataque', qtd: 2 },
  { nome: 'Poção de proteção', img: 'pocao-protecao', tipo: 'Poções', dado: 'Armadura', qtd: 3 },
  { nome: 'Poção de rapidez', img: 'pocao-rapidez', tipo: 'Poções', dado: 'Velocidade', qtd: 1 },
  { nome: 'Poção de mana', img: 'pocao-mana', tipo: 'Poções', dado: 'MP', qtd: 2 },
];
const mao = (id, r = 'comum') => ({ id, r, ...TABELA[id] });
const roupa = (de, n, lugar, nome, r, v) => ({ id: `${de}-${lugar}-${n}`, nome, de, n, r, v, img: `icone-${de}-${lugar}-${n}`, tipo: 'Roupas', lugar, dado: 'Armadura' });
// a primeira de cada herói é a que ele já está usando
const ARMAS = [mao('espada-gasta'), mao('espada-aco', 'raro'), mao('cajado-galho'), mao('cajado-cristal', 'epico'),
  mao('arco-simples'), mao('arco-reforcado', 'raro'), mao('martelo-pedra'), mao('martelo-ferro', 'lendario'),
  mao('espadao', 'epico'), mao('martelo-guerra', 'raro'), mao('varinha-galho'), mao('varinha-cristal', 'raro'), mao('orbe', 'epico'), mao('livro-magia', 'raro'),
  mao('adaga-gasta'), mao('adaga-aco', 'raro'), ...['warrior', 'mage', 'dwarf'].flatMap((c) => [mao(`${c}-escudo-5`, 'raro'), mao(`${c}-escudo-10`, 'epico')])];
const conjunto = (de, n, r, pecas) => Object.entries(pecas).map(([lugar, [nome, v]]) => roupa(de, n, lugar, nome, r, v));
const ROUPAS = [
  ...conjunto('warrior', 5, 'raro', { cabeca: ['Elmo de aço', 3], corpo: ['Peitoral de aço', 6], maos: ['Manoplas de aço', 2], pernas: ['Joelheiras de aço', 2], pes: ['Grevas de aço', 2] }),
  ...conjunto('warrior', 10, 'epico', { corpo: ['Peitoral do capitão', 9], maos: ['Manoplas do capitão', 3], pernas: ['Joelheiras do capitão', 3], pes: ['Grevas do capitão', 3] }),
  ...conjunto('mage', 5, 'raro', { cabeca: ['Capuz azul', 1], corpo: ['Manto azul', 3] }),
  ...conjunto('mage', 10, 'epico', { cabeca: ['Capuz do bosque', 2], corpo: ['Manto do bosque', 5] }),
  ...conjunto('rogue', 5, 'raro', { cabeca: ['Capuz de caça', 1], corpo: ['Couro de caça', 4], maos: ['Braceletes de caça', 1], pernas: ['Calça de caça', 1], pes: ['Botas de caça', 1] }),
  ...conjunto('rogue', 10, 'epico', { cabeca: ['Capuz sombrio', 2], corpo: ['Couro reforçado', 6], maos: ['Braceletes reforçados', 2], pernas: ['Joelheiras reforçadas', 2], pes: ['Botas reforçadas', 2] }),
  ...conjunto('dwarf', 5, 'raro', { corpo: ['Cota de malha', 5], maos: ['Luvas de couro', 2], pernas: ['Calça escura', 1], pes: ['Botas de couro', 1] }),
  ...conjunto('dwarf', 10, 'epico', { corpo: ['Placas do clã', 8], maos: ['Manoplas do clã', 3], pernas: ['Joelheiras do clã', 3], pes: ['Grevas do clã', 3] }),
];
// o catálogo mostra a mochila dos quatro da vila
const DO_CATALOGO = CLASSES.filter((c) => ARMAS.some((a) => a.de === c));
const nada = () => {};

class Catalogo extends Phaser.Scene {
  constructor() { super('Titulo'); } // a Carga abre a cena com este nome
  preload() {
    carregarPecas(this);
    carregarRoupas(this, ROUPAS);
  }
  create() {
    const n = Math.min(PAGINAS.length, Math.max(1, Number(location.hash.slice(1)) || 1)) - 1;
    fundo(this, 'batalha-1', 0x4a5688);
    abas(this, 30, 42, PAGINAS, (i) => { location.hash = i + 1; this.scene.restart(); }, { ativa: n });
    [this.pecas, this.itens, this.mochila, this.tesouro, this.menu][n].call(this);
  }
  secao(x, y, t) { texto(this, x, y, t, 30, { titulo: true, color: COR.ouro }).setOrigin(0, 0.5); }

  pecas() {
    painel(this, 330, 395, 600, 610); painel(this, 950, 395, 600, 610);
    this.secao(70, 130, 'Botões');
    botao(this, 180, 200, 220, 70, 'Atacar', nada, { principal: true });
    botao(this, 420, 200, 220, 70, 'Defender', nada);
    botao(this, 180, 295, 220, 70, 'Apagar', nada, { perigo: true });
    botao(this, 420, 295, 220, 70, 'Muralha 8 MP', nada).ligar(false);
    this.secao(70, 375, 'Ícones');
    ICONES.slice(0, 4).forEach((k, i) => botaoIcone(this, 110 + i * 92, 445, k, nada));
    contador(this, 465, 425, 'moeda', 240); contador(this, 465, 475, 'chave', 3);
    this.secao(70, 535, 'Abas');
    abas(this, 70, 600, ['Tudo', 'Armas', 'Poções'], nada, { larg: 160 });
    this.secao(690, 130, 'Barras');
    const g = this.add.graphics();
    Object.keys(BARRA).forEach((t, i) => barra(g, 700, 168 + i * 36, 500, 18, [0.8, 0.55, 0.35, 0.6][i], t));
    this.secao(690, 325, 'Casas');
    casaItem(this, 748, 405); casaItem(this, 862, 405, { img: 'pocao-vida', qtd: 5 });
    casaItem(this, 976, 405, { img: 'arma-rogue-1', raridade: 'comum', em: true }); casaItem(this, 1090, 405, { img: 'arma-warrior-5', raridade: 'raro' }).focar(true);
    this.secao(690, 500, 'Raridade');
    Object.keys(RARIDADE).forEach((r, i) => { casaItem(this, 748 + i * 125, 575, { img: 'arma-warrior-5', raridade: r }); texto(this, 748 + i * 125, 648, ['Comum', 'Raro', 'Épico', 'Lendário'][i], 24, { color: RARIDADE[r].cor }); });
  }
  itens() {
    painel(this, L / 2, 235, 1220, 290); painel(this, L / 2, 545, 1220, 310);
    this.secao(70, 125, 'Poções');
    POCOES.slice(0, 5).forEach((k, i) => { caber(this.add.image(160 + i * 240, 240, k), 170); texto(this, 160 + i * 240, 348, ITENS[6 + i].nome, 26); });
    this.secao(70, 425, 'Baús');
    BAUS.forEach((k, i) => { caber(this.add.image(160 + i * 390, 555, k), 170); caber(this.add.image(335 + i * 390, 555, `${k}-aberto`), 170); texto(this, 248 + i * 390, 668, ['Madeira', 'Ferro', 'Forja'][i], 26); });
  }
  mochila() {
    painel(this, 285, 395, 510, 610); painel(this, 900, 395, 700, 610);
    contador(this, 1080, 42, 'moeda', 240); contador(this, 1190, 42, 'chave', 3);
    // todos começam só com a arma, na roupa de baixo; o resto fica na mochila
    const veste = Object.fromEntries(DO_CATALOGO.map((c) => [c, { arma: ARMAS.find((a) => a.de === c), ...(c === 'rogue' && { apoio: ARMAS.find((a) => a.perto) }) }]));
    let bolsa = [...ARMAS, ...ROUPAS].filter((i) => !Object.values(veste[i.de]).includes(i)).concat(ITENS.filter((i) => i.qtd));
    const s = this.estado = { cls: 'warrior', tipo: null, foco: null };
    const esq = this.add.container(), casas = this.add.container(), ficha = this.add.container();
    const nivel = 3, previa = (it, lugar) => aoVestir(veste[s.cls], bolsa.filter((i) => i.id), it, lugar);

    const verFicha = (it, onde) => {
      ficha.removeAll(true);
      if (!it) return;
      const cor = RARIDADE[it.r]?.cor ?? COR.ouro;
      if (RARIDADE[it.r]?.marcas > 2) ficha.add(fumaca(this, 640, 600, it.r, 90, 0.8));
      ficha.add([casaItem(this, 640, 620, { lado: 108, img: it.img, raridade: it.r }), texto(this, 712, 595, it.nome, 29, { titulo: true, color: cor }).setOrigin(0, 0.5)]);
      if (it.lugar) {
        const v = texto(this, 712, 640, `${it.dado} ${valorDe(it)}`, 27).setOrigin(0, 0.5), r = !onde && previa(it);
        ficha.add(v);
        const campo = it.dado === 'MP' ? 'mp' : it.dado === 'Armadura' ? 'armadura' : it.perto ? 'atkPerto' : 'atk';
        const dif = r ? atributos(s.cls, nivel, r.veste)[campo] - atributos(s.cls, nivel, veste[s.cls])[campo] : 0;
        if (dif) ficha.add(texto(this, 712 + v.width + 14, 640, dif > 0 ? `+${dif}` : String(dif), 27, { color: dif > 0 ? '#8ee07a' : '#ff7d68' }).setOrigin(0, 0.5));
      } else ficha.add(texto(this, 712, 640, it.dado, 27).setOrigin(0, 0.5));
      if (it.lugar && !onde && it.lugar === 'arma' && !it.duas && DUAS_ARMAS.includes(s.cls)) {
        ['arma', 'apoio'].forEach((lugar, k) => {
          const b = botao(this, 1082 + k * 106, 620, 96, 76, '', () => trocar(it, null, lugar), { principal: true });
          b.add(caber(this.add.image(0, -1, 'lugar-maos'), 52).setFlipX(k === 1).setTintMode(Phaser.TintModes.FILL).setTint(0xfff1d6));
          ficha.add(b.ligar(!!previa(it, lugar)));
        });
        return;
      }
      if (onde && fixo(it, onde)) return;
      const b = botao(this, 1130, 620, 190, 76, it.qtd ? 'Usar' : onde ? 'Tirar' : 'Equipar', () => { if (it.lugar) trocar(it, onde); }, { principal: !onde, tam: 30 });
      ficha.add(b.ligar(!it.lugar || !!onde || !!previa(it)));
    };
    const trocar = (it, onde, lugar) => {
      const v = veste[s.cls];
      if (onde) { delete v[onde]; bolsa.unshift(it); } else {
        const r = previa(it, lugar);
        if (!r) return;
        bolsa.splice(bolsa.indexOf(it), 1, ...r.saem);
        bolsa = bolsa.filter((i) => !Object.values(r.veste).includes(i));
        veste[s.cls] = r.veste;
      }
      tocar(this, it.tipo === 'Armas' ? 'espada' : 'martelo', 0.4);
      s.foco = onde ? null : it;
      desenhar();
      if (it.tipo !== 'Armas') s.boneco.brilhar();
    };
    const desenhar = () => {
      esq.removeAll(true); casas.removeAll(true);
      const v = veste[s.cls];
      DO_CATALOGO.forEach((c, i) => {
        const h = casaItem(this, 105 + i * 120, 150, { lado: 88, img: `retrato-${c}`, cb: () => { s.cls = c; s.foco = null; desenhar(); } });
        esq.add(h.focar(c === s.cls));
      });
      const duas = v.arma.duas, equipado = duas ? { ...v, apoio: { ...v.arma, apagado: true } } : v;
      s.boneco = boneco(this, 285, 418, { cls: s.cls, equipado, cb: (l) => { const i = v[l] ?? (l === 'apoio' && duas ? v.arma : null); if (i) { s.foco = i; desenhar(); } } });
      esq.add(s.boneco);
      const at = atributos(s.cls, nivel, v);
      const linhas = [['Vida', at.vida], ...(at.atkPerto === undefined ? [['Ataque', at.atk]] : [['Arco', at.atk], ['Adaga', at.atkPerto]]), ['Armadura', at.armadura]];
      linhas.forEach(([r, n], i) => {
        const a = texto(this, 70 + (linhas.length > 3 ? [0, 105, 210, 325] : [0, 125, 280])[i], 658, r, linhas.length > 3 ? 23 : 26).setOrigin(0, 0.5);
        esq.add([a, texto(this, a.x + a.width + 6, 658, String(n), linhas.length > 3 ? 23 : 26, { color: COR.ouro }).setOrigin(0, 0.5)]);
      });
      const lista = bolsa.filter((i) => (!i.de || i.de === s.cls) && (!s.tipo || i.tipo === s.tipo)); // só o que serve no herói
      const onde = Object.keys(v).find((l) => v[l] === s.foco);
      if (!s.foco) s.foco = lista[0] ?? null;
      for (let k = 0; k < 18; k++) {
        const it = lista[k], c = casaItem(this, 620 + (k % 6) * 112, 252 + Math.floor(k / 6) * 112, { lado: 98, img: it?.img, qtd: it?.qtd, raridade: it?.r, cb: it && (() => { s.foco = it; desenhar(); }) });
        casas.add(c.focar(!!it && it === s.foco));
      }
      if (onde) s.boneco.casas[onde].focar(true);
      verFicha(s.foco, onde);
    };
    abas(this, 572, 145, ['Tudo', 'Armas', 'Roupas', 'Poções'], (i) => { s.tipo = [null, 'Armas', 'Roupas', 'Poções'][i]; s.foco = null; desenhar(); }, { larg: 156 });
    desenhar();
  }
  tesouro() {
    painel(this, L / 2, 395, 1220, 610);
    [['bau-madeira', 'comum', ARMAS[4]], ['bau-madeira', 'raro', ARMAS[1]], ['bau-ferro', 'epico', ROUPAS.find((i) => i.nome === 'Manto do bosque')], ['bau-forja', 'lendario', ARMAS[7]]].forEach(([k, r, it], i) => {
      const x = 190 + i * 300;
      bau(this, x, 430, k, 160, { raridade: r, aoAbrir: () => {
        const c = casaItem(this, x, 330, { lado: 110, img: it.img, raridade: r }).setScale(0.2);
        const t = texto(this, x, 610, it.nome, 28, { color: RARIDADE[r].cor }).setAlpha(0);
        this.tweens.chain({ targets: c, tweens: [{ y: 215, scale: 1, duration: 380, ease: 'Back.easeOut' }, { y: 525, delay: 350, duration: 380, ease: 'Quad.easeInOut' }] });
        this.tweens.add({ targets: t, alpha: 1, delay: 1050, duration: 250 });
      } });
    });
    botao(this, 1130, 42, 200, 60, 'De novo', () => this.scene.restart(), { tam: 26 });
  }
  menu() {
    painel(this, L / 2, 395, 460, 590);
    texto(this, L / 2, 155, 'Menu', 52, { titulo: true, color: COR.ouro });
    [['Continuar', true], ['Mochila'], ['Grupo'], ['Mapa'], ['Início']].forEach(([n, principal], i) => botao(this, L / 2, 245 + i * 92, 340, 76, n, nada, { principal, tam: 32 }));
  }
}

window.catalogo = true; // a Carga não mexe na cópia do jogo guardada para abrir sem internet
window.jogo = new Phaser.Game({
  type: Phaser.AUTO, parent: 'jogo', width: L, height: A, backgroundColor: '#0a0708',
  scale: { mode: Phaser.Scale.FIT, autoCenter: Phaser.Scale.CENTER_BOTH }, scene: [Carga, Catalogo],
  loader: { imageLoadType: 'HTMLImageElement' }, // o padrão usa blob:, que a política de segurança do site bloqueia
});
window.jogo.events.once(Phaser.Core.Events.READY, () => caberNaTela(window.jogo));
