// As lojas das cidades. Quem atende aparece à esquerda; o que cada uma faz está em LOJAS (cidades.js) e as regras do negócio, em progresso.js.
import { jogo, condicao, cansado, descansar, comprarPocao, abrirBanca, comprarPeca, comprarArma, vender, melhorar, diferenca, acenderVela, quadro, aceitar, desistir, receber } from '../progresso.js';
import { ITENS, POCAO, PRECO, MAX_MELHORIA, ARMAS_DE_LOJA, valorDe, nomeDe } from '../itens.js';
import { LISTA, feitoDe, totalDe, cumprida } from '../missoes.js';
import { CIDADES, LOJAS } from '../cidades.js';
import { HEROIS, lugarDaEtapa, atributos, nivelDe, exclusivoDe } from '../dados.js';
import { MORADORES, falaDe } from '../falas.js';
import { L, COR, RARIDADE } from '../cores.js';
import { texto, fundo, painel, botao, trocarCena, entrar, barraVida, barraMp } from '../interface.js';
import { casaItem, abas, fumaca, contador, caber, POCOES } from '../pecas.js';
import { clima, tocar } from '../som.js';

const POR_PAGINA = 18;

export class Loja extends Phaser.Scene {
  constructor() { super('Loja'); }
  create({ quem }) {
    entrar(this);
    this.quem = quem;
    const { cidade, titulo, tipo } = LOJAS[quem];
    Object.assign(this, { cidade, tipo, lista: false });
    clima(this, jogo.brasas >= CIDADES[cidade].forja.brasa ? 'forja' : cidade === 'vila' ? 'misterio' : cidade);
    fundo(this, lugarDaEtapa(jogo.etapa).fundo, 0x39426b);
    this.titulo = texto(this, L / 2, 42, titulo, 44, { titulo: true, color: COR.ouro });
    botao(this, 1170, 42, 160, 60, 'Voltar', () => { if (this.lista) this.verLista(false); else trocarCena(this, 'Cidade', { n: quem, cidade }); }, { principal: true });
    painel(this, 215, 395, 370, 610); painel(this, 835, 395, 830, 610);
    const rosto = this.add.image(215, 255, `retrato-${quem}`);
    rosto.setScale(270 / rosto.height);
    texto(this, 215, 420, MORADORES[quem].nome, 30, { titulo: true, color: COR.ouro });
    texto(this, 215, 455, falaDe(quem, jogo.brasas), 30, { align: 'center', wordWrap: { width: 320 } }).setOrigin(0.5, 0);
    this.saldo = null; this.conteudo = this.add.container();
    if (tipo === 'armas') {
      this.estado = { melhorando: false };
      abas(this, 443, 140, ['Comprar', 'Melhorar'], (i) => { this.estado = { melhorando: i === 1 }; this.desenhar(); }, { larg: 180, alt: 60 });
    }
    if (tipo === 'banca') {
      abrirBanca(cidade);
      this.estado = { vendendo: false, foco: null, pagina: 0 };
      abas(this, 443, 140, ['Comprar', 'Vender'], (i) => { this.estado = { vendendo: i === 1, foco: null, pagina: 0 }; this.desenhar(); }, { larg: 180, alt: 60 });
    }
    this.desenhar();
  }
  desenhar() {
    this.saldo?.destroy();
    this.saldo = contador(this, 940, 42, 'moeda', jogo.moedas);
    this.conteudo.removeAll(true);
    ({ descanso: this.lista ? this.missoes : this.taverna, pocoes: this.tenda, banca: this.mercado, melhorar: this.ferreiro, armas: this.armas, vela: this.capela })[this.tipo].call(this);
  }
  por(o) { this.conteudo.add(o); return o; }
  linha(x, y, str, tam = 27, extra) { return this.por(texto(this, x, y, str, tam, extra).setOrigin(0, 0.5)); }
  // Botão com o preço ao lado do nome. Desligado quando não dá para fazer: falta moeda ou não há o que comprar.
  pago(x, y, w, rotulo, preco, pode, cb, custo = preco) { // `custo`: o que sai do bolso; na venda, nada
    const b = botao(this, x, y, w, 84, rotulo, cb, { principal: true, tam: 30 });
    const nome = b.list[1], icone = caber(this.add.image(0, 0, 'icone-moeda'), 32), valor = texto(this, 0, 0, String(preco), 30, { color: COR.ouro });
    const ini = -(nome.width + 56 + valor.width) / 2;
    nome.setX(ini + nome.width / 2); icone.setX(ini + nome.width + 30); valor.setX(ini + nome.width + 56 + valor.width / 2);
    b.add([icone, valor]);
    b.ligado = true;
    return this.por(b.ligar(pode && jogo.moedas >= custo));
  }
  feito(ok, som = 'item') {
    if (!ok) return;
    tocar(this, som, 0.4);
    this.desenhar();
  }

