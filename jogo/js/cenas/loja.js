// As lojas das cidades. Quem atende aparece à esquerda; o que cada uma faz está em LOJAS (cidades.js) e as regras do negócio, em progresso.js.
import { jogo, gancho, condicao, cansado, descansar, comprarPocao, abrirBanca, comprarPeca, comprarArma, cabeNaBolsa, vender, melhorar, livrosA, comprarLivro, diferenca, acenderVela, quadro, listaDe, bandosEm, aceitar, desistir, receber, nivelDoHeroi, alternarNoGrupo, proximoLugar, comprarLugar, encaixar, tirarRuna, abrirEncaixe } from '../progresso.js';
import { ITENS, serveEm, POCAO, PRECO, LUGARES_EM_USO, melhoravel, precoDeMelhorar, precoDaArma, tetoDoFerreiro, ARMAS_DE_LOJA, valorDe, valorNaMao, nomeDe, efeitoDe, maxDe } from '../itens.js';
import { MAGIAS, comDegrau, descricaoDe } from '../magias.js';
import { iconeDe } from './magias.js';
import { textura } from '../icones.js';
import { LISTA, feitoDe, totalDe, cumprida } from '../missoes.js';
import { CIDADES, LOJAS } from '../cidades.js';
import { HEROIS, lugarDaEtapa, atributos, exclusivoDe, NO_CAMPO } from '../dados.js';
import { MORADORES, falaDe } from '../falas.js';
import { L, COR, RARIDADE } from '../cores.js';
import { pedir } from '../conta.js';
import { texto, fundo, painel, botao, trocarCena, entrar, barraVida, barraMp } from '../interface.js';
import { RUNAS, MAX_ENCAIXES, PRECO_TIRAR, encaixesDe, precoDoEncaixe, golpeRunico, efeitoDaRuna } from '../runas.js';
import { casaItem, abas, fumaca, contador, caber, POCOES } from '../pecas.js';
import { clima, tocar } from '../som.js';

const POR_PAGINA = 18;

