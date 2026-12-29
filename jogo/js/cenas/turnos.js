// Lutas comuns, em turnos: a velocidade decide a ordem.
// O esqueleto que cai e ainda pode levantar (`caido`) sai do alcance de todos, mas continua na ordem das vezes.
import { HEROIS, INIMIGOS, GOLPES, APARAR, PARTES, FECHADA, ETAPAS, ETAPA_FLORESTA, ETAPA_RUINAS, ETAPA_MINA, ETAPA_ORCS, LUGARES, MP_DEFENDER, CARGAS, iconeDaParte, reveladas, atributos, rolar, rolarGolpe, ataquesDe, acoesDe, daTempo, ataqueDe, fatorNaLuta, nivelNaLuta, CENARIOS_DE_REGIAO, quemLeva } from '../dados.js';
import { jogo, gancho, vencer, perder, condicao, rende, furtar, recuperar, forcaDosMonstros, fotografarLuta, repetirLuta, marcar, gastarVela, nivelDoHeroi, emCampo, mediaEmCampo, efeitosDe, magiasEmUso, talvezElite } from '../progresso.js';
import { L, A, COR } from '../cores.js';
import { vencerNaConta } from '../conta.js';
import { texto, fundo, painel, botao, trocarCena, entrar, barraVida, barraMp, espera, tween } from '../interface.js';
import { criarHeroi, criarInimigo, ferir, golpear, adagar, efeito, numero, aDistancia, auraDeItem, posar, pararRespiro, sumir, dispensar, FX_MAGIA } from '../combate.js';
import { temPocao, atkDe, rapido, beber, passarPocoes, fileiraPocoes, iconesPocao, serve, alvosPocao, magiasDe, pulsar, alvosDe, lancar, reanimar, drenar, esqueleto, favorPronto, golpeDoFavor, herdar, carregarAuras, pintarAura, marcarAura, doVeneno, passarMal, depoisDoGolpe, noOsso, interceptar, soltarGuarda } from '../habilidades.js';
import { clima, tocar, tocarMagia, botaoSom, musicaFinal } from '../som.js';
import { comecarLuta, terminarLuta } from '../partidas.js';
import { decidir, completar, tomaVez, prepara } from '../monstros.js';
import { carregar, recarregar, desenharCargas } from '../cargas.js';
import { cuspir, chicotear, erguerMartelo, desfazerMartelo, martelar, engolir, digerir, devolver, fundir, desviar, respingar, facada, duplo, agachar, saltar, moedas, montante, varrida, erguerEscudo, erguerDoChao, machadada, machados, socar, tremer, enredar, esquecerCorpos, gritar, brotar, explodir, sumirNaSombra, soltarAlma } from '../golpes.js';
import { icone, iconesDoQuadro } from '../icones.js';
import { carregarFolhas } from '../folhas.js';
import { prepararPalco, comando, emLeque, ordemDaLuta, anelDoGolpe } from '../comando.js';
import { controleDeRitmo } from '../ritmo.js';
import { caber } from '../pecas.js';
import { controlesDaSolta, jogarSozinho } from '../solta.js';
import { DANO_RUNICO, RUNICO, golpeRunico, carregarRunico, runicoPronto, usarRunico } from '../runas.js';
import { runaDoGolpe, baseDe } from '../elites.js';
import { enfeitar } from '../capitao.js';
import { aplicarRunas, soltarRunico, faisca, curar } from '../runico.js';
import { ATE_ONDE_CABE, sobraDoDano, mostrarPrevisto, mostrarSeguintes, iconeDoGolpe } from '../previsto.js';

const LUGAR_HEROI = { warrior: [430, 270], mage: [240, 350], rogue: [400, 482], dwarf: [230, 575] }; // quem chega depois fica no lugar de quem não veio
const LUGAR_INIMIGO = [[860, 300], [980, 420], [850, 540]];
const INICIO_DOS_BOTOES = 920, FUNDO_DOS_BOTOES = 84; // Fugir, Auto e os outros do alto, em pontos da tela
const DESCE_COM_TRES = 18; // com três golpes por monstro, o de baixo desce para os anúncios dele não emendarem nos do meio
// com quatro (só na emboscada), duas colunas, à direita do leque de comandos; os golpes anunciados vão acima da cabeça de cada um (`acima`)
const LUGAR_QUATRO = [[875, 300], [1105, 325], [875, 600], [1105, 605]]; // os de baixo longe o bastante para o anúncio não cobrir o nome dos de cima
const PERTO_DE_QUATRO = { x: 137, y: 20, zoom: 1.12 }; // com quatro, a câmera chega menos: os anúncios do alto e os da direita têm de caber
export const CHEGA = { acido: 805, chicote: 550, martelo: 695, engolir: 865, facada: 615, roubo: 615, duplo: 615, salto: 780, espadada: 615, montante: 670, varrida: 630, machadada: 620, machados: 610, soco: 670, tremor: 640, cipo: 520, espectral: 620, sugar: 620, geada: 620, congelar: 670, quebra: 620, rasgo: 610, labareda: 630, explosao: 500, 'chama-azul': 620 }; // ms do começo do golpe até acertar, conforme golpes.js
const naVez = (u) => u.vivo || u.caido;
const ERGUIDOS = ['martelo', 'montante', 'soco', 'congelar', 'explosao']; // uma vez ergue, na outra bate; o golpe no peito cancela
const ALTURA_DA_PARTE = { cabeca: 0.82, nucleo: 0.45, base: 0.1 }; // onde cada parte fica no corpo do monstro

export class Turnos extends Phaser.Scene {
  constructor() { super('Turnos'); }

  // `solta`: luta do mapa, fora da história; `aoVencer` e `aoFugir` avisam o mapa; `n`: qual grupo do mapa é
  // Com `solta.emboscada` não há grupo do mapa: na primeira rodada os monstros agem antes de todos os heróis.
  // Contra o bando de uma cidade tomada vêm `cidade` e `onde`: é para lá que o grupo volta.
  // A luta se decide antes de carregar, porque as folhas animadas dependem de quem vem (folhas.js). `pronta`: a que o servidor montou
  init({ solta = null, n = 0, cidade = null, onde = null, pronta = null } = {}) {
    // o elite só surge na luta solta do mapa: o bando da cidade e a história ficam como estão
    this.luta = pronta ?? (solta ? (solta.bando ? solta : talvezElite(solta)) : ETAPAS[jogo.etapa].luta);
    const emboscada = !!solta?.emboscada;
    comecarLuta(solta ? 'mapa' : `luta-${jogo.etapa + 1}`);
    // o capitão de emboscada não é grupo do mapa: sem `n`
    const { capitao } = this.luta, qual = capitao ? { capitao, ...(capitao.n !== undefined && { n: capitao.n }) } : emboscada ? { emboscada, daRegiao: solta.doMapa } : { n };
    fotografarLuta(solta && { ...qual, grupo: [...this.luta.inimigos], ...(this.luta.regiao && { regiao: this.luta.regiao }), ...(this.luta.piso && { piso: this.luta.piso }), ...(this.luta.mais && { mais: this.luta.mais }), ...(this.luta.visita && { visita: this.luta.visita }), ...(this.luta.feridos && { feridos: true }), ...(cidade && { cidade, onde }) });
  }

  preload() { carregarFolhas(this, this.luta.inimigos); }

