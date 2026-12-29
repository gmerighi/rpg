// Os Postos no mapa: a marca de cada lugar limpo, a arte da obra e a tela em camada. São métodos da cena Mapa (`this` é a cena).
// As regras e os atos estão em progresso.js e postos.js; aqui só se mostra o que dá para fazer e se chama o ato.
import { jogo, postoDe, lugarLivre, rendePosto, podeDescansarNoPosto, erguerPosto, trocarPosto, melhorarPosto, erguerTorreDoPosto, consertarPosto,
  recolherPosto, descansarNoPosto, contratarSoldado, chamarSoldado, estoque, precoDeChamar, precoDeConsertar } from '../progresso.js';
import { POSTOS, LUGARES_DOS_POSTOS, OBRAS, RECURSO_MAX, SOLDADOS, regiaoDoPosto } from '../postos.js';
import { caber, ponto, losangos } from '../pecas.js';
import { chapa } from '../chapas.js';
import { L, A, COR, BARRA } from '../cores.js';
import { texto, botao, painel } from '../interface.js';
import { adiar, garantir } from '../vestido.js';
import { guardarParaOffline } from '../aparelho.js';
import { tocar } from '../som.js';
import { VERSAO } from '../versao.js';
import { fixar } from './mapa.js';

const NOMES = { serraria: 'Serraria', fazenda: 'Fazenda', pedreira: 'Pedreira', quartel: 'Quartel', acampamento: 'Acampamento', mirante: 'Mirante' };
const NOMES_SOLDADOS = { guerreiro: 'Guerreiro', arqueiro: 'Arqueiro', anao: 'Anão', mago: 'Mago' };
const arteSoldado = (tipo) => `soldado-${tipo === 'arqueiro' ? 'arqueira' : tipo}`;
const PARADO = 0, CAIDO = 7, QUADROS = 8; // a tira de cada soldado
const RECURSOS = { madeira: 'Madeira', comida: 'Comida', pedra: 'Pedra' }; // o nome só aparece enquanto o ícone não chegou
const arteDoRecurso = (r) => `recurso-${r}`;
const arteDaObra = (o) => `posto-${o.tipo}-${o.danificada ? 'danificada' : o.nivel}`;
const caminho = (k) => (k.startsWith('posto-') ? `postos/${k.slice(6)}` : k.startsWith('recurso-') ? `itens/${k}` : `soldados/${k}`);
// Só as obras das regiões que já têm posto; os soldados e os recursos, sempre (comida e pedra se gastam em qualquer região).
const artesDe = (regioes) => [...new Set(regioes.flatMap((r) => Object.keys(POSTOS[r].precos)))].flatMap((t) => [1, 2, 'danificada'].map((n) => `posto-${t}-${n}`))
  .concat(Object.keys(SOLDADOS).map(arteSoldado), Object.keys(RECURSOS).map(arteDoRecurso));
const PAUSA = 350; // ms sem aceitar toque depois de a tela mudar: o segundo de um toque duplo comprava o que surgisse debaixo do dedo
const ALTURA_DO_SOLDADO = 244; // a do quadro mais alto das tiras, em pixels da arte
const NO_MAPA = { larg: 112, alt: 100, pe: 42 }; // a arte da obra no lugar; `pe`: o chão dela, abaixo do meio do lugar
const AFASTA = { 1: 28 }; // o quanto a arte sai do meio do lugar: no 1, a cerca da Fazenda cobria a estrada
export const xDaArte = (p) => p.x + (AFASTA[p.i] ?? 0);
// o tabuleiro pequeno das casas das torres
const CASA = 76, TAB = { x: 60, y: 146 };

const postoAqui = (lugar) => postoDe(regiaoDoPosto(lugar));
const obraDe = (lugar) => postoAqui(lugar)?.obras[lugar] ?? null;
const recursoDe = (lugar) => POSTOS[regiaoDoPosto(lugar)].recurso;
const daPara = ({ moedas = 0, ...recursos }) => jogo.moedas >= moedas && Object.entries(recursos).every(([r, n]) => estoque(r) >= n);
const atacada = (lugar) => postoAqui(lugar)?.ataque?.lugar === lugar;
const recolhivel = (lugar) => Math.max(0, Math.min(rendePosto(lugar), RECURSO_MAX - estoque(recursoDe(lugar))));