  taverna() {
    const g = this.por(this.add.graphics());
    jogo.grupo.forEach((c, i) => {
      const y = 158 + i * 108, at = atributos(c, nivelDe(jogo.xp), jogo.veste[c]), u = condicao(c);
      this.por(casaItem(this, 505, y, { lado: 88, img: `retrato-${c}` }));
      this.linha(575, y - 30, HEROIS[c].nome, 27, { titulo: true, color: COR.ouro });
      this.linha(575, y + 4, 'Vida', 24);
      barraVida(g, 650, y - 3, 420, 16, u.vida / at.vida, true);
      this.linha(1090, y + 4, `${u.vida}/${at.vida}`, 24, { color: COR.ouro });
      this.linha(575, y + 34, 'MP', 24);
      barraMp(g, 650, y + 27, 420, 16, u.mp / at.mp);
      this.linha(1090, y + 34, `${u.mp}/${at.mp}`, 24, { color: COR.ouro });
    });
    const comLista = LOJAS[this.quem].missoes;
    this.pago(comLista ? 640 : 835, 625, 320, 'Descansar', PRECO.descanso, cansado(), () => this.feito(descansar()));
    if (comLista) this.por(botao(this, 1030, 625, 360, 84, 'Lista de Missões', () => this.verLista(true), { principal: true, tam: 30 }));
  }
  verLista(v) {
    this.lista = v;
    this.titulo.setText(v ? 'Lista de Missões' : LOJAS[this.quem].titulo);
    this.desenhar();
  }
  // Três missões; aceita, só uma por vez.
  missoes() {
    const { ativa } = jogo.missoes;
    quadro().forEach((id, i) => {
      const m = LISTA[id], y = 190 + i * 198, minha = ativa?.id === id, fez = minha && cumprida(m, ativa.p);
      const g = this.por(this.add.graphics());
      g.fillStyle(COR.noite, 0.45).fillRoundedRect(450, y - 88, 770, 178, 12).lineStyle(2, COR.ouroN, minha ? 0.9 : 0.25).strokeRoundedRect(450, y - 88, 770, 178, 12);
      this.linha(476, y - 52, m.nome, 31, { titulo: true, color: COR.ouro });
      this.linha(476, y - 2, m.texto, 26, { wordWrap: { width: 490 } });
      this.linha(476, y + 55, `+${m.xp} XP`, 28, { color: COR.ouro });
      this.por(contador(this, 640, y + 55, 'moeda', `+${m.moedas}`));
      if (minha) this.por(texto(this, 1080, y - 52, `${feitoDe(m, ativa.p)}/${totalDe(m)}`, 34, { color: fez ? COR.ouro : COR.osso }));
      const [rotulo, cb] = fez ? ['Receber', () => this.feito(receber())] : minha ? ['Desistir', () => this.feito(desistir(), 'toque')] : ['Aceitar', () => this.feito(aceitar(id), 'toque')];
      this.por(botao(this, 1080, y + 28, 230, 80, rotulo, cb, { principal: !minha || fez, tam: 30 }).ligar(minha || !ativa));
    });
  }

  tenda() {
    POCOES.forEach((id, i) => {
      const y = 160 + i * 112;
      this.por(casaItem(this, 505, y, { lado: 88, img: id }));
      this.linha(575, y, POCAO[id].nome, 29, { titulo: true, color: COR.ouro });
      this.linha(910, y, `×${jogo.pocoes[id]}`, 30);
      this.pago(1110, y, 240, 'Comprar', PRECO.pocao[id], jogo.pocoes[id] < 99, () => this.feito(comprarPocao(id)));
    });
  }