  create({ solta = null, aoVencer = null, aoFugir = null, cidade = null, onde = null } = {}) {
    entrar(this);
    carregarAuras(this);
    esquecerCorpos();
    this.volta = { solta, aoVencer, aoFugir, cidade: cidade && { cidade, n: onde } };
    this.fim = false; this.fila = []; this.aoEscolher = null; this.amigos = null; this.ativo = null; this.frascos = null; this.levantou = false;
    this.alvo = null; this.escolherParte = null; this.ficha = null; this.fundiu = false;
    const emboscada = this.emboscada = !!solta?.emboscada;
    // grupo solto luta no cenário da região: esqueletos nas Ruínas, goblins na floresta, slimes no último lugar da vila a que o grupo chegou
    // golens e orcs, no primeiro lugar da fase deles na Mina
    const primeiro = baseDe(solta?.inimigos[0]); // o elite luta no cenário do monstro base
    this.lugar = !solta ? ETAPAS[jogo.etapa].lugar : /golem/.test(primeiro) ? ETAPA_MINA : /^orc-/.test(primeiro) ? ETAPA_ORCS
      : INIMIGOS[primeiro].goblin ? ETAPA_FLORESTA : INIMIGOS[primeiro].corpo ? ETAPA_RUINAS : Math.min(jogo.etapa, 2);
    this.vela = this.luta.inimigos.some((t) => INIMIGOS[t].osso) && gastarVela(); // com a vela da Coveira, esqueleto que cai não se levanta
    clima(this, 'luta');
    this.palco = prepararPalco(this);
    const { naTela } = this.palco;
    naTela(botaoSom(this));
    this.ritmo = controleDeRitmo(this);
    naTela(this.ritmo.botao);
    // na Montanha, na Cidade Arcana e no Vulcão, o fundo é o da região da luta, e não o do monstro
    this.cenario = CENARIOS_DE_REGIAO[this.luta.regiao] ?? LUGARES[this.lugar];
    const { fundo: arte, tomLuta, zoomLuta: z = 1 } = this.cenario;
    fundo(this, arte, tomLuta).setOrigin(0.5, 1).setPosition(L / 2, A).setDisplaySize(L * z, A * z);
    this.aneis = this.add.graphics().setDepth(1);
    this.barras = this.add.graphics().setDepth(5000);
    this.sinais = iconesDoQuadro(this, 5001);
    const campo = emCampo({ historia: !solta });
    const vagos = ['mage', 'rogue', 'dwarf', 'warrior'].filter((c) => !campo.includes(c)).map((c) => LUGAR_HEROI[c]); // o de trás primeiro
    this.herois = campo.map((c) => {
      const nivel = nivelDoHeroi(c), at = atributos(c, nivel, jogo.veste[c]);
      const u = criarHeroi(this, c, ...(LUGAR_HEROI[c] ?? vagos.shift()), c === 'dwarf' ? 108 : 122);
      auraDeItem(this, u, jogo.veste[c]);
      const magias = magiasEmUso(c);
      Object.assign(this.completar(u, at), condicao(c), { mpMax: at.mp, magias, apoios: magias.filter((m) => m.em) });
      const runas = jogo.veste[c].arma.runas ?? [];
      Object.assign(u, { runas, runico: golpeRunico(runas), carga: 0, golpeComum: ataquesDe(c).at(-1) }); // a carga não passa de uma luta para a outra
      this.add.zone(u.casa.x, u.casa.y - u.alt / 2, 150, u.alt + 10).setInteractive({ useHandCursor: true })
        .on('pointerdown', () => { if (this.amigos?.includes(u)) this.aoAmigo(u); });
      return u;
    });
    const forca = forcaDosMonstros(), lugares = this.luta.inimigos.length > LUGAR_INIMIGO.length ? LUGAR_QUATRO : LUGAR_INIMIGO;
    // as lutas da história foram medidas com a regra antiga: o monstro mais agressivo é o da luta solta, do bando e da emboscada
    this.agressivos = !!solta;
    const reforco = this.agressivos && this.luta.inimigos.length <= CARGAS.reforco.ate && mediaEmCampo() >= CARGAS.reforco.nivel;
    this.inimigos = this.luta.inimigos.map((t, i) => {
      const nivel = fatorNaLuta(this.luta, i);
      const u = this.completar(criarInimigo(this, t, lugares[i][0], lugares[i][1] + (reforco && i === 2 ? DESCE_COM_TRES : 0)), { ...INIMIGOS[t], vida: Math.round(INIMIGOS[t].vida * nivel * (this.luta.vida ?? 1) * forca.vida), atk: INIMIGOS[t].atk * nivel * (this.luta.atk ?? 1) * forca.atk });
      u.acima = lugares === LUGAR_QUATRO;
      if (this.luta.capitao) {
        const { elite, pedra } = INIMIGOS[t];
        // entre os pés e a barra: uma segunda linha no nome cairia em cima do golpe anunciado de quem está embaixo
        u.titulo = texto(this, u.casa.x, u.casa.y - 4, elite ? 'Elite Superior' : 'Capitão', 18, { color: COR.ouro }).setDepth(5001);
        u.enfeite = enfeitar(this, u, { v: this.luta.capitao.v, elite: elite ? pedra : null });
      }
      // o nível, só onde o lugar, o grupo ou a Infestação o fizeram subir: ao lado das cargas, porque junto do nome a linha cobre o menu e o vizinho
      if (this.luta.regiao || this.luta.piso || this.luta.mais) u.nv = texto(this, u.casa.x - 34, u.casa.y + 28, `Nv ${nivelNaLuta(this.luta, i)}`, 19).setOrigin(1, 0.5).setDepth(5001);
      if (reforco) u.cargas = u.cargasMax = Math.max(u.cargasMax, CARGAS.reforco.cargas);
      this.add.zone(u.casa.x, u.casa.y - u.alt / 2, 180, u.alt + 30).setInteractive({ useHandCursor: true })
        .on('pointerdown', () => { if (u.vivo) this.aoEscolher?.(u); });
      return u;
    });
    this.quatro = lugares === LUGAR_QUATRO;
    this.todos = [...this.herois, ...this.inimigos];
    for (const e of this.inimigos) this.anunciar(e);
    this.seta = this.add.triangle(0, 0, 0, 0, 30, 0, 15, 22, COR.ouroN).setStrokeStyle(3, COR.noite).setDepth(6000).setVisible(false);
    this.guias = naTela(this.add.graphics().setDepth(6990)); // ligam cada parte ao lugar dela no corpo do monstro
    const cmd = (rotulo, icone, cb, opc) => naTela(comando(this, 330, rotulo, cb, { icone, ...opc }));
    this.bs = [
      cmd('', 'corte', () => this.mirar(ataquesDe(this.ativo.cls)[0]), { principal: true }),
      cmd('', 'corte', () => this.mirar(ataquesDe(this.ativo.cls)[1]), { principal: true }),
      cmd('Defender', 'defender', () => this.defender()),
      cmd('Magias', 'corte', () => this.listarMagias()),
      cmd('Poções', 'pocao', () => this.mirarPocoes()),
    ];
    this.bRunico = cmd('', 'corte', () => this.mirarRunico()); // só com três pedras na arma
    this.bMagias = Array.from({ length: 5 }, (_, i) => cmd('', 'corte', () => this.usarMagia(i))); // o segundo nível do menu
    this.bPartes = Object.entries(PARTES).map(([p, { nome }]) => naTela(comando(this, 236, nome, () => this.escolherParte(p), { principal: true, aoAcender: (v) => { this.acesa = v ? p : null; } })));
    this.bVoltar = naTela(comando(this, 210, 'Voltar', () => this.voltar(), { icone: 'voltar', reto: true, tam: 30 }));
    this.mostrarOrdem = ordemDaLuta(this, naTela);
    this.toque = null; this.guarda = false;
    const aparar = () => { if (this.guarda && this.toque === null) this.toque = this.time.now; }; // vale só o primeiro toque de cada golpe
    this.input.on('pointerdown', aparar);
    this.input.keyboard?.on('keydown-SPACE', aparar);
    this.esconder();
    this.extras = solta ? controlesDaSolta(this, naTela) : null;
    if (this.vela) naTela(caber(this.add.image(L - 40, 122, 'vela'), 56).setDepth(6400)); // acesa nesta luta
    this.auto = false;
    if (emboscada) {
      const grito = naTela(texto(this, L / 2 - 90, 120, 'Emboscada!', 84, { titulo: true, color: '#ff8a70' }).setDepth(8700).setAlpha(0));
      this.tweens.add({ targets: grito, alpha: 1, duration: 150, hold: 900, yoyo: true, onComplete: () => grito.destroy() });
    }
    this.time.delayedCall(emboscada ? 1100 : 500, () => this.proximo()); // o primeiro golpe espera o aviso
  }