// Os retratos de quem usa a peça com dono: o dono e, depois que entra, o Paladino nas do Guerreiro que ele também usa.
const quemCompra = (id) => (ITENS[id].de === 'warrior' && jogo.liberados.includes('paladin') && serveEm(id, 'paladin') ? ['warrior', 'paladin'] : [ITENS[id].de]);
export class Loja extends Phaser.Scene {
  constructor() { super('Loja'); }
  create({ quem }) {
    entrar(this);
    this.quem = quem;
    const { cidade, titulo, tipo } = LOJAS[quem];
    Object.assign(this, { cidade, tipo, lista: false, escolhendo: false, folha: 0 }); // `folha`: a página de heróis, poções, livros ou armas
    clima(this, jogo.brasas >= CIDADES[cidade].forja.brasa ? 'forja' : cidade === 'vila' ? 'misterio' : cidade);
    fundo(this, lugarDaEtapa(jogo.etapa).fundo, 0x39426b);
    this.titulo = texto(this, L / 2, 42, titulo, 44, { titulo: true, color: COR.ouro });
    botao(this, 1170, 42, 160, 60, 'Voltar', () => { if (this.escolhendo) this.verGrupo(false); else if (this.lista) this.verLista(false); else trocarCena(this, 'Cidade', { n: quem, cidade }); }, { principal: true });
    painel(this, 215, 395, 370, 610); painel(this, 835, 395, 830, 610);
    const rosto = this.add.image(215, 255, `retrato-${quem}`);
    rosto.setScale(270 / rosto.height);
    texto(this, 215, 420, MORADORES[quem].nome, 30, { titulo: true, color: COR.ouro });
    texto(this, 215, 455, falaDe(quem, jogo.brasas), 30, { align: 'center', wordWrap: { width: 320 } }).setOrigin(0.5, 0);
    this.saldo = null; this.conteudo = this.add.container();
    if (tipo === 'armas') {
      this.estado = { melhorando: false };
      abas(this, 443, 140, ['Comprar', 'Melhorar', 'Runas'], (i) => { this.folha = 0; this.estado = { melhorando: i === 1, runas: i === 2 && {} }; this.desenhar(); }, { larg: 180, alt: 60 });
    }
    if (tipo === 'melhorar') { // no alto, à esquerda do título, para as linhas do ferreiro ficarem onde estavam
      this.estado = {};
      abas(this, 30, 42, ['Melhorar', 'Runas'], (i) => { this.estado = { runas: i === 1 && {} }; this.desenhar(); }, { larg: 170, alt: 60 });
    }
    if (tipo === 'pocoes') { // no mesmo lugar das do ferreiro
      this.estado = { livros: false };
      abas(this, 30, 42, ['Poções', 'Livros'], (i) => { this.folha = 0; this.estado = { livros: i === 1 }; this.desenhar(); }, { larg: 170, alt: 60 });
    }
    let espera = null; // com a conta, a banca que se renova é sorteada pelo servidor
    if (tipo === 'banca') {
      if (gancho.conta && jogo[cidade === 'vila' ? 'banca' : `banca${cidade[0].toUpperCase()}${cidade.slice(1)}`].resta <= 0) espera = pedir(['abrirBanca', { cidade }]);
      else abrirBanca(cidade);
      this.estado = { vendendo: false, foco: null, pagina: 0 };
      abas(this, 443, 140, ['Comprar', 'Vender'], (i) => { this.estado = { vendendo: i === 1, foco: null, pagina: 0 }; this.desenhar(); }, { larg: 180, alt: 60 });
    }
    if (espera) espera.then(() => this.desenhar()); else this.desenhar();
  }
  desenhar() {
    this.saldo?.destroy();
    this.saldo = contador(this, 940, 42, 'moeda', jogo.moedas);
    this.conteudo.removeAll(true);
    ({ descanso: this.escolhendo ? this.escolher : this.lista ? this.missoes : this.taverna, pocoes: this.tenda, banca: this.mercado, melhorar: this.ferreiro, armas: this.armas, vela: this.capela })[this.tipo].call(this);
  }
  por(o) { this.conteudo.add(o); return o; }
  linha(x, y, str, tam = 27, extra) { return this.por(texto(this, x, y, str, tam, extra).setOrigin(0, 0.5)); }
  // Botão com o preço ao lado do nome. Desligado quando não dá para fazer: falta moeda ou não há o que comprar.
  pago(x, y, w, rotulo, preco, pode, cb, custo = preco, tam = 30) { // `custo`: o que sai do bolso; na venda, nada
    const b = botao(this, x, y, w, 84, rotulo, cb, { principal: true, tam });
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

  // Os heróis da vez, quatro por página; com mais, as setas na altura `y`.
  pagina(y) {
    const paginas = Math.ceil(jogo.liberados.length / NO_CAMPO);
    if (paginas > 1) {
      const virar = (d) => { this.folha += d; this.desenhar(); };
      this.por(botao(this, 725, y, 110, 44, '‹', () => virar(-1), { tam: 32 }).ligar(this.folha > 0));
      this.por(texto(this, 835, y, `${this.folha + 1}/${paginas}`, 26));
      this.por(botao(this, 945, y, 110, 44, '›', () => virar(1), { tam: 32 }).ligar(this.folha < paginas - 1));
    }
    return jogo.liberados.slice(this.folha * NO_CAMPO, (this.folha + 1) * NO_CAMPO);
  }

  taverna() {
    const g = this.por(this.add.graphics());
    this.pagina(555).forEach((c, i) => {
      const y = 158 + i * 108, at = atributos(c, nivelDoHeroi(c), jogo.veste[c]), u = condicao(c);
      this.por(casaItem(this, 505, y, { lado: 88, img: `retrato-${c}` }));
      this.linha(575, y - 30, HEROIS[c].nome, 27, { titulo: true, color: COR.ouro });
      this.linha(575, y + 4, 'Vida', 24);
      barraVida(g, 650, y - 3, 420, 16, u.vida / at.vida, true);
      this.linha(1090, y + 4, `${u.vida}/${at.vida}`, 24, { color: COR.ouro });
      this.linha(575, y + 34, 'MP', 24);
      barraMp(g, 650, y + 27, 420, 16, u.mp / at.mp);
      this.linha(1090, y + 34, `${u.mp}/${at.mp}`, 24, { color: COR.ouro });
    });
    const comLista = LOJAS[this.quem].missoes && !bandosEm(this.cidade).length; // com a cidade tomada, só o descanso
    this.pago(comLista ? 590 : 835, 625, comLista ? 270 : 320, 'Descansar', PRECO.descanso, cansado(), () => this.feito(descansar()));
    this.por(botao(this, comLista ? 805 : 1100, 625, comLista ? 140 : 180, 84, 'Grupo', () => this.verGrupo(true), { principal: true, tam: 30 }));
    if (comLista) this.por(botao(this, 1060, 625, 350, 84, 'Lista de Missões', () => this.verLista(true), { principal: true, tam: 30 }));
  }
  verGrupo(v) {
    this.escolhendo = v;
    this.titulo.setText(v ? 'Grupo' : LOJAS[this.quem].titulo);
    this.desenhar();
  }
  // Toca no retrato para pôr ou tirar do grupo: aceso está em campo, apagado espera na taverna.
  escolher() {
    this.por(texto(this, 835, 145, `${jogo.grupo.length}/${NO_CAMPO}`, 36, { color: COR.ouro }));
    jogo.liberados.forEach((c, i) => {
      const x = 545 + (i % 4) * 193, y = 270 + Math.floor(i / 4) * 230, dentro = jogo.grupo.includes(c);
      const casa = this.por(casaItem(this, x, y, { lado: 150, img: `retrato-${c}`, cb: () => this.feito(alternarNoGrupo(c), 'toque') })).focar(dentro);
      const nome = this.por(texto(this, x, y + 101, HEROIS[c].nome, 25, { titulo: true, color: COR.ouro }));
      const nivel = this.por(texto(this, x, y + 130, `Nível ${nivelDoHeroi(c)}`, 23));
      if (!dentro) [casa, nome, nivel].forEach((o) => o.setAlpha(0.45));
    });
  }
  verLista(v) {
    this.lista = v;
    this.titulo.setText(v ? 'Lista de Missões' : LOJAS[this.quem].titulo);
    this.desenhar();
  }
  // Três missões; aceita, só uma por vez.
  missoes() {
    const { ativa } = listaDe(this.cidade);
    quadro(this.cidade).forEach((id, i) => {
      const m = LISTA[id], y = 190 + i * 198, minha = ativa?.id === id, fez = minha && cumprida(m, ativa.p);
      const g = this.por(this.add.graphics());
      g.fillStyle(COR.noite, 0.45).fillRoundedRect(450, y - 88, 770, 178, 12).lineStyle(2, COR.ouroN, minha ? 0.9 : 0.25).strokeRoundedRect(450, y - 88, 770, 178, 12);
      this.linha(476, y - 52, m.nome, 31, { titulo: true, color: COR.ouro });
      this.linha(476, y - 2, m.texto, 26, { wordWrap: { width: 490 } });
      this.linha(476, y + 55, `+${m.xp} XP`, 28, { color: COR.ouro });
      this.por(contador(this, 640, y + 55, 'moeda', `+${m.moedas}`));
      if (minha) this.por(texto(this, 1080, y - 52, `${feitoDe(m, ativa.p)}/${totalDe(m)}`, 34, { color: fez ? COR.ouro : COR.osso }));
      const receberAqui = () => (gancho.conta ? pedir(['receber', { cidade: this.cidade }]).then(() => this.feito(true)) : this.feito(receber(this.cidade)));
      const [rotulo, cb] = fez ? ['Receber', receberAqui] : minha ? ['Desistir', () => this.feito(desistir(this.cidade), 'toque')] : ['Aceitar', () => this.feito(aceitar(id), 'toque')];
      this.por(botao(this, 1080, y + 28, 230, 80, rotulo, cb, { principal: !minha || fez, tam: 30 }).ligar(minha || !ativa));
    });
  }

  // Cinco por folha; o resto na seguinte, com as setas.
  tenda() {
    if (this.estado.livros) { this.livros(); return; }
    // a maga vende também os lugares a mais, sempre na última linha
    const lugar = this.quem === 'maga' ? proximoLugar() : null, linhas = [...POCOES, ...(lugar ? [null] : [])], folhas = Math.ceil(linhas.length / 5);
    this.folha = Math.min(this.folha, folhas - 1); // comprado o último lugar, a folha dele pode sumir
    linhas.slice(this.folha * 5, this.folha * 5 + 5).forEach((id, i) => {
      const y = 160 + i * 108;
      if (!id) {
        this.linha(575, y, `${lugar.n}º lugar`, 32, { titulo: true, color: COR.ouro });
        this.pago(1110, y, 240, 'Comprar', lugar.preco, true, () => this.feito(comprarLugar(), 'comprar'));
        return;
      }
      this.por(casaItem(this, 505, y, { lado: 88, img: id }));
      this.linha(575, y - 19, POCAO[id].nome, 29, { titulo: true, color: COR.ouro });
      this.linha(575, y + 21, efeitoDe(id), 25);
      this.linha(955, y, `×${jogo.pocoes[id]}`, 30);
      this.pago(1110, y, 240, 'Comprar', PRECO.pocao[id], jogo.pocoes[id] < maxDe(id), () => this.feito(comprarPocao(id), 'comprar'));
    });
    const virar = (d) => { this.folha += d; this.desenhar(); };
    this.por(botao(this, 725, 665, 110, 44, '‹', () => virar(-1), { tam: 32 }).ligar(this.folha > 0));
    this.por(texto(this, 835, 665, `${this.folha + 1}/${folhas}`, 26));
    this.por(botao(this, 945, 665, 110, 44, '›', () => virar(1), { tam: 32 }).ligar(this.folha < folhas - 1));
  }

  // Os heróis liberados lado a lado, para escolher de quem se fala.
  retratos(y, atual, escolher) {
    const todos = jogo.liberados, passo = Math.min(150, 700 / Math.max(1, todos.length - 1)), lado = Math.min(92, passo - 8);
    todos.forEach((c, i) => this.por(casaItem(this, 835 + (i - (todos.length - 1) / 2) * passo, y, { lado, img: `retrato-${c}`, cb: () => escolher(c) })).focar(c === atual));
  }
  // Quatro por folha; as setas só aparecem quando há mais de uma.
  folhear(lista, y) {
    const folhas = Math.max(1, Math.ceil(lista.length / 4));
    this.folha = Math.min(this.folha, folhas - 1);
    if (folhas > 1) {
      const virar = (d) => { this.folha += d; this.desenhar(); };
      this.por(botao(this, 725, y, 110, 44, '‹', () => virar(-1), { tam: 32 }).ligar(this.folha > 0));
      this.por(texto(this, 835, y, `${this.folha + 1}/${folhas}`, 26));
      this.por(botao(this, 945, y, 110, 44, '›', () => virar(1), { tam: 32 }).ligar(this.folha < folhas - 1));
    }
    return lista.slice(this.folha * 4, this.folha * 4 + 4);
  }
  // Os livros que esta cidade tem para o herói escolhido, com o preço e a força do degrau à venda.
  livros() {
    const s = this.estado;
    s.cls ??= jogo.liberados[0];
    this.retratos(148, s.cls, (c) => { s.cls = c; this.folha = 0; this.desenhar(); });
    this.folhear(livrosA(s.cls, this.cidade), 665).forEach((l, i) => {
      const y = 254 + i * 108, m = comDegrau(MAGIAS[l.id], l.degrau);
      this.por(casaItem(this, 482, y, { lado: 84, img: textura(iconeDe(m)) }));
      const nome = this.linha(536, y - 28, m.nome, 27, { titulo: true, color: COR.ouro });
      this.linha(536 + nome.width + 14, y - 27, `Nível ${l.nivelMinimo}`, 22);
      this.linha(536, y + 17, descricaoDe(m), 23, { wordWrap: { width: 470 } });
      this.pago(1130, y, 224, 'Comprar', l.preco, l.pode, () => this.feito(comprarLivro(l.id, this.cidade), 'livro'), l.preco, 26);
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
    const dono = exclusivoDe(foco.id, jogo.liberados), meio = y + (dono ? 2 : 20); // com a terceira linha, as outras sobem
    this.linha(562, y - (dono ? 36 : 24), nomeDe(foco), 29, { titulo: true, color: r.cor });
    if (dono) this.linha(562, y + 36, dono, 24);
    const v = this.linha(562, meio, `${it.dado} ${valorDe(foco)}`), dif = diferenca(foco); // comparado com o que o herói veste
    if (dif) this.linha(562 + v.width + 14, meio, dif > 0 ? `+${dif}` : String(dif), 27, { color: dif > 0 ? '#8ee07a' : '#ff7d68' });
    const donos = quemCompra(foco.id); // a espada e o escudo que o Paladino também usa mostram os dois
    if (it.de) donos.forEach((c, i) => this.por(casaItem(this, donos.length > 1 ? 880 + i * 65 : 940, y, { lado: donos.length > 1 ? 96 : 72, img: `retrato-${c}`, rosto: true })));
    if (s.vendendo) this.pago(1110, y, 230, 'Vender', PRECO.venda[foco.r], true, () => this.feito(vender(foco)), 0);
    else this.pago(1110, y, 230, 'Comprar', PRECO.peca[foco.r], cabeNaBolsa(), () => this.feito(comprarPeca(foco, this.cidade), 'comprar'));
  }

  // Escolhe o herói pelo retrato e a peça vestida pela casa; mostra o que um nível a mais muda e quanto custa.
  ferreiro() {
    if (this.estado.runas) { this.encaixes(); return; }
    const s = this.estado;
    s.cls ??= jogo.liberados[0];
    const veste = jogo.veste[s.cls], pecas = LUGARES_EM_USO.filter((l) => veste[l] && melhoravel(veste[l].id));
    if (!pecas.includes(s.lugar)) s.lugar = 'arma';
    this.retratos(235, s.cls, (c) => { s.cls = c; this.desenhar(); });
    pecas.forEach((l, i) => {
      const x = 835 + (i - (pecas.length - 1) / 2) * 112, p = veste[l];
      this.por(casaItem(this, x, 362, { lado: 100, img: ITENS[p.id].img, raridade: p.r, cb: () => { s.lugar = l; this.desenhar(); } })).focar(l === s.lugar);
      if (p.m) this.por(texto(this, x + 45, 327, `+${p.m}`, 26, { color: COR.ouro }).setOrigin(1, 0.5));
    });
    const item = veste[s.lugar], { dado } = ITENS[item.id], preco = precoDeMelhorar(item);
    const sobe = preco !== null && (item.m ?? 0) < tetoDoFerreiro(this.cidade);
    // roupa e escudo dão vida: a do herói, antes e depois. Arma e MP: o que a peça soma no lugar onde está.
    const vale = (p) => (dado === 'Armadura' ? atributos(s.cls, nivelDoHeroi(s.cls), { ...veste, [s.lugar]: p }).vida : valorNaMao(p, s.lugar));
    this.por(texto(this, 835, 462, nomeDe(item), 32, { titulo: true, color: RARIDADE[item.r].cor }));
    this.por(texto(this, 835, 512, `${dado === 'Armadura' ? 'Vida' : dado} ${vale(item)}${sobe ? ` → ${vale({ ...item, m: (item.m ?? 0) + 1 })}` : ''}`, 30));
    if (sobe) this.pago(835, 612, 320, 'Melhorar', preco, true, () => this.feito(melhorar(s.cls, s.lugar, this.cidade), 'melhorar'));
    else this.por(botao(this, 835, 612, 320, 84, 'Melhorar', () => {}, { principal: true, tam: 30 }).ligar(false));
  }

  // Runas: escolhe a arma pelo retrato, vê os encaixes dela e as pedras guardadas.
  encaixes() {
    const s = this.estado.runas, todos = jogo.liberados;
    s.cls ??= todos[0];
    const tem = Object.keys(RUNAS).filter((k) => jogo.runas[k] > 0);
    if (!tem.includes(s.runa)) s.runa = tem[0] ?? null;
    const passo = Math.min(150, 700 / Math.max(1, todos.length - 1)), lado = Math.min(92, passo - 8);
    todos.forEach((c, i) => {
      const x = 835 + (i - (todos.length - 1) / 2) * passo, a = jogo.veste[c].arma;
      this.por(casaItem(this, x, 224, { lado, img: ITENS[a.id].img, raridade: a.r, cb: () => { s.cls = c; this.desenhar(); } })).focar(c === s.cls);
      this.por(caber(this.add.image(x - lado * 0.3, 224 - lado * 0.3, `retrato-${c}`), lado * 0.5));
    });
    const arma = jogo.veste[s.cls].arma, pedras = arma.runas ?? [], abertos = encaixesDe(arma);
    this.por(texto(this, 835, 296, nomeDe(arma), 29, { titulo: true, color: RARIDADE[arma.r].cor }));
    for (let i = 0; i < MAX_ENCAIXES; i++) {
      const x = 835 + (i - 1) * 260, id = pedras[i];
      if (i > abertos) continue; // só o próximo a abrir aparece
      if (i === abertos) { this.pago(x, 462, 250, 'Abrir encaixe', precoDoEncaixe(arma), true, () => this.feito(abrirEncaixe(s.cls), 'martelo'), undefined, 24); continue; }
      this.por(casaItem(this, x, 364, { lado: 92, img: id && `runa-${id}` }));
      this.por(texto(this, x, 425, id ? RUNAS[id].nome : 'Encaixe vazio', 25, { color: id ? COR.ouro : COR.osso }));
      if (id) this.pago(x, 478, 210, 'Tirar', PRECO_TIRAR, true, () => this.feito(tirarRuna(s.cls, i), 'martelo'));
    }
    const efeitos = Object.keys(RUNAS).filter((k) => pedras.includes(k)).map((k) => efeitoDaRuna(k, pedras.filter((p) => p === k).length));
    const golpe = golpeRunico(pedras);
    [...efeitos, ...(golpe ? [golpe.nome] : [])].forEach((t, i) => this.por(texto(this, 835, 532 + i * 24, t, 22, golpe && i === efeitos.length ? { color: COR.ouro, titulo: true } : {})));
    if (!s.runa) return;
    tem.forEach((k, i) => this.por(casaItem(this, 495 + i * 80, 652, { lado: 74, img: `runa-${k}`, qtd: jogo.runas[k], cb: () => { s.runa = k; this.desenhar(); } })).focar(k === s.runa));
    this.linha(866, 624, RUNAS[s.runa].nome, 25, { titulo: true, color: COR.ouro });
    this.linha(866, 664, efeitoDaRuna(s.runa), 19, { wordWrap: { width: 230 } });
    const b = this.por(botao(this, 1170, 652, 130, 70, 'Encaixar', () => this.feito(encaixar(s.cls, s.runa), 'martelo'), { principal: true, tam: 27 }));
    b.ligar(pedras.length < abertos);
  }

  // Armas que só esta cidade vende, dos heróis que já entraram, comuns ou raras.
  armas() {
    if (this.estado.melhorando || this.estado.runas) { this.ferreiro(); return; }
    const lista = jogo.liberados.flatMap((c) => ARMAS_DE_LOJA.filter((id) => ITENS[id].de === c && ITENS[id].cidade === this.cidade));
    this.folhear(lista, 668).forEach((id, i) => {
      const y = 236 + i * 112, it = ITENS[id], item = { id, r: 'comum' }, dif = diferenca(item);
      this.por(casaItem(this, 488, y, { lado: 92, img: it.img, raridade: 'comum' }));
      quemCompra(id).forEach((c, n) => this.por(caber(this.add.image(458 + n * 62, y - 30, `retrato-${c}`), 48)));
      this.linha(546, y - 22, it.nome, 25, { titulo: true, color: RARIDADE.comum.cor });
      const v = this.linha(546, y + 22, `${it.dado} ${valorDe(item)}`);
      if (dif) this.linha(546 + v.width + 14, y + 22, dif > 0 ? `+${dif}` : String(dif), 27, { color: dif > 0 ? '#8ee07a' : '#ff7d68' });
      [['Comum', 'comum', 940], ['Rara', 'raro', 1144]].forEach(([rotulo, r, x]) => {
        const preco = precoDaArma(id, r);
        this.pago(x, y, 196, rotulo, preco, cabeNaBolsa(), () => this.feito(comprarArma(id, r), 'comprar'), preco, 24);
      });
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