export const posto = {
  // No `create`, depois dos lugares: os vencidos das regiões com posto passam a ser postos. A arte só é pedida se houver algum.
  porPostos() {
    Object.assign(this, { posto: null, arteNova: false });
    this.postos = Object.values(LUGARES_DOS_POSTOS).flat().flatMap((i) => (lugarLivre(i) && this.lugares[i].im ? [this.lugares[i]] : []));
    if (!this.postos.length) return;
    for (const p of this.postos) {
      p.marcas = [];
      this.add.zone((p.x + xDaArte(p)) / 2, p.y, 100 + Math.abs(xDaArte(p) - p.x), 96).setInteractive({ useHandCursor: true })
        .on('pointerdown', (e, lx, ly, ev) => { ev.stopPropagation(); this.segurando = false; this.passeio.destino = { x: p.x, y: p.y }; this.rumo = p; });
    }
    artesDe([...new Set(this.postos.map((p) => regiaoDoPosto(p.i)))]).forEach((k) => this.pedirArte(k));
    this.verPostos();
  },
  // Vem sem segurar nada: até chegar (ou se não chegar), fica o desenho de antes. Falhou, o próximo mapa pede de novo.
  pedirArte(k) {
    if (this.textures.exists(k)) return;
    adiar(k, `img/${caminho(k)}.webp?v=${VERSAO}`);
    garantir(this.game, k).then((ok) => { if (ok) this.arteNova = true; });
  },
  // No `update`: redesenha com o que chegou, e a cópia para abrir sem internet guarda.
  verArteNova() {
    if (!this.arteNova) return;
    this.arteNova = false;
    this.verPostos();
    if (this.posto) this.desenharPosto();
    guardarParaOffline(true);
  },
  // O lugar vazio só abre com toque e ganha uma marca no chão; o com obra mostra a arte e os sinais.
  verPostos() {
    for (const p of this.postos) {
      p.marcas.forEach((o) => { this.tweens.killTweensOf(o); o.destroy(); });
      this.tweens.killTweensOf(p.im); // sem a arte, quem pisca é o desenho do lugar
      p.im.setAlpha(1);
      p.marcas = [];
      const o = obraDe(p.i), k = o && arteDaObra(o), tem = !!k && this.textures.exists(k);
      p.soToque = !o;
      p.im.setVisible(!tem);
      if (!o) { p.marcas.push(this.marcaNoChao(p)); continue; }
      const im = tem ? this.add.image(xDaArte(p), p.y + NO_MAPA.pe, k).setOrigin(0.5, 1).setDepth(p.y) : null;
      if (im) { im.setScale(Math.min(NO_MAPA.larg / im.width, NO_MAPA.alt / im.height)); p.marcas.push(im); }
      const alto = p.y - 40; // no alto da arte: mais acima, o sinal do lugar 7 cobria a cidade das Ruínas
      if (atacada(p.i)) {
        const seta = this.add.triangle(xDaArte(p), alto, 0, 0, 30, 0, 15, 22, BARRA.inimigo[0]).setStrokeStyle(3, COR.noite).setDepth(5999); // vermelha: a dourada é a do objetivo
        p.marcas.push(seta);
        if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
          this.tweens.add({ targets: im ?? p.im, alpha: 0.35, duration: 450, yoyo: true, repeat: -1 });
          this.tweens.add({ targets: seta, y: alto + 9, duration: 450, yoyo: true, repeat: -1 });
        }
      } else if (recolhivel(p.i) > 0 || podeDescansarNoPosto(p.i)) p.marcas.push(ponto(this, xDaArte(p), alto).setDepth(6000));
    }
    if (this.soltos) this.verEsquadrao(); // contratar, chamar de volta, trocar o Quartel ou a arte que chega mudam quem ronda
  },
  marcaNoChao(p) {
    const g = this.add.graphics().setDepth(0), y = p.y + 42;
    this.children.moveBelow(g, p.im); // no chão, em volta do desenho do lugar, e não por cima dele
    g.fillStyle(COR.noite, 0.22).fillEllipse(p.x, y, 132, 52);
    for (let k = 0; k < 12; k++) { // tracejado
      const a = (k / 12) * Math.PI * 2, b = a + Math.PI / 10;
      for (const [larg, cor, alfa] of [[6, COR.noite, 0.6], [3, COR.ouroN, 0.9]]) {
        g.lineStyle(larg, cor, alfa).lineBetween(p.x + Math.cos(a) * 66, y + Math.sin(a) * 26, p.x + Math.cos(b) * 66, y + Math.sin(b) * 26);
      }
    }
    return g;
  },

  abrirPosto(p) {
    this.rota = null; this.rumo = null; this.segurando = false;
    this.passeio.parar();
    this.posto = { p, regiao: regiaoDoPosto(p.i), vista: null, casas: [] };
    this.mudarTela();
  },
  // Fechada, o lugar entra em `trava`: com o grupo em cima dele, a tela reabria na hora.
  fecharPosto() {
    this.trava.push(this.posto.p);
    this.posto = null;
    this.fecharBau();
  },
  verVista(vista) { this.posto.vista = vista; this.mudarTela(); },
  // Outra tela debaixo do dedo: a PAUSA conta daqui. A arte que chega e a casa marcada só redesenham, sem pausa.
  mudarTela() { this.posto.em = performance.now(); this.desenharPosto(); },
  // Um ato: se valeu, redesenha a tela e o mapa. Com a conta, o envio e a recusa ficam com conta.js, como na torre da ponte.
  agir(ato, vista = null) {
    if (ato() === false || !this.posto) return;
    tocar(this, 'item', 0.5);
    this.saldo.list[1].setText(String(jogo.moedas));
    this.posto.vista = vista;
    this.verPostos();
    this.mudarTela();
  },

  desenharPosto() {
    if (this.camada) this.fecharBau();
    const { p, vista } = this.posto, o = obraDe(p.i);
    const fundo = this.add.rectangle(0, 0, L, A, COR.noite, 0.82).setOrigin(0).setInteractive().setDepth(8000); // segura o toque
    this.camada = [fundo];
    this.porNaTela(painel(this, L / 2, 360, 1220, 660), 8001);
    const titulo = vista === 'soldados' ? 'Soldados' : vista === 'trocar' ? 'Trocar' : vista === 'casas' ? 'Defender' : o ? NOMES[o.tipo] : 'Posto';
    this.porNaTela(texto(this, L / 2, 84, titulo, 42, { titulo: true, color: COR.ouro }));
    this.botaoDoPosto(150, 84, 170, 'Voltar', () => (vista ? this.verVista(null) : this.fecharPosto()));
    if (vista !== 'casas') this.porNaTela(this.saldoDoPosto());
    if (vista === 'casas') this.telaCasas(o);
    else if (vista === 'soldados') this.telaSoldados();
    else if (!o || vista === 'trocar') this.telaObras(o);
    else this.telaObra(p.i, o);
    this.camada.forEach(fixar);
  },
  // No alto: o recurso da região, a comida havendo posto nos Campos (ela paga a volta do soldado em qualquer lugar), a pedra na obra
  // danificada de outra região (é o que o conserto gasta) e as moedas.
  saldoDoPosto() {
    const conserto = !this.posto.vista && obraDe(this.posto.p.i)?.danificada && precoDeConsertar(this.posto.regiao).pedra;
    const recursos = [...new Set([POSTOS[this.posto.regiao].recurso, ...(postoDe('vila') ? ['comida'] : []), ...(conserto ? ['pedra'] : [])])], tam = recursos.length > 2 ? 26 : recursos.length > 1 ? 28 : 32;
    const pecas = [...recursos.flatMap((r) => this.pecaRecurso(r, estoque(r), tam)), this.moeda(tam), texto(this, 0, 0, String(jogo.moedas), tam, { color: COR.ouro })];
    const linha = this.enfileirar(1090, 84, pecas), larg = pecas.reduce((n, o) => n + o.displayWidth, 10 * (pecas.length - 1));
    linha.x = Math.min(linha.x, 1220 - larg / 2); // com os dois recursos, não passa da borda
    return linha;
  },
  porNaTela(obj, prof = 8002) { this.camada.push(obj.setDepth(prof)); return obj; },
  botaoDoPosto(x, y, w, rotulo, cb, { h = 90, tam = 30, ...opc } = {}) {
    return this.porNaTela(botao(this, x, y, w, h, rotulo, () => { if (performance.now() - this.posto?.em >= PAUSA) cb(); }, { tam, ...opc }), 8003);
  },

  // ---- peças ----
  moeda(lado) { return caber(this.add.image(0, 0, 'icone-moeda'), lado); },
  // O ícone do recurso e a quantidade; sem o ícone ainda, a palavra.
  pecaRecurso(r, n, tam) {
    const k = arteDoRecurso(r), icone = this.textures.exists(k) ? caber(this.add.image(0, 0, k), tam + 8) : texto(this, 0, 0, RECURSOS[r], tam - 6);
    return [icone, texto(this, 0, 0, String(n), tam, { color: COR.ouro })];
  },
  precoEm({ moedas, ...recursos }, tam = 28) {
    return [...(moedas ? [this.moeda(tam), texto(this, 0, 0, String(moedas), tam, { color: COR.ouro })] : []),
      ...Object.entries(recursos).flatMap(([r, n]) => (n ? this.pecaRecurso(r, n, tam) : []))];
  },
  // Lado a lado, centradas em (x, y).
  enfileirar(x, y, pecas, vao = 10) {
    const total = pecas.reduce((a, o) => a + o.displayWidth, 0) + vao * (pecas.length - 1);
    let ini = -total / 2;
    for (const o of pecas) { o.setPosition(ini + o.displayWidth / 2, 0); ini += o.displayWidth + vao; }
    return this.add.container(x, y, pecas);
  },
  // Botão com o nome e, ao lado, o que custa (ou o que rende).
  botaoCom(x, y, w, rotulo, pecas, pode, cb, opc) {
    const b = this.botaoDoPosto(x, y, w, '', cb, opc);
    b.add(this.enfileirar(0, -1, [texto(this, 0, 0, rotulo, opc?.tam ?? 30), ...pecas], 14));
    return b.ligar(pode);
  },
  // A arte; sem ela ainda, `reserva` (uma imagem que veio na abertura), para não ficar buraco.
  figura(x, y, k, larg, alt, reserva) {
    const tem = this.textures.exists(k), im = this.add.image(x, y, tem ? k : reserva);
    return im.setScale(Math.min(larg / im.width, alt / im.height));
  },
  soldado(x, y, tipo, quadro, alt) {
    const k = arteSoldado(tipo);
    if (!this.textures.exists(k)) return caber(this.add.image(x, y, 'icone-grupo'), alt * 0.6);
    const t = this.textures.get(k);
    if (t.frameTotal <= 1) { // a tira chega como uma imagem só; os quadros se cortam uma vez
      const { width, height } = t.getSourceImage(), w = width / QUADROS;
      for (let i = 0; i < QUADROS; i++) t.add(i, 0, i * w, 0, w, height);
    }
    // a mesma escala para todos, com os pés na mesma linha: a tira do Anão é mais baixa porque ele é mais baixo
    return this.add.image(x, y + alt / 2, k, quadro).setOrigin(0.5, 1).setScale(alt / ALTURA_DO_SOLDADO);
  },

  // ---- as telas ----
  // Vazio (Construir) ou troca (Trocar): as quatro obras. Apagada a que a região já tem, ou que o dinheiro não paga.
  telaObras(atual) {
    const { p, regiao } = this.posto, ha = new Set(Object.values(postoDe(regiao)?.obras ?? {}).map((o) => o.tipo));
    Object.entries(POSTOS[regiao].precos).forEach(([tipo, [preco]], i) => {
      const x = 190 + i * 300, pode = !ha.has(tipo) && daPara(preco);
      this.porNaTela(this.add.image(x, 395, chapa(this, 270, 500, 'casa')));
      const pecas = [this.figura(x, 275, `posto-${tipo}-1`, 240, 230, `lugar-mapa-${p.i}`), texto(this, x, 425, NOMES[tipo], 32, { titulo: true, color: COR.ouro }),
        this.enfileirar(x, 482, this.precoEm(preco))];
      pecas.forEach((o) => this.porNaTela(o).setAlpha(pode ? 1 : 0.4));
      this.botaoDoPosto(x, 575, 240, atual ? 'Trocar' : 'Construir', () => this.agir(() => (atual ? trocarPosto : erguerPosto)(p.i, tipo)), { principal: true }).ligar(pode);
    });
  },
  // A obra: a arte, o nível e só os botões que valem.
  telaObra(lugar, o) {
    const ataque = atacada(lugar), parada = ataque || o.danificada, { regiao } = this.posto, R = POSTOS[regiao];
    this.porNaTela(this.figura(330, 355, arteDaObra(o), 460, 400, `lugar-mapa-${lugar}`));
    const nivel = losangos(this, { marcas: o.nivel, corN: COR.ouroN }, 0).setPosition(330, 570).setScale(2);
    this.porNaTela(nivel);
    const botoes = [];
    const rende = recolhivel(lugar);
    const recolher = () => botoes.push((y) => this.botaoCom(880, y, 560, 'Recolher', this.pecaRecurso(R.recurso, rende, 30), rende > 0, () => this.agir(() => recolherPosto(lugar) !== null), { principal: !ataque && rende > 0 }));
    if (ataque) {
      botoes.push((y) => this.botaoDoPosto(880, y, 560, 'Defender', () => this.defender(), { principal: true }));
      if (rendePosto(lugar) > 0) recolher();
    } else if (o.danificada) {
      const custo = precoDeConsertar(regiao);
      botoes.push((y) => this.botaoCom(880, y, 560, 'Consertar', this.precoEm(custo), daPara(custo), () => this.agir(() => consertarPosto(lugar)), { principal: true }));
      if (rendePosto(lugar) > 0) recolher();
    }
    if (!parada) {
      if (OBRAS[o.tipo].dias) {
        recolher();
        this.porNaTela(this.enfileirar(330, 628, this.pecaRecurso(R.recurso, `${OBRAS[o.tipo].niveis[o.nivel - 1].porDia}/dia`, 32)));
      }
      if (o.tipo === 'acampamento') {
        const pode = podeDescansarNoPosto(lugar);
        botoes.push((y) => this.botaoCom(880, y, 560, 'Descansar', [texto(this, 0, 0, `${o.lutas}/${OBRAS.acampamento.niveis[o.nivel - 1].lutas}`, 30, { color: COR.ouro })], pode, () => this.agir(() => descansarNoPosto(lugar)), { principal: pode }));
      }
      if (o.tipo === 'quartel') botoes.push((y) => this.botaoDoPosto(880, y, 560, 'Soldados', () => this.verVista('soldados'), { principal: true }));
      if (o.nivel === 1) {
        const preco = R.precos[o.tipo][1];
        botoes.push((y) => this.botaoCom(880, y, 560, 'Melhorar', this.precoEm(preco), daPara(preco), () => this.agir(() => melhorarPosto(lugar))));
      }
      botoes.push((y) => this.botaoDoPosto(880, y, 560, 'Trocar', () => this.verVista('trocar')));
      const torres = postoDe(regiao).torres, { preco, max } = R.torre, cheio = torres >= max;
      botoes.push((y) => this.botaoCom(880, y, 560, `Torre de arco ${torres}/${max}`, cheio ? [] : this.precoEm(preco),
        !cheio && daPara(preco), () => this.agir(() => erguerTorreDoPosto(regiao))));
    }
    botoes.forEach((por, i) => por(200 + i * 112));
  },
  // As vagas do Quartel, com quem está em cada uma, e os quatro tipos para contratar.
  telaSoldados() {
    const { regiao } = this.posto, { time } = postoDe(regiao), precos = POSTOS[regiao].soldados, o = obraDe(this.posto.p.i), vagas = OBRAS.quartel.niveis[o.nivel - 1].vagas;
    this.porNaTela(texto(this, 850, 84, `${time.length}/${vagas}`, 32));
    for (let i = 0; i < vagas; i++) {
      const x = L / 2 + (i - (vagas - 1) / 2) * 300, s = time[i];
      this.porNaTela(this.add.image(x, 288, chapa(this, 270, 296, s ? 'casa-cheia' : 'casa')));
      if (!s) continue;
      this.porNaTela(this.soldado(x, 220, s.tipo, s.dePe ? PARADO : CAIDO, 160));
      this.porNaTela(texto(this, x, 312, NOMES_SOLDADOS[s.tipo], 28, { titulo: true, color: COR.ouro }));
      if (s.dePe) continue;
      const preco = precoDeChamar(), b = this.botaoDoPosto(x, 380, 250, '', () => this.agir(() => chamarSoldado(regiao, i), 'soldados'), { h: 92, principal: true });
      b.add(this.add.container(0, -1, [texto(this, 0, -18, 'Chamar de volta', 26), this.enfileirar(0, 19, this.precoEm(preco, 26))]));
      b.ligar(daPara(preco));
    }
    Object.keys(SOLDADOS).forEach((tipo, i) => {
      const x = 190 + i * 300, moedas = precos[tipo];
      const b = this.botaoDoPosto(x, 562, 270, '', () => this.agir(() => contratarSoldado(regiao, tipo), 'soldados'), { h: 214 });
      b.add(this.add.container(0, -1, [this.soldado(0, -40, tipo, PARADO, 120), texto(this, 0, 38, NOMES_SOLDADOS[tipo], 28), this.enfileirar(0, 76, this.precoEm({ moedas }))]));
      b.ligar(time.length < vagas && jogo.moedas >= moedas);
    });
  },

  // Sem torre na região, a luta abre direto; com torre, escolhem-se as casas, com as primeiras já marcadas.
  defender() {
    const { regiao } = this.posto, n = postoDe(regiao).torres;
    if (!n) { this.lutar(); return; }
    this.posto.casas = POSTOS[regiao].defesa.torres.slice(0, n);
    this.verVista('casas');
  },
  lutar(torres) { this.sair('Tatico', { defesa: this.posto.regiao, ...(torres && { torres }) }); },
  telaCasas(o) {
    const g = this.porNaTela(this.add.graphics()), meio = ([c, r]) => [TAB.x + (c + 0.5) * CASA, TAB.y + (r + 0.5) * CASA];
    g.fillStyle(0x34402a, 1).fillRect(TAB.x, TAB.y, 12 * CASA, 7 * CASA).lineStyle(2, COR.noite, 0.55);
    for (let r = 0; r < 7; r++) for (let c = 0; c < 12; c++) g.strokeRect(TAB.x + c * CASA, TAB.y + r * CASA, CASA, CASA);
    const obra = this.figura(TAB.x + CASA, TAB.y + 4 * CASA, arteDaObra(o), 2 * CASA, 2.4 * CASA, `lugar-mapa-${this.posto.p.i}`).setOrigin(0.5, 1);
    this.porNaTela(obra);
    const { casas } = this.posto;
    POSTOS[this.posto.regiao].defesa.torres.forEach((casa) => {
      const [x, y] = meio(casa), marcada = casas.some((t) => String(t) === String(casa));
      g.fillStyle(marcada ? COR.brasa : COR.noite, marcada ? 0.55 : 0.4).fillRect(x - CASA / 2 + 3, y - CASA / 2 + 3, CASA - 6, CASA - 6);
      g.lineStyle(4, COR.ouroN, 1).strokeRect(x - CASA / 2 + 3, y - CASA / 2 + 3, CASA - 6, CASA - 6);
      if (marcada) {
        const torre = this.add.image(x, y + CASA / 2 - 4, 'torre-nossa').setOrigin(0.5, 1);
        this.porNaTela(torre.setScale(92 / torre.height), 8003);
      }
      // mais largo que a casa (as vizinhas estão a duas colunas): no celular a casa sozinha é pouco para o dedo
      const toque = this.add.zone(x, y, 148, 92).setInteractive({ useHandCursor: true }).on('pointerup', () => {
        if (marcada) return;
        tocar(this, 'toque', 0.35);
        this.posto.casas = [...casas, casa].slice(-casas.length); // a nova toma o lugar da marcada há mais tempo
        this.desenharPosto();
      });
      this.porNaTela(toque, 8004);
    });
    this.botaoDoPosto(1110, 406, 210, 'Defender', () => this.lutar(this.posto.casas), { h: 100, principal: true });
  },
};