  completar(u, at) {
    Object.assign(u, { pocao: {}, efeitos: u.heroi ? efeitosDe(u.cls) : {}, novos: new Set(), vida: at.vida, max: at.vida, atk: at.atk, atkPerto: at.atkPerto, vel: at.vel, protecao: at.protecao, casa: { x: u.spr.x, y: u.spr.y } });
    carregar(u, u.heroi ? nivelDoHeroi(u.cls) : 0); // o nível só conta nas cargas do herói
    herdar(u);
    u.rotulo = texto(this, u.casa.x, u.casa.y + (u.heroi ? 50 : 46), '', 19).setDepth(5001);
    if (!u.heroi) { // o golpe anunciado, ao lado do monstro: nome, ícone e o retrato de quem vai receber
      Object.assign(u, { golpes: at.golpes, fechadas: new Set(), golpe: null, depois: [], tonto: false, atraso: false, dentro: null, firme: false, saco: 0, escudo: false, sombra: false, gritoDe: null, caido: false, quebrado: false, levanta: !!at.osso && !this.vela }); // `saco`: moedas roubadas; `levanta`: ainda pode se levantar uma vez
      u.aviso = texto(this, u.casa.x + 66, u.casa.y - 16, '', 21, { color: COR.ouro }).setOrigin(0, 0.5).setDepth(5002);
      u.rosto = this.add.image(u.casa.x + 158, u.casa.y - 52, 'retrato-warrior').setDepth(5002);
    }
    return u;
  }
  vivos(heroi) { return (heroi ? this.herois : this.inimigos).filter((u) => u.vivo); }
  esconder() { this.bs.forEach((b) => b.setVisible(false)); this.bRunico.setVisible(false); this.bMagias.forEach((b) => b.setVisible(false)); this.daLista = false; this.bPartes.forEach((b) => b.setVisible(false)); this.bVoltar.setVisible(false); this.aoEscolher = null; this.amigos = null;
    this.alvo = null; this.escolherParte = null; this.ficha?.destroy(); this.ficha = null; this.guias.clear(); this.acesa = null;
    this.herois.forEach((h) => h.spr.clearTint());
    this.vivos(false).forEach((e) => e.spr.setAlpha(1));
    this.frascos?.casas.forEach((c) => c.destroy()); this.frascos = null;
  }
  mirarPocoes() {
    this.esconder();
    this.destacar(this.ativo);
    this.frascos = fileiraPocoes(this, 655, 92, (id) => this.darPocao(id), (id) => this.amigosPara(id).length > 0);
    this.frascos.casas.forEach((c) => this.palco.naTela(c));
    this.bVoltar.surgir(this.frascos.voltar - 105, 655);
  }
  // Com um só para receber, bebe direto; com mais, espera o toque em quem vai receber.
  amigosPara(id) { return alvosPocao(this, this.ativo, id) ?? this.livres().filter((h) => serve(id, h)); }
  darPocao(id) {
    const amigos = this.amigosPara(id);
    if (amigos.length < 2) { if (amigos[0]) this.tomar(id, amigos[0]); return; }
    this.escolherAmigo(amigos, (h) => this.tomar(id, h));
  }
  // Poção ou magia de um só: espera o toque em quem vai receber.
  escolherAmigo(amigos, cb) {
    this.esconder();
    this.palco.focar({ x: 0, y: 110, zoom: 1.25 });
    this.herois.forEach((h) => { if (h.vivo && !amigos.includes(h)) h.spr.setTint(0x9c929f); });
    this.amigos = amigos; this.aoAmigo = cb;
    this.bVoltar.surgir(640, 655);
  }
  async tomar(id, alvo = this.ativo) {
    this.esconder();
    this.palco.focar();
    this.seta.setVisible(false);
    this.ativo.cargas -= 1;
    await beber(this, this.ativo, id, alvo);
    await this.encerrar();
  }
  menu() {
    if (this.auto) { jogarSozinho(this); return; }
    this.esconder();
    const u = this.ativo, ataques = ataquesDe(u.cls);
    const [um, dois, defender, magias, pocoes] = this.bs, { tipo } = HEROIS[u.cls];
    ataques.forEach((a, i) => this.bs[i].desenho(a.icone ?? tipo).rotular(a.nome));
    magias.desenho(tipo);
    pocoes.ligar(temPocao());
    const r = u.runico, pronto = !!r && runicoPronto(u.carga);
    if (r) this.bRunico.desenho(`runa-${r.runas[0]}`).rotular(`${r.nome} ${u.carga}/${RUNICO.carga}`).ligar(pronto).realcar(pronto); // acende quando carrega
    this.abrirLeque([um, ...(ataques[1] ? [dois] : []), ...(r ? [this.bRunico] : []), magias, defender, pocoes]);
  }
  abrirLeque(lista) {
    const u = this.ativo, vista = this.destacar(u);
    emLeque(lista, Math.max(400, (u.casa.x - vista.x) * vista.zoom + 95), (u.casa.y - u.alt * 0.5 - vista.y) * vista.zoom);
  }
  // Segundo nível: as magias do herói, com o custo, e o Voltar no fim. Sem MP, a magia aparece apagada.
  listarMagias() {
    this.esconder();
    const u = this.ativo;
    const usados = magiasDe(u).map((m, i) => this.bMagias[i].desenho(m.icone).rotular(`${m.nome} ${m.custo} MP`).gasta(m.acoes).ligar(this.podeMagia(u, m)));
    this.abrirLeque([...usados, this.bVoltar]);
  }
  alvosApoio(a) { return alvosDe(this, this.ativo, a); }
  podeMagia(u, m) { return u.mp >= m.custo && daTempo(u, m) && (!m.apoio || alvosDe(this, u, m.apoio).length > 0); }
  usarMagia(i) {
    const m = magiasDe(this.ativo)[i], a = m.apoio;
    if (!this.podeMagia(this.ativo, m)) return;
    if (!a) { this.mirar(m.golpe); return; }
    if (a.em === 'inimigo') { this.escolherMonstro(a); return; }
    if (a.em !== 'amigo' && a.em !== 'caido') { this.apoiar(a); return; }
    const amigos = this.alvosApoio(a);
    if (amigos.length < 2) { this.apoiar(a, amigos[0]); return; }
    this.escolherAmigo(amigos, (h) => this.apoiar(a, h));
    this.daLista = true; // o Voltar devolve à lista
  }
  // Apoio num monstro só (Marcar alvo): espera o toque nele. Com um só de pé, vai direto.
  escolherMonstro(a) {
    const vivos = this.vivos(false);
    if (vivos.length < 2) { this.apoiar(a, vivos[0]); return; }
    this.esconder();
    this.herois.forEach((h) => { if (h.vivo) h.spr.clearTint(); });
    this.palco.focar(this.quatro ? PERTO_DE_QUATRO : { x: 332, y: 90, zoom: 1.35 });
    this.bVoltar.surgir(this.quatro ? 470 : 40, 664);
    this.aoEscolher = (e) => this.apoiar(a, e);
    this.daLista = true;
  }
  // Um passo só: do alvo de uma magia para a lista; do resto, para o menu.
  voltar() { if (this.daLista) this.listarMagias(); else this.menu(); }
  // A câmera chega perto de quem age e os outros heróis escurecem. Os monstros continuam à vista: o golpe anunciado decide a jogada.
  destacar(u) {
    this.herois.forEach((h) => { if (h !== u && h.vivo) h.spr.setTint(0x9c929f); });
    return this.palco.focar(this.quatro ? PERTO_DE_QUATRO : { x: 170, y: 50 + (u.casa.y - 270) * 0.11, zoom: 1.25 });
  }