  mercado() {
    const s = this.estado, lista = s.vendendo ? jogo.bolsa : abrirBanca(this.cidade);
    const paginas = Math.max(1, Math.ceil(lista.length / POR_PAGINA));
    s.pagina = Math.min(s.pagina, paginas - 1);
    if (!lista.includes(s.foco)) s.foco = (!s.vendendo && lista[s.pagina * POR_PAGINA]) || null; // para vender, só o que foi tocado: um segundo toque no botão não leva o item seguinte
    for (let k = 0; k < POR_PAGINA; k++) {
      const e = lista[s.pagina * POR_PAGINA + k];
      const c = casaItem(this, 555 + (k % 6) * 112, 233 + Math.floor(k / 6) * 108, { lado: 98, img: e && ITENS[e.id].img, raridade: e?.r, cb: e && (() => { s.foco = e; this.desenhar(); }) });
      this.por(c.focar(!!e && e === s.foco));
    }
    if (paginas > 1) {
      const virar = (d) => { Object.assign(s, { pagina: s.pagina + d, foco: null }); this.desenhar(); };
      this.por(botao(this, 725, 532, 110, 50, '‹', () => virar(-1), { tam: 34 }).ligar(s.pagina > 0));
      this.por(texto(this, 835, 532, `${s.pagina + 1}/${paginas}`, 28));
      this.por(botao(this, 945, 532, 110, 50, '›', () => virar(1), { tam: 34 }).ligar(s.pagina < paginas - 1));
    }
    const foco = s.foco, y = 630;
    if (!foco) return;
    const it = ITENS[foco.id], r = RARIDADE[foco.r];
    if (r.marcas > 2) this.por(fumaca(this, 490, y - 20, foco.r, 90, 0.8));
    this.por(casaItem(this, 490, y, { lado: 108, img: it.img, raridade: foco.r }));
    const dono = exclusivoDe(foco.id), meio = y + (dono ? 2 : 20); // com a terceira linha, as outras sobem
    this.linha(562, y - (dono ? 36 : 24), nomeDe(foco), 29, { titulo: true, color: r.cor });
    if (dono) this.linha(562, y + 36, dono, 24);
    const v = this.linha(562, meio, `${it.dado} ${valorDe(foco)}`), dif = diferenca(foco); // comparado com o que o herói veste
    if (dif) this.linha(562 + v.width + 14, meio, dif > 0 ? `+${dif}` : String(dif), 27, { color: dif > 0 ? '#8ee07a' : '#ff7d68' });
    this.por(casaItem(this, 940, y, { lado: 72, img: `retrato-${it.de}` }));
    if (s.vendendo) this.pago(1110, y, 230, 'Vender', PRECO.venda[foco.r], true, () => this.feito(vender(foco)), 0);
    else this.pago(1110, y, 230, 'Comprar', PRECO.peca[foco.r], true, () => this.feito(comprarPeca(foco, this.cidade)));
  }

  ferreiro() {
    jogo.grupo.forEach((c, i) => {
      const y = 165 + i * 135, a = jogo.veste[c].arma, it = ITENS[a.id];
      this.por(casaItem(this, 500, y, { lado: 80, img: `retrato-${c}` }));
      this.por(casaItem(this, 600, y, { lado: 98, img: it.img, raridade: a.r }));
      this.linha(668, y - 22, nomeDe(a), 29, { titulo: true, color: RARIDADE[a.r].cor });
      this.linha(668, y + 22, `${it.dado} ${valorDe(a)}`);
      this.pago(1110, y, 240, 'Melhorar', PRECO.melhorar, (a.m ?? 0) < MAX_MELHORIA, () => this.feito(melhorar(c), 'martelo'));
    });
  }

  // Armas que só esta cidade vende, uma por herói.
  armas() {
    if (this.estado.melhorando) { this.ferreiro(); return; }
    ARMAS_DE_LOJA.forEach((id, i) => {
      const y = 228 + i * 122, it = ITENS[id], item = { id, r: 'comum' }, dif = diferenca(item);
      this.por(casaItem(this, 500, y, { lado: 80, img: `retrato-${it.de}` }));
      this.por(casaItem(this, 600, y, { lado: 98, img: it.img, raridade: 'comum' }));
      this.linha(668, y - 22, it.nome, 29, { titulo: true, color: RARIDADE.comum.cor });
      const v = this.linha(668, y + 22, `${it.dado} ${valorDe(item)}`);
      if (dif) this.linha(668 + v.width + 14, y + 22, dif > 0 ? `+${dif}` : String(dif), 27, { color: dif > 0 ? '#8ee07a' : '#ff7d68' });
      this.pago(1110, y, 240, 'Comprar', PRECO.armaDeLoja, true, () => this.feito(comprarArma(id)));
    });
  }

  capela() {
    const im = this.por(this.add.image(835, 270, 'vela'));
    im.setScale(230 / im.height).setAlpha(jogo.vela ? 1 : 0.92);
    this.por(texto(this, 835, 430, 'Vela da Coveira', 36, { titulo: true, color: COR.ouro }));
    this.por(texto(this, 835, 495, 'Na próxima luta, esqueleto que cai não se levanta', 29, { wordWrap: { width: 640 }, align: 'center' }));
    this.pago(835, 610, 320, 'Acender', PRECO.vela, !jogo.vela, () => this.feito(acenderVela()));
  }
}