  proximo() {
    if (this.fim) return;
    if (this.ativo?.heroi) passarPocoes(this.ativo);
    if (this.ativo) recarregar(this.ativo);
    this.fila = this.fila.filter(naVez);
    if (!this.fila.length) {
      this.fila = this.porVelocidade();
      if (this.emboscada) { this.emboscada = false; this.fila.sort((a, b) => !!a.heroi - !!b.heroi); } // só a primeira rodada
      this.passarMuralha((por) => !por.vivo); // quem ergueu caiu: conta por rodada
      this.herois.forEach((h) => { h.enredado = false; }); // o Cipó atrasa cada um uma vez por rodada
    }
    const u = this.ativo = this.fila.shift();
    this.passarMuralha((por) => por === u);
    u.atraso = false;
    if (u.defendendo) { u.defendendo = false; u.spr.play(`${u.cls}-idle`); }
    this.seta.setVisible(true).setPosition(u.casa.x, u.casa.y - u.alt - 24);
    if (u.heroi) this.vezDoHeroi(u); else this.time.delayedCall(450, () => this.vezDoInimigo(u));
  }

  // Com carga sobrando, o mesmo herói continua; senão, a vez passa.
  seguir() {
    const u = this.ativo;
    if (!u?.heroi || !u.vivo || u.cargas <= 0) { this.proximo(); return; }
    this.seta.setVisible(true);
    this.menu();
  }

  // O ácido queima no começo da vez; atordoado ou engolido, a vez passa.
  async vezDoHeroi(u) {
    if (u.acido) {
      const a = u.acido;
      if ((a.turnos -= 1) <= 0) u.acido = null;
      respingar(this, 'acido', u.spr.x, u.spr.y, 0.42);
      await ferir(this, u, a.dano);
      if (!u.vivo) { await this.encerrar(); return; }
    }
    pulsar(this, u);
    if (u.preso || u.atordoado) {
      u.atordoado = false;
      this.seta.setVisible(false);
      await espera(this, 450);
      u.cargas = 0; // vez perdida também é vez: o esqueleto do Necromante golpeia
      if (u.favor) await this.encerrar(); else this.proximo();
      return;
    }
    this.menu();
  }

  mirar(golpe) {
    const u = this.ativo;
    this.esconder();
    this.daLista = !!golpe.id; // magia tem `id`; o ataque comum, não
    this.herois.forEach((h) => { if (h.vivo) h.spr.clearTint(); });
    if (golpe.todos) { this.agir(u, this.vivos(false), golpe); return; }
    this.palco.focar(this.quatro ? PERTO_DE_QUATRO : { x: 332, y: 90, zoom: 1.35 });
    this.bVoltar.surgir(this.quatro ? 470 : 40, 664); // com quatro a câmera chega menos, e no canto ele taparia o Anão
    this.aoEscolher = (alvo) => this.mirarParte(u, alvo, golpe);
    const vivos = this.vivos(false);
    if (vivos.length === 1) this.aoEscolher(vivos[0]);
  }
  // Golpe rúnico: os de um alvo só esperam o toque no monstro; os outros saem na hora.
  mirarRunico() {
    const u = this.ativo;
    if (!u.runico || !runicoPronto(u.carga)) return;
    this.esconder();
    this.herois.forEach((h) => { if (h.vivo) h.spr.clearTint(); });
    const vivos = this.vivos(false);
    if (DANO_RUNICO[u.runico.id].em !== 'um') { this.runico(u, null); return; }
    this.palco.focar(this.quatro ? PERTO_DE_QUATRO : { x: 332, y: 90, zoom: 1.35 });
    this.bVoltar.surgir(this.quatro ? 470 : 40, 664); // com quatro a câmera chega menos, e no canto ele taparia o Anão
    this.aoEscolher = (alvo) => this.runico(u, alvo);
    if (vivos.length === 1) this.aoEscolher(vivos[0]);
  }
  async runico(u, alvo) {
    this.esconder();
    this.palco.focar();
    this.seta.setVisible(false);
    u.cargas -= RUNICO.acoes;
    u.carga = usarRunico();
    await soltarRunico(this, u, alvo, { vivos: () => this.vivos(false), herois: () => this.vivos(true), bater: (o, d, t) => this.golpearMonstro(o, d, t), atrasar: (o) => this.atrasar(o) });
    await this.encerrar();
  }
  // Joga a vez dele para o fim; quem já agiu nesta rodada fica para o fim da próxima.
  atrasar(e) { if (this.fila.includes(e)) this.fila = [...this.fila.filter((u) => u !== e), e]; else e.atraso = true; }
  // O golpe do elite usa a pedra dele, em quem acabou de levar `dano`.
  async runaDoElite(e, h, dano) {
    const r = runaDoGolpe(e.tex, dano, h, this.livres());
    if (r.cura) { faisca(this, e, 'sangue'); curar(this, e, r.cura); }
    const bate = (alvo, d) => { const [quem, k] = interceptar(this, alvo); return ferir(this, quem, d * k); };
    if (r.espalha.length) await Promise.all(r.espalha.map((s) => { faisca(this, s.alvo, 'fogo'); return bate(s.alvo, s.dano); }));
    if (r.atrasa && h.vivo) { faisca(this, h, 'gelo'); this.atrasar(h); }
    if (r.salto) { faisca(this, r.salto.alvo, 'raio', h); await bate(r.salto.alvo, r.salto.dano); }
  }

  // Escolhido o monstro, mostra o que se sabe dele e as partes; tocar em outro monstro troca o alvo.
  mirarParte(u, alvo, golpe) {
    this.alvo = alvo;
    this.escolherParte = (p) => { this.esconder(); this.agir(u, [alvo], golpe, p); };
    const todas = alvo.fechadas.size === this.bPartes.length;
    this.vivos(false).forEach((e) => e.spr.setAlpha(e === alvo ? 1 : 0.45));
    const v = this.vista = this.palco.focar({ x: alvo.casa.x - 470, y: alvo.casa.y - 300, zoom: 1.45 });
    Object.entries(PARTES).forEach(([p, parte], i) => this.bPartes[i].desenho(iconeDaParte(alvo.tex, p)).rotular((INIMIGOS[alvo.tex].corpo && parte.goblin) || parte.nome).ligar(todas || !alvo.fechadas.has(p)));
    this.pontas = emLeque(this.bPartes, (alvo.casa.x - v.x) * v.zoom - 440, (alvo.casa.y - alvo.alt * 0.5 - v.y) * v.zoom);
    if (!this.bVoltar.visible) this.bVoltar.surgir(40, 664);
    this.ficha?.destroy();
    this.ficha = this.palco.naTela(fichaDoMonstro(this, alvo.tex));
  }
  // Defender encerra a vez, com quantas cargas houver.
  async defender() {
    this.esconder();
    this.palco.focar();
    this.ativo.cargas = 0;
    this.ativo.defendendo = true;
    this.ativo.mp = Math.min(this.ativo.mpMax, this.ativo.mp + MP_DEFENDER);
    this.ativo.spr.play(`${this.ativo.cls}-defend`);
    await espera(this, 500);
    if (this.ativo.favor) await this.encerrar(); else this.proximo();
  }

  // Muralha, Provocar e as que duram (habilidades.js). A Muralha conta pelas vezes de quem a ergueu, para cobrir a vez de todos os monstros; o Provocar, pela vez de cada monstro.
  async apoiar(a, alvo = null) {
    const u = this.ativo;
    this.esconder();
    this.palco.focar();
    this.seta.setVisible(false);
    u.cargas -= acoesDe(a);
    u.mp -= a.custo;
    if (a.id === 'muralha' || a.id === 'provocar') {
      u.spr.play(`${u.cls}-defend`);
      tocarMagia(this, a.id);
      await tween(this, { targets: u.spr, scaleX: u.esc * 1.12, scaleY: u.esc * 1.12, duration: 160, yoyo: true });
      if (a.id === 'muralha') for (const h of this.vivos(true)) { h.armadura = { corte: a.corte, turnos: a.turnos, por: u }; marcarAura(h, a.id); }
      else for (const e of this.vivos(false)) {
        e.provocado = { por: u, turnos: a.turnos };
        for (const g of [e.golpe, ...e.depois]) if (g?.alvo) g.alvo = u; // os golpes já anunciados mudam de alvo
      }
      if (a.id === 'provocar') marcarAura(u, a.id);
      await espera(this, 420);
      u.spr.setScale(u.esc).play(`${u.cls}-idle`);
    } else await lancar(this, u, a, alvo ? [alvo] : this.alvosApoio(a));
    if (a.id === 'favor') await this.favorGolpe(u);
    await this.encerrar();
  }
  reerguer(h, volta) { reanimar(h, volta); soltarGuarda(this, h); }
  // Muralha e Guardar contam os turnos de quem lançou.
  passarMuralha(vale) { for (const h of this.herois) for (const k of ['armadura', 'guarda']) if (h[k] && vale(h[k].por) && (h[k].turnos -= 1) <= 0) h[k] = null; }

  async agir(u, alvos, golpe, parte = null) {
    this.palco.focar();
    this.seta.setVisible(false);
    u.cargas -= acoesDe(golpe);
    const comum = !golpe.id; // toda magia gasta MP, não carrega o golpe rúnico nem leva runa
    if (!comum) u.mp -= golpe.custo;
    else if (u.runico) u.carga = carregarRunico(u.carga);
    const antes = alvos[0].vida;
    await this.bater(u, alvos, golpe, parte, comum && !golpe.perto); // as pedras são da arma: a adaga do Ladino não as usa
    if (golpe.dreno) drenar(this, u, antes - alvos[0].vida, golpe.dreno);
    for (const e of alvos) depoisDoGolpe(this, u, golpe, e);
    await this.sentir(alvos[0], parte);
    await this.encerrar();
  }
  async bater(u, alvos, golpe, parte = null, comRunas = false) {
    const corpo = golpe.perto || (!aDistancia(u.cls) && !FX_MAGIA[golpe.fx]?.chao), avanco = { dx: 30, dy: 0 };
    const { tipo } = HEROIS[u.cls], outros = () => this.vivos(false).filter((e) => e !== alvos[0]);
    // a parte escolhida só vale no alvo escolhido
    const acertar = async (a) => {
      const { dano, critico } = rolarGolpe(atkDe(u, golpe), golpe), fixo = a === alvos[0], perto = golpe.respinga ? outros() : [];
      if (golpe.derruba) a.escudo = false; // o escudo cai antes: o dano entra inteiro
      const r = comRunas && fixo && u.runas?.length ? aplicarRunas(this, u, a, dano, outros(), { bater: (o, d, t) => this.golpearMonstro(o, d, t), atrasar: (o) => this.atrasar(o) }) : null;
      await Promise.all([...(r?.feitos ?? []), this.golpearMonstro(a, (dano + (r?.bonus ?? 0)) * noOsso(golpe, a) * rende(a.tex, tipo, fixo ? parte : null) * (fixo ? peso : 1), tipo, fixo ? parte : null, critico || !!golpe.certo),
        ...perto.map((e) => this.golpearMonstro(e, dano * golpe.respinga * rende(e.tex, tipo), tipo))]);
    };
    const peso = parte ? PARTES[parte].mult * (alvos[0].fechadas.has(parte) ? FECHADA : 1) : 1;
    if (corpo) await this.caminhar(u, alvos[0].casa.x - 115, alvos[0].casa.y + 1);
    for (let i = 0; i < golpe.golpes; i++) {
      const som = golpe.id ? () => { if (!i) tocarMagia(this, golpe.id); } : null; // o som da magia já traz todos os golpes
      const sorteado = golpe.outro && i ? Phaser.Utils.Array.GetRandom(outros()) : null, quem = sorteado ? [sorteado] : alvos.filter((a) => a.vivo);
      if (!quem.length) break;
      if (u.cls === 'rogue' && golpe.perto) await adagar(this, u, alvos[0], acertar, avanco, som);
      else await golpear(this, u, quem, acertar, corpo ? avanco : null, som, golpe.fx);
    }
    if (corpo) { u.spr.setFlipX(true); await this.caminhar(u, u.casa.x, u.casa.y); u.spr.setFlipX(false); }
  }
  // O golpe de um herói num monstro: o escudo corta cabeça e peito e cai com o golpe nas pernas.
  // `quebrado`: caiu com golpe na cabeça ou de impacto, e não se levanta mais.
  async golpearMonstro(e, dano, tipo, parte = null, critico = false) {
    if (parte === 'nucleo' && !INIMIGOS[e.tex].corpo) marcar('nucleo'); // núcleo é o do slime
    if (e.escudo && parte) {
      if (parte === 'base') e.escudo = false; else dano *= 1 - GOLPES.escudo.corte;
    }
    if (e.sombra) { // o fogo e o golpe na cabeça desfazem e entram inteiros
      if (parte === 'cabeca' || tipo === 'fogo') e.sombra = false; else if (parte) dano *= 1 - GOLPES.sombra.corte;
    }
    const estava = e.vivo, feito = ferir(this, e, dano, critico);
    if (estava && !e.vivo) {
      e.quebrado = parte === 'cabeca' || tipo === 'impacto';
      if (e.quebrado && INIMIGOS[e.tex].osso) marcar('quebrados');
    }
    await feito;
  }
  async caminhar(u, x, y) {
    u.spr.setDepth(y).play(`${u.cls}-walk`);
    await tween(this, { targets: u.spr, x, y, duration: 420, ease: 'Sine.easeInOut' });
    u.spr.play(`${u.cls}-idle`);
  }

  // ---- vez dos monstros: cada um executa o golpe que já tinha anunciado e anuncia o próximo ----
  livres() { return this.vivos(true).filter((h) => !h.preso); }
  // `golpe` é o primeiro da vez; `depois`, os que vêm em seguida, um por carga. Fusão e engolir tomam a vez inteira. O golpe que se prepara
  // (martelo, montante, salto) vai para o fim, depois dos leves; erguido, é o primeiro da vez seguinte. Na história, ele também toma a vez.
  anunciar(e) {
    const estado = { herois: this.livres(), monstros: this.vivos(false), fundiu: this.fundiu, moedas: jogo.moedas };
    e.depois = [];
    if (!estado.herois.length) { if (!e.golpe?.erguido) e.golpe = null; return; }
    if (!e.golpe?.erguido) e.golpe = decidir(e, estado);
    if (this.agressivos && prepara(e.golpe)) [e.golpe, ...e.depois] = [...completar(e, estado), e.golpe];
    else if (!tomaVez(e.golpe)) e.depois = completar(e, estado);
  }
  cancelar(e) { e.golpe = null; e.depois = []; }
  async vezDoInimigo(u) {
    this.seta.setVisible(false);
    u.fechadas.clear();
    u.escudo = false; // o escudo vale até a vez seguinte dele
    u.sombra = false; // a sombra, também
    if (u.veneno) { // no começo da vez dele; pode matar, e o esqueleto ainda se levanta depois
      await this.golpearMonstro(u, doVeneno(u));
      if (!u.vivo) { await this.encerrar(); return; }
    }
    if (u.caido) await this.levantar(u);
    else if (u.dentro) await digerir(this, u, u.dentro, (h) => ferir(this, h, rolar(ataqueDe(u), GOLPES.engolir.digere)));
    else {
      if (u.musgo) await this.brotarVida(u);
      const fica = await this.golpes(u);
      if (fica.vivo && !fica.dentro) this.anunciar(fica);
    }
    if (u.provocado && (u.provocado.turnos -= 1) <= 0) u.provocado = null;
    if (u.grito) u.grito -= 1;
    passarMal(u);
    await this.encerrar();
  }
  // O Musgo: um pouco de vida no começo de cada uma das vezes seguintes.
  async brotarVida(u) {
    u.musgo -= 1;
    const ganho = Math.min(u.max - u.vida, Math.round(u.max * GOLPES.musgo.cura));
    if (!ganho) return;
    u.vida += ganho;
    numero(this, u.spr.x, u.spr.y - u.alt - 10, ganho, false, false, '#8ee07a');
    await espera(this, 320);
  }
  // Os golpes da vez, um por carga. Sem golpe, foi interrompido e só se recompõe. Devolve quem fica em campo.
  async golpes(u) {
    let fica = u;
    while (u.golpe) {
      u.cargas = tomaVez(u.golpe) ? 0 : u.cargas - 1;
      fica = await this.executar(u, u.golpe);
      if (fica !== u || !u.vivo || u.dentro || u.cargas <= 0 || !u.depois.length || !this.livres().length) break;
      u.golpe = u.depois.shift();
      await espera(this, 200);
    }
    return fica;
  }
  // Fica em pedaços no chão, avisando que vai se levantar.
  tombar(e) {
    Object.assign(e, { caido: true, golpe: { id: 'levantar' }, depois: [], tonto: false, atraso: false, escudo: false, veneno: null, sofre: null, fumaca: null });
    e.fechadas.clear();
  }
  async levantar(u) {
    Object.assign(u, { caido: false, vivo: true, vida: Math.round(u.max * GOLPES.levantar.vida), golpe: null });
    await erguerDoChao(this, u);
    this.anunciar(u);
  }
  // Devolve quem fica em campo: na fusão pode ser o outro.
  async executar(u, g) {
    const cfg = GOLPES[g.id];
    if (g.id === 'fusao') {
      if (g.par.vivo && !g.par.dentro) return this.unir(u, g.par);
      return u;
    }
    if (ERGUIDOS.includes(g.id) && !g.erguido) { g.erguido = true; await erguerMartelo(this, u); return u; }
    if (g.id === 'escudo') { u.escudo = true; await erguerEscudo(this, u); return u; }
    if (g.id === 'grito' || g.id === 'avivar') {
      await gritar(this, u, g.id === 'avivar' ? [0x3da5ff, 0x9fe0ff] : undefined); // o Avivar é o Grito, em azul
      for (const m of this.vivos(false)) if (m !== u) Object.assign(m, { grito: cfg.vezes, gritoDe: g.id });
      return u;
    }
    if (g.id === 'sombra') { u.sombra = true; await sumirNaSombra(this, u); return u; }
    if (g.id === 'musgo') { u.musgo = cfg.vezes; await brotar(this, u); return u; }
    if (g.id === 'salto' && !g.erguido) { g.erguido = true; await agachar(this, u); return u; }
    if (!this.livres().includes(g.alvo)) g.alvo = this.livres().sort((a, b) => a.vida - b.vida)[0];
    // o golpe na cabeça e a Fumaça não somam: vale a maior chance
    const chance = Math.max(u.tonto ? PARTES.cabeca.erro : 0, u.fumaca?.chance ?? 0);
    const alvo = g.alvo, errou = chance > 0 && Math.random() < chance;
    u.tonto = false; g.erguido = false;
    if (ERGUIDOS.includes(g.id) || g.id === 'salto') u.firme = false;
    if (g.id === 'engolir' && this.livres().length < 2) g.id = 'martelo'; // o último de pé não some da luta
    const outro = cfg.alvos === 2 ? Phaser.Utils.Array.GetRandom(this.livres().filter((h) => h !== alvo)) : null;
    const demais = cfg.todos ? this.livres().filter((h) => h !== alvo) : [];
    const { aparar: janela } = forcaDosMonstros();
    let aparou = false;
    this.toque = null; this.guarda = !errou;
    this.ritmo.normal(!errou); // em 2x, o golpe no ar corre em 1x: o aparo tem o mesmo tempo
    const abrir = errou ? null : anelDoGolpe(this, alvo, CHEGA[g.id], janela);
    const aparado = async () => {
      if (!this.guarda) return aparou;
      this.guarda = false; abrir();
      this.ritmo.normal(false);
      aparou = this.toque !== null && this.time.now - this.toque <= janela;
      if (aparou) this.mostrarAparo(alvo);
      return aparou;
    };
    const acertar = errou ? (h) => desviar(this, h) : async (mirado) => {
      if (await aparado()) return;
      const [h, k] = interceptar(this, mirado); // Guardar: o golpe e o que ele deixa vão para o Paladino
      if (GOLPES[g.id].quebraDefesa && h.defendendo) { h.defendendo = false; h.spr.play(`${h.cls}-idle`); }
      const defendeu = h.defendendo;
      if (g.id === 'roubo' && !defendeu) this.roubar(u, h);
      const antes = h.vida;
      await ferir(this, h, rolar(ataqueDe(u), GOLPES[g.id].mult) * k, false, GOLPES[g.id]); // o golpe diz se fura a armadura
      if (INIMIGOS[u.tex].elite) await this.runaDoElite(u, h, antes - h.vida);
      if (!h.vivo || defendeu) return; // defender anula o ácido, o atordoamento, o roubo, o cipó e a alma sugada
      if (g.id === 'sugar' && h.mp > 0) {
        const tira = Math.min(h.mp, cfg.mp);
        h.mp -= tira;
        soltarAlma(this, u, h, tira);
      }
      if (g.id === 'cipo' && !h.enredado) { h.enredado = true; this.atrasar(h); }
      if (h.efeitos.purificar) return; // Purificar impede o ácido e o atordoamento
      if (g.id === 'acido') h.acido = { turnos: cfg.turnos, dano: ataqueDe(u) * cfg.queima };
      if (GOLPES[g.id].atordoa) h.atordoado = true;
    };
    if (g.id === 'engolir' && !errou) {
      // com Guardar, quem vai para a boca é o Paladino, com o corte no golpe
      const [engolido, k] = quemLeva(alvo);
      await engolir(this, u, engolido, k === 1 ? acertar : async () => {
        if (await aparado()) return;
        await ferir(this, engolido, rolar(ataqueDe(u), GOLPES[g.id].mult) * k, false, GOLPES[g.id]);
      }, aparado);
      if (!aparou && engolido.vivo) { u.dentro = engolido; engolido.preso = u; engolido.defendendo = false; }
    } else await { acido: cuspir, chicote: chicotear, martelo: martelar, engolir: chicotear, facada, roubo: facada, duplo, salto: saltar, espadada: facada, montante,
      varrida: (s, m, a, f) => varrida(s, m, a, outro, f), machadada, machados, soco: socar, tremor: (s, m, a, f) => tremer(s, m, a, outro, f), cipo: (s, m, a, f) => enredar(s, m, a, f, async () => errou || aparado()),
      espectral: machadada, sugar: machadada, geada: machadada, quebra: machadada, 'chama-azul': machadada, rasgo: machados, congelar: montante,
      labareda: (s, m, a, f) => varrida(s, m, a, outro, f), explosao: (s, m, a, f) => explodir(s, m, [a, ...demais], f) }[g.id](this, u, alvo, acertar);
    if (aparou && u.vivo) await this.bater(alvo, [u], { ...ataquesDe(alvo.cls).at(-1), mult: APARAR.contra });
    return u;
  }
  mostrarAparo(h) {
    marcar('aparos');
    const { spr } = h, y = spr.y - h.alt / 2;
    tocar(this, 'espada', 1);
    efeito(this, 'warrior', spr.x + 30, y, 0.9);
    this.cameras.main.shake(120, 0.006);
    spr.play(`${h.cls}-defend`);
    const g = this.add.graphics({ x: spr.x, y }).setDepth(8600).lineStyle(8, COR.ouroN, 1).strokeCircle(0, 0, 34);
    this.tweens.add({ targets: g, scale: 2.6, alpha: 0, duration: 320, ease: 'Quad.easeOut', onComplete: () => g.destroy() });
    this.time.delayedCall(380, () => { if (h.vivo && !h.defendendo && spr.texture.key.includes('defend')) spr.play(`${h.cls}-idle`); });
  }
  async unir(a, b) {
    const [fica, some] = a.tex === 'blue-slime' ? [a, b] : [b, a], cfg = GOLPES.fusao;
    this.fundiu = true;
    for (const e of [a, b]) { desfazerMartelo(this, e); this.cancelar(e); }
    some.vivo = false;
    fica.vida = fica.max = Math.round((fica.vida + some.vida) * cfg.vida);
    fica.atk = Math.round(Math.max(a.atk, b.atk) * cfg.atk);
    fica.golpes = [...new Set([...fica.golpes, ...some.golpes])];
    await fundir(this, fica, some, 1.35);
    return fica;
  }
  roubar(e, h) {
    const n = e.saco ? 0 : furtar(GOLPES.roubo.moedas);
    if (!n) return;
    e.saco = n;
    moedas(this, h, e, n, -1);
  }
  devolverMoedas(e) {
    const n = e.saco;
    if (!n) return;
    e.saco = 0;
    recuperar(n);
    moedas(this, e, this.vivos(true)[0] ?? this.herois[0], n, 1);
  }
  async soltar(e) {
    const h = e.dentro;
    if (!h) return;
    e.dentro = null; h.preso = null;
    await devolver(this, e, h);
  }

  // O que acontece com o monstro conforme a parte atingida.
  async sentir(e, parte) {
    if (!parte || e.fechadas.has(parte)) return;
    e.fechadas.add(parte);
    if (!e.vivo) return;
    if (parte === 'cabeca') e.tonto = true;
    if (parte === 'base') {
      // cancela um salto armado, com a mesma trava do martelo
      if (e.golpe?.id === 'salto' && e.golpe.erguido && !e.firme) { marcar('saltos'); desfazerMartelo(this, e); this.cancelar(e); e.firme = true; }
      this.atrasar(e);
    }
    if (parte === 'nucleo') {
      this.devolverMoedas(e);
      // cancela um martelo, um montante ou um soco; o seguinte do mesmo monstro sai de qualquer jeito, senão ele nunca bateria
      if (ERGUIDOS.includes(e.golpe?.id) && e.golpe.erguido && !e.firme) { desfazerMartelo(this, e); this.cancelar(e); e.firme = true; }
      if (e.dentro) { this.cancelar(e); await this.soltar(e); }
      for (const m of this.vivos(false)) if (m.golpe?.id === 'fusao' && (m === e || m.golpe.par === e)) m.golpe = null;
    }
  }

  // O esqueleto corta o monstro mais perto: na hora do chamado e ao fim das vezes seguintes dele. Fica atrás do Necromante; nos lugares
  // do fundo, à frente dele, porque atrás a câmera do menu o cortaria.
  erguerFavor(u) { return esqueleto(this, u.casa.x + (u.casa.x < 300 ? 70 : -78), u.casa.y - 12); }
  async favorAgir(u) {
    if (favorPronto(u)) await this.favorGolpe(u);
  }
  async favorGolpe(u) {
    const perto = (e) => Math.hypot(e.casa.x - u.casa.x, e.casa.y - u.casa.y), alvo = this.vivos(false).sort((a, b) => perto(a) - perto(b))[0];
    if (alvo) await golpeDoFavor(this, u, u.favor.spr, alvo, (dano) => this.golpearMonstro(alvo, dano, 'corte'));
  }
  async encerrar() {
    if (this.ativo?.heroi && this.ativo.cargas <= 0) await this.favorAgir(this.ativo);
    for (const e of this.inimigos) if (!e.vivo) { desfazerMartelo(this, e); this.devolverMoedas(e); await this.soltar(e); }
    // o esqueleto que acabou de cair fica no chão, se ainda houver alguém de pé; sem ninguém de pé, a luta acaba na hora
    const dePe = this.vivos(false).length;
    for (const e of this.inimigos) {
      if (!e.vivo && e.levanta) {
        e.levanta = false;
        if (dePe && !e.quebrado) this.tombar(e); else sumir(this, e);
      } else if (e.caido && !dePe) { e.caido = false; sumir(this, e); }
    }
    // só sobraram engolidos: o slime devolve, senão ninguém mais teria vez
    if (!this.livres().length) for (const e of this.vivos(false)) await this.soltar(e);
    await espera(this, 180);
    if (!this.vivos(false).length) {
      this.fim = true;
      this.herois.forEach(dispensar);
      terminarLuta('vitoria');
      // com a conta o prêmio é o do servidor: o pedido sai já, durante a animação
      const [ganho] = await Promise.all([gancho.conta ? vencerNaConta({ herois: this.herois }) : vencer(this.luta, { herois: this.herois }), espera(this, 500)]);
      this.volta.aoVencer?.();
      trocarCena(this, 'Resultado', { ganho, lugar: this.lugar, volta: this.volta.cidade, fundoDaRegiao: CENARIOS_DE_REGIAO[this.luta.regiao]?.fundo });
    } else if (!this.vivos(true).length) { this.fim = true; this.herois.forEach(dispensar); derrota(this); } else this.seguir();
  }

  // Golpe anunciado de cada monstro e estados dos dois lados.
  avisos() {
    const g = this.sinais;
    for (const e of this.inimigos) {
      const v = naVez(e) && !this.fim && this.ativo !== e && (!this.alvo || this.alvo === e), a = v && !e.dentro ? e.golpe : null;
      let x = e.acima ? e.casa.x - 140 : e.casa.x + e.alt * 0.62 - 60; // ao lado (ou acima) da cabeça; acompanha quem cresceu na fusão
      // por pouco os outros golpes não caberiam ao lado, e embaixo cairiam no vizinho: chega tudo para a esquerda
      const sobra = sobraDoDano(e), limite = ATE_ONDE_CABE - (e.previsto?.width ?? 0) - sobra;
      // com três dígitos os dois números engordam, e o anúncio pode precisar chegar mais (50 em vez de 30)
      if (!e.acima && e.depois.length && x > limite && x - limite < (sobra ? 50 : 30)) x = limite;
      let y = e.acima ? e.casa.y - Math.min(e.alt, 140) - 26 : e.casa.y - 52; // o teto: acima disso o anúncio de baixo cobre o nome do de cima
      e.aviso.setVisible(!!a).setX(x + (e.acima ? 59 : 66)); e.rosto.setVisible(!!a?.alvo);
      if (a) {
        // o nome que passaria da borda da tela (monstro do meio) quebra em duas linhas, a segunda para baixo
        const { nome } = GOLPES[a.id];
        e.aviso.setText(nome).setY(e.acima ? y - 42 : e.casa.y - 16).setScale(1);
        // com quatro, o vizinho da direita começa logo ali; com três golpes, o terceiro ocupa a linha do nome
        const cabe = e.acima ? 128 : e.depois.length > 1 ? Math.min(118, 1179 - e.aviso.x) : Infinity;
        if (e.aviso.width > cabe) e.aviso.setScale(cabe / e.aviso.width);
        if (e.aviso.x + e.aviso.displayWidth > 1180) e.aviso.setText(nome.replace(/ (?=\S+$)/, '\n')).setY(e.casa.y - 16 + e.aviso.height / 4);
        // em duas linhas e com outro golpe embaixo, o conjunto sobe para não cair no nome do monstro
        if (e.aviso.text.includes('\n') && e.depois.length) { y -= 34; e.aviso.y -= 34; }
        // com quatro, o segundo golpe do monstro de cima passaria por baixo dos botões: o anúncio inteiro chega para a esquerda
        const { worldView: vista, zoom } = this.cameras.main;
        if (e.acima && e.depois.length && (e.aviso.y - 17 - vista.y) * zoom < FUNDO_DOS_BOTOES) {
          const sobra = Math.max(0, e.aviso.x + e.aviso.displayWidth + 107 - (vista.x + INICIO_DOS_BOTOES / zoom)); // 107: ícone, retrato e dano do segundo
          x -= sobra; e.aviso.x -= sobra;
        }
        g.por(iconeDoGolpe(e, a.id), x + 84, y, 50);
        if (a.alvo) { g.por('alvo', x + 125, y, 26); e.rosto.setX(x + 158).setTexture(`retrato-${quemLeva(a.alvo)[0].cls}`).setDisplaySize(46, 46).setY(y); }
      }
      mostrarPrevisto(this, e, a, x, y);
      mostrarSeguintes(this, g, e, a, x);
      if (v && e.provocado?.por.vivo) g.por('provocar', e.casa.x - e.alt * 0.62 - 16, e.casa.y - 66, 40);
      if (v && e.escudo) g.por('escudo', e.casa.x - e.alt * 0.62 - 16, e.casa.y - 112, 42);
      if (v && e.tonto) g.por('atordoado', e.casa.x - e.alt * 0.62 - 16, e.casa.y - 20, 44);
      // a sombra e o Avivar vão num selo ao lado da barra do próprio monstro: do lado sem vizinho (à direita no do meio e com quatro)
      const direita = e.acima || this.inimigos.indexOf(e) === 1, selo = [e.casa.x + (direita ? 75 : -75), e.casa.y + (direita ? 14 : 2), 36];
      if (v && e.sombra) g.por('selo-sombra', ...selo);
      if (v && e.grito && e.gritoDe === 'avivar') g.por('selo-avivar', ...selo);
      else if (v && e.grito) g.por('grito', e.casa.x - e.alt * 0.62 - 16, e.casa.y - 112, 42);
      if (v && e.musgo) g.por('musgo', e.casa.x - e.alt * 0.62 - 16, e.casa.y - (e.grito ? 156 : 112), 40);
    }
    for (const h of this.herois) {
      if (!h.vivo) continue;
      const marcas = ['acido', h.atordoado && 'atordoado', h.preso && 'engolir', h.armadura && 'muralha'].filter((k) => k && (k !== 'acido' || h.acido));
      const vista = this.cameras.main.worldView, direita = h.casa.x + 76 + (h.icones?.size ?? 0) * 25;
      // à esquerda da barra; se a fila sairia da tela (herói da ponta com a câmera perto), vai para a direita, depois das poções
      const cabe = h.casa.x - 96 - (marcas.length - 1) * 38 >= vista.x;
      marcas.forEach((k, i) => g.por(k, cabe ? h.casa.x - 78 - i * 38 : direita + i * 38, h.casa.y + 8, 36));
      // a de guardado fica sempre à direita; só passa para a esquerda se não couber
      if (quemLeva(h)[0] === h) continue;
      const x = direita + (cabe ? 0 : marcas.length * 38);
      g.por('guardar', x + 18 <= vista.right ? x : h.casa.x - 78 - marcas.length * 38, h.casa.y + 8, 36);
    }
  }

  porVelocidade() { return this.todos.filter(naVez).sort((a, b) => rapido(b) - rapido(a) || !!a.atraso - !!b.atraso || b.vel - a.vel); }
  proximasVezes() { return [this.ativo, ...this.fila, ...this.porVelocidade()].filter(naVez); }
  ligarPartes() {
    this.guias.clear();
    if (!this.escolherParte) return;
    const { alvo: e, vista: v } = this;
    Object.keys(PARTES).forEach((p, i) => {
      const b = this.bPartes[i], x = (e.casa.x - v.x) * v.zoom - e.alt * 0.3 * v.zoom, y = (e.casa.y - e.alt * ALTURA_DA_PARTE[p] - v.y) * v.zoom, forte = this.acesa === p;
      if (!b.ligado) return;
      this.guias.lineStyle(forte ? 4 : 2, COR.ouroN, forte ? 1 : 0.6).lineBetween(b.x + 226, b.y - 12, x, y).fillStyle(COR.noite, 1).fillCircle(x, y, forte ? 10 : 7).fillStyle(COR.ouroN, 1).fillCircle(x, y, forte ? 7 : 4);
    });
  }

  update(tempo) {
    this.barras.clear(); this.aneis.clear(); this.sinais.limpar();
    for (const u of this.todos) {
      const some = !u.heroi && (!u.vivo || (this.alvo && this.alvo !== u)); // escolhendo a parte, só o alvo mostra a vida
      u.rotulo.setVisible(!some);
      u.nv?.setVisible(!some);
      u.titulo?.setVisible(!some);
      if (some) { u.icones?.forEach((im) => im.setVisible(false)); continue; }
      iconesPocao(this, u, u.casa.x + 72, u.casa.y + 10, 27, 25, 0);
      barraVida(this.barras, u.casa.x - 55, u.casa.y + 8, 110, 10, u.vida / u.max, u.heroi);
      if (u.heroi) barraMp(this.barras, u.casa.x - 55, u.casa.y + 22, 110, 5, u.mp / u.mpMax);
      if (u.vivo) desenharCargas(this.barras, u.casa.x, u.casa.y + (u.heroi ? 36 : 28), u);
      u.rotulo.setText(`${u.nome} ${u.vida}/${u.max}`);
    }
    for (const h of this.herois) pintarAura(this, h);
    this.extras?.atualizar();
    this.avisos();
    this.mostrarOrdem(this.fim || !this.ativo ? [] : this.proximasVezes());
    this.ligarPartes();
    if (this.aoEscolher) {
      const k = 1 + 0.06 * Math.sin(tempo / 130);
      this.aneis.lineStyle(5, COR.ouroN, 1);
      for (const e of this.alvo ? [this.alvo] : this.vivos(false)) this.aneis.strokeEllipse(e.casa.x, e.casa.y - 8, 150 * k, 44 * k);
    }
    if (this.amigos) {
      const k = 1 + 0.06 * Math.sin(tempo / 130);
      this.aneis.lineStyle(5, 0x57c25a, 1);
      for (const h of this.amigos) this.aneis.strokeEllipse(h.casa.x, h.casa.y - 8, 130 * k, 40 * k);
    }
  }
}

// O que se sabe do monstro: as fraquezas já reveladas (as outras com "?") e o ponto forte.
function fichaDoMonstro(scene, tex) {
  const { fracos, forte } = INIMIGOS[tex], sabe = reveladas(jogo.abates, tex), y = 56;
  const ct = scene.add.container(170, 0).setDepth(6500), g = scene.add.graphics();
  // sem ponto forte (os da Mina), o painel fica só com as fraquezas, no meio
  ct.add([painel(scene, L / 2, y, forte ? 660 : 340, 88), g, texto(scene, forte ? 388 : 548, y, 'Fraquezas', 25)]);
  if (forte) ct.add(texto(scene, 768, y, 'Ponto forte', 25));
  fracos.forEach((f, i) => {
    const x = (forte ? 488 : 648) + i * 64;
    g.fillStyle(COR.noite, 0.75).fillCircle(x, y, 28).lineStyle(2, COR.ouroN, sabe[i] ? 1 : 0.35).strokeCircle(x, y, 28);
    if (sabe[i]) ct.add(icone(scene, iconeDaParte(tex, f), x, y, 46)); else ct.add(texto(scene, x, y, '?', 30, { color: '#9a939f' }));
  });
  if (!forte) return ct;
  g.fillStyle(COR.noite, 0.75).fillCircle(872, y, 28).lineStyle(2, 0xff7d68, 1).strokeCircle(872, y, 28);
  ct.add(icone(scene, forte, 872, y, 46));
  return ct;
}

// Tela de derrota, usada também na luta do chefe. Nada se perde: o grupo acorda na vila.
export function derrota(scene) {
  terminarLuta('derrota');
  // só a luta da história e a da torre se repetem; a foto se lê antes de `perder`, que a apaga. A defesa não: anularia o dano à obra
  const foto = scene.volta?.solta || jogo.luta?.defesa ? null : jogo.luta, mapa = jogo.mapa;
  perder((scene.herois ?? scene.todos.filter((u) => u.heroi)).map((u) => u.cls));
  tocar(scene, 'derrota');
  musicaFinal(scene, 'derrota');
  scene.add.rectangle(L / 2, A / 2, L, A, COR.noite, 0.7).setDepth(20000);
  texto(scene, L / 2, 270, 'Derrota', 92, { titulo: true, color: '#ff8a70' }).setDepth(20001);
  botao(scene, L / 2 + (foto ? 180 : 0), 430, 320, 80, 'Continuar', () => trocarCena(scene, 'Cidade', { cidade: 'vila' }), { principal: !foto, tam: 32, prof: 20001 });
  if (foto) botao(scene, L / 2 - 180, 430, 320, 80, 'Tentar de novo', () => { repetirLuta(foto, mapa); trocarCena(scene, scene.scene.key, scene.reabrir); }, { principal: true, tam: 32, prof: 20001 });
}
