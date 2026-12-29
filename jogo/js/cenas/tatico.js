// Luta dos chefes, em casas, conforme CHEFES (dados.js): o Slime Vermelho ocupa 2x2, marca o chão e chama reforço na metade da vida;
// o Goblin Mago ocupa uma casa, atira de longe, se afasta, deixa fogo no chão e chama batedores.
// O Esqueleto de Duas Mãos ocupa 2x2, gira a espada e investe; o Esqueleto Mago atira fogo azul e tem barreira enquanto os mortos dele estiverem de pé.
// Com `{ defesa: regiao }` é a defesa de um posto (defesa.js): não há chefe; há a obra, as torres do jogador e as ondas.
// O Golem de Ferro ocupa 2x2 e persegue quem leva as brasas (brasas.js); o Orc Xamã atira fogo verde, chama o clã e faz a fogueira que cura os orcs.
// O Golem Glacial ocupa 2x2 e guarda a estrada: sem herói por perto, volta ao posto. Deixa gelo no chão.
import { HEROIS, INIMIGOS, GOLPES, CAMPO, CHEFES, ETAPAS, lugarDaEtapa, textoMestre, mestres, alcanceDe, atributos, rolar, rolarGolpe, ataquesDe, vidaDoChefe, ETAPA_RUINAS, fatorDoChefe, fatorDoNivel } from '../dados.js';
import { jogo, gancho, vencer, condicao, rende, forcaDosMonstros, fotografarLuta, nivelDoHeroi, nivelDoGrupo, emCampo, efeitosDe, magiasEmUso } from '../progresso.js';
import { vencerNaConta } from '../conta.js';
import { L, A, COR } from '../cores.js';
import { texto, fundo, botao, trocarCena, entrar, barraVida, barraMp, espera, tween } from '../interface.js';
import { carregarFolhas } from '../folhas.js';
import { criarHeroi, criarInimigo, posar, pular, ferir, numero, golpear, adagar, projetil, efeito, aDistancia, auraDeItem, dispensar } from '../combate.js';
import { clima, tocar, botaoSom } from '../som.js';
import { COLS, LINHAS, C, OX, OY, chave, casas, dist } from '../grade.js';
import { habilidades, temPocao, atkDe, rapido, passarPocoes, pulsar, iconesPocao, magiasDe, esqueleto, favorPronto, golpeDoFavor, herdar, carregarAuras, pintarAura, doVeneno, erra, interceptar } from '../habilidades.js';
import { comecarLuta, terminarLuta } from '../partidas.js';
import { chicotear, erguerMartelo, martelar, punho, chover, soprar, facada, duplo, agachar, saltar, erguerCajado, atirarFogo, montante, varrida, girar, correr, convocar, fogoDe, socar, pisar, desviar } from '../golpes.js';
import { icone, porIcone } from '../icones.js';
import { derrota } from './turnos.js';
import { controleDeRitmo } from '../ritmo.js';
import { prepararAparo, armarAparo } from '../aparo.js';
import { DANO_RUNICO, RUNICO, golpeRunico, carregarRunico, runicoPronto, usarRunico } from '../runas.js';
import { aplicarRunas, soltarRunico } from '../runico.js';
import { carregar, recarregar, desenharCargas, desenharCusto } from '../cargas.js';
import { torre } from '../torre.js';
import { escolherPortador } from '../brasas.js';
import { defesa, fundoDaDefesa, HEROIS_NA_DEFESA } from '../defesa.js';
import { sorte } from '../sorte.js';

// Quem fica no chão ao cair, com o aro queimado à mostra (no cajado dos magos, no gelo do golem): onde ele fica na pose caída (fração da largura e da altura).
const CAJADO = { 'goblin-mage': [0.2, 0.8], 'orc-shaman': [0.35, 0.8], 'glacial-golem': [0.5, 0.55] };
// O chão queimado de cada fogo: a terra e a luz.
const QUEIMADO = { 'skeleton-mage': [0x05101c, 0x2a8cff], 'orc-shaman': [0x07160a, 0x52d81e], 'glacial-golem': [0x123350, 0x8fd8ff] };

const SEM_APARO = { punho() {}, investida() {}, async fogo() {}, aparou: () => false, async revidar() {} };
const configDe = (chefe) => CHEFES[chefe] ?? ETAPAS[jogo.etapa]?.chefe ?? CHEFES['red-slime'];

export class Tatico extends Phaser.Scene {
  constructor() { super('Tatico'); }

  // o chefe e quem ele pode chamar no meio da luta: as folhas animadas entram antes de todos (folhas.js)
  preload() {
    const { chefe, defesa: regiao } = this.sys.settings.data;
    if (regiao) { carregarFolhas(this, this.carregarDefesa(regiao)); return; }
    const cfg = configDe(chefe);
    carregarFolhas(this, [cfg.tex, cfg.golpes?.chamar?.tex, cfg.reforco?.tex]);
  }

  // `chefe`: o que está fora das etapas, a torre da ponte. `defesa`: a região do posto atacado; `torres`: até duas casas marcadas.
  create({ chefe, defesa: regiao, torres } = {}) {
    this.nada = !!regiao && !this.podeDefender(regiao); // sem ataque não há luta
    if (this.nada) { this.scene.start('Mapa'); return; }
    entrar(this);
    carregarAuras(this, regiao ? emCampo() : undefined);
    Object.assign(this, { obra: null, chefe: null, vigias: [], ondas: [], fila: [] });
    Object.assign(this, { fim: false, ocupado: false, sel: null, moveu: false, alcance: new Map(), alvos: [], marca: null, mira: null, frascos: null, rodada: 0, reforcou: false, levantou: false, marcadas: 0, fogo: null, aceso: null, labaredas: [], aviso: '', passo: null, ameaca: null, armadoFim: null, portador: null, escolha: null });
    const cfg = this.cfg = regiao ? fundoDaDefesa(regiao) : configDe(chefe), etapa = this.etapa = regiao ? cfg.lugar : cfg.torre ? ETAPA_RUINAS - 1 : jogo.etapa;
    this.torre = !!cfg.torre;
    this.reabrir = chefe ? { chefe } : {}; // para o "Tentar de novo"
    const { fundo: arte, tomLuta, zoomLuta: z = 1 } = cfg.fundo ? { fundo: cfg.fundo } : lugarDaEtapa(etapa);
    fundo(this, arte, tomLuta).setOrigin(0.5, 1).setPosition(L / 2, A).setDisplaySize(L * z, A * z);
    comecarLuta(cfg.modo);
    fotografarLuta(null, this.torre, regiao ?? null, torres);
    this.mais = jogo.luta.mais ?? 0; // chefe da Mina na Infestação: ele e os que chama
    clima(this, 'chefe');
    botaoSom(this);
    this.ritmo = controleDeRitmo(this);
    prepararAparo(this);
    const agua = cfg.agua ?? [];
    this.obst = new Set([...cfg.obst, ...agua.flatMap((r) => Array.from({ length: COLS }, (_, c) => [c, r]))].map(([c, r]) => chave(c, r)));
    const g = this.add.graphics().lineStyle(1.5, COR.noite, 0.42);
    for (let r = 0; r < LINHAS; r++) for (let c = 0; c < COLS; c++) {
      if (agua.includes(r)) continue; // o rio é do desenho do fundo
      if (this.obst.has(chave(c, r))) g.fillStyle(COR.noite, 0.4).fillRect(OX + c * C, OY + r * C, C, C);
      g.strokeRect(OX + c * C, OY + r * C, C, C);
    }
    this.marcas = this.add.graphics().setDepth(1);
    this.barras = this.add.graphics().setDepth(5000);
    this.todos = [];
    const campo = emCampo(regiao ? {} : { historia: true, chefe: true }), sobra = [...CAMPO.sobra];
    for (const cls of campo) {
      const [c, r] = regiao ? HEROIS_NA_DEFESA[cls] : CAMPO.herois[cls] ?? sobra.shift(), p = this.pe({ tam: 1 }, c, r);
      const u = criarHeroi(this, cls, p.x, p.y, cls === 'dwarf' ? 88 : 100);
      const nivel = nivelDoHeroi(cls), at = atributos(cls, nivel, jogo.veste[cls]);
      Object.assign(this.por(u, at, c, r, 1, alcanceDe(cls, nivel), HEROIS[cls].mov), condicao(cls), { mpMax: at.mp });
      auraDeItem(this, u, jogo.veste[cls]);
      u.magias = magiasEmUso(cls);
      u.apoios = u.magias.filter((m) => m.em);
      const runas = jogo.veste[cls].arma.runas ?? [];
      Object.assign(u, { runas, runico: golpeRunico(runas), carga: 0, golpeComum: ataquesDe(cls).at(-1) }); // a carga não passa de uma luta para a outra
    }
    if (regiao) this.montarDefesa(regiao, torres);
    else if (this.torre) this.montarTorre(nivelDoGrupo(campo));
    else this.chefe = this.inimigo(cfg.tex, ...cfg.em, cfg.tam, cfg.mov, vidaDoChefe(nivelDoGrupo(campo), cfg.tex));
    if (this.chefe) this.chefe.alc = cfg.alc ?? 1;
    if (CAJADO[this.chefe?.tex]) this.chefe.levanta = true; // não some ao cair: o cajado fica no chão
    this.fagulha = cfg.peito ? this.add.graphics().setBlendMode('ADD') : null; // a brasa dentro dele
    this.selo = this.aura = null;
    if (cfg.barreira) { // corta o dano enquanto houver esqueleto chamado por ele em campo
      Object.defineProperty(this.chefe, 'barreira', { get: () => (this.batedores() ? cfg.barreira : 0) });
      this.aura = this.add.graphics();
      this.selo = icone(this, 'barreira', 0, 0, 40).setDepth(5001);
    }
    this.input.on('pointerdown', (p) => {
      if (this.fim || this.ocupado) return;
      this.tocar(Math.floor((p.x - OX) / C), Math.floor((p.y - OY) / C));
    });
    this.nomeChefe = texto(this, 640, 34, regiao ? '' : this.mais ? `${this.chefe.nome}  Nv ${cfg.nivelBase + this.mais}` : this.chefe.nome, 34, { titulo: true, color: COR.ouro }).setDepth(5001);
    this.nomeMarca = texto(this, 640, 102, '', 25, { color: COR.ouro }).setDepth(5001);
    const m = mestres(jogo.abates);
    if (m) texto(this, 40, 34, `Dano Mestre ${textoMestre(m)}`, 25, { color: COR.ouro }).setOrigin(0, 0.5).setDepth(5001);
    this.bRunico = botao(this, 370, 680, 240, 60, '', () => this.mirarRunico(), { tam: 24 }); // só com três pedras na arma
    this.bFim = botao(this, 1140, 680, 220, 60, 'Fim do turno', () => this.pedirFim(), { tam: 26 });
    this.bDesfazer = botao(this, 120, 600, 180, 60, 'Desfazer', () => this.desfazer(), { tam: 26 });
    this.bMagias = botao(this, 640, 680, 280, 60, 'Magias', () => this.listarMagias(), { tam: 26 });
    // o segundo nível: em coluna, à esquerda do tabuleiro, com o Voltar embaixo
    this.bLista = Array.from({ length: 5 }, (_, i) => {
      const b = botao(this, 120, 680, 220, 60, '', () => this.usarMagia(i), { tam: 22 });
      b.custo = this.add.graphics(); // os losangos de quem gasta mais de uma ação
      b.list[1].x = 20;
      b.add([icone(this, 'corte', -84, 0, 38), b.custo]);
      return b;
    });
    this.bListaVoltar = botao(this, 120, 680, 220, 60, 'Voltar', () => this.largarMira(), { tam: 26 });
    this.bOk = botao(this, 510, 680, 240, 60, 'Confirmar', () => this.confirmar(), { principal: true, tam: 26 });
    this.bVoltar = botao(this, 770, 680, 240, 60, 'Voltar', () => this.largarMira(), { tam: 26 });
    this.bPocoes = botao(this, 900, 680, 200, 60, 'Poções', () => this.mirarPocoes(), { tam: 26 });
    this.botoes();
    this.vivos(true).forEach((h) => pulsar(this, h)); // o que veio de antes pinga na primeira rodada
    if (cfg.portador) this.darBrasas(campo);
    if (this.obra) this.abrirDefesa();
  }
  async abrirDefesa() {
    this.ocupado = true;
    await this.chegarOndas(1);
    this.ocupado = false;
  }
  // A luta só começa com as brasas na mão de alguém: esse herói bate `portador` vezes mais e passa a ser o alvo do chefe.
  async darBrasas(campo) {
    this.ocupado = true;
    const cls = await escolherPortador(this, campo), h = this.todos.find((u) => u.heroi && u.cls === cls);
    h.atk *= this.cfg.portador;
    if (h.atkPerto) h.atkPerto *= this.cfg.portador;
    this.portador = h;
    this.brilho = this.add.graphics().setBlendMode('ADD');
    this.ocupado = false;
  }
  // Quem o chefe prefere, se não foi provocado: o portador das brasas, enquanto estiver de pé.
  preferido(e) { return this.obra ? this.alvoNaDefesa(e) : e === this.chefe && this.portador?.vivo ? this.portador : null; }

  pe(u, c, r) { return { x: OX + (c + u.tam / 2) * C, y: OY + (r + u.tam) * C - 10 }; }
  por(u, at, c, r, tam, alc, mov) {
    Object.assign(u, { pocao: {}, efeitos: u.heroi ? efeitosDe(u.cls) : {}, novos: new Set(), vida: at.vida, max: at.vida, atk: at.atk, atkPerto: at.atkPerto, protecao: at.protecao, c, r, tam, alc, mov, agiu: false });
    this.todos.push(u);
    herdar(u);
    return carregar(u, u.heroi ? nivelDoHeroi(u.cls) : 0); // o nível só conta nas cargas do herói
  }
  inimigo(tex, c, r, tam, mov, vida = INIMIGOS[tex].vida, nivel = null) { // `nivel`: o fator da defesa; sem ele, o da Infestação
    const p = this.pe({ tam }, c, r), forca = forcaDosMonstros(), alt = tam === 2 ? INIMIGOS[tex].alt : INIMIGOS[tex].corpo ? INIMIGOS[tex].alt * 0.8 : Math.round(58 * INIMIGOS[tex].alt / INIMIGOS['green-slime'].alt); // o slime de uma casa: na proporção do Verde
    const k = nivel ?? (!this.mais ? 1 : tex === this.cfg.tex ? fatorDoChefe(tex, this.mais) : fatorDoNivel(tex, null, this.mais));
    return this.por(criarInimigo(this, tex, p.x, p.y, alt), { ...INIMIGOS[tex], vida: Math.round(vida * k * forca.vida), atk: (INIMIGOS[tex].atkEm?.[jogo.dificuldade] ?? INIMIGOS[tex].atk) * k * forca.atk }, c, r, tam, 1, mov);
  }
  vivos(heroi) { return this.todos.filter((u) => u.vivo && u.heroi === heroi && !u.aliado); } // `aliado`: a obra do posto não é alvo nem age
  em(c, r) { return this.todos.find((u) => u.vivo && casas(u).some(([x, y]) => x === c && y === r)); }
  cabe(u, c, r) {
    return casas(u, c, r).every(([x, y]) => {
      if (x < 0 || y < 0 || x >= COLS || y >= LINHAS || this.obst.has(chave(x, y))) return false;
      const o = this.em(x, y);
      return !o || o === u;
    });
  }

  // Casas alcançáveis (busca em largura), com o caminho de volta em `pai`.
  // Com fogo no chão, o herói dá a volta sempre que os passos dele bastam; só atravessa se não houver outro caminho.
  alcancar(u, mov = u.mov + 2 * rapido(u)) { // poção de rapidez: +2 casas
    if (!u.heroi || !this.fogo) return this.buscar(u, mov);
    return new Map([...this.buscar(u, mov), ...this.buscar(u, mov, this.fogo.area)]);
  }
  buscar(u, mov, desvia) {
    const inicio = { c: u.c, r: u.r, d: 0, pai: null }, mapa = new Map([[chave(u.c, u.r), inicio]]), fila = [inicio];
    for (let n = fila.shift(); n; n = fila.shift()) {
      if (n.d >= mov || (n.pai && desvia?.has(chave(n.c, n.r)))) continue;
      for (const [dc, dr] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const c = n.c + dc, r = n.r + dr;
        if (mapa.has(chave(c, r)) || !this.cabe(u, c, r)) continue;
        const m = { c, r, d: n.d + 1, pai: n };
        mapa.set(chave(c, r), m); fila.push(m);
      }
    }
    return mapa;
  }
  noAlcance(u) { return this.vivos(!u.heroi).filter((o) => dist(u, o) <= u.alc); }

  // ---- jogador ----
  tocar(c, r) {
    const u = this.em(c, r), sel = this.sel;
    if (this.mira) { this.tocarMira(c, r, u); return; }
    if (this.verAmeaca(u)) return;
    if (sel) {
      if (u && this.alvos.includes(u)) { this.atacar(sel, u); return; }
      if (!u && this.alcance.has(chave(c, r))) { this.mover(sel, c, r); return; }
      if (u === sel) { if (this.moveu) this.gastar(sel); else this.soltar(); return; }
      if (this.moveu) { // já andou: só resta atacar ou tocar em si para encerrar
        if (!(u?.heroi && !u.agiu && this.semAcao(sel))) return;
        this.gastar(sel); // sem o que fazer, tocar em outro herói encerra a vez dele e já escolhe o outro
      }
    }
    if (u?.heroi && !u.agiu) { this.sel = u; this.moveu = false; this.alcance = this.alcancar(u); this.alvos = this.noAlcance(u); } else this.soltar();
  }
  soltar() { this.fecharPocoes(); this.sel = null; this.moveu = false; this.passo = null; this.mira = null; this.alcance = new Map(); this.alvos = []; }

  // Sem alvo, habilidade, apoio nem poção para o herói selecionado.
  semAcao(u) { return !this.alvos.length && !(u.runico && runicoPronto(u.carga)) && !u.magias.some((m) => !m.em && this.podeHab(u, m)) && !u.apoios.some((a) => this.podeApoio(u, a)) && !temPocao(); }

  // Tocar num monstro que não é alvo mostra até onde ele chega; o toque seguinte limpa. Não gasta nada.
  // Devolve true quando o toque era só para isso.
  verAmeaca(u) {
    const antes = this.ameaca?.de;
    this.ameaca = null;
    if (!u || u.heroi || u.estrutura || this.alvos.includes(u)) return false;
    if (u !== antes) this.ameaca = { de: u, casas: this.alcanceDoMonstro(u) };
    return true;
  }
  // Casas que o monstro alcança andando e batendo, uma [c, r] por casa.
  alcanceDoMonstro(e) {
    const out = new Map();
    for (const n of this.alcancar(e).values()) for (const [x, y] of casas(e, n.c, n.r)) for (let i = -e.alc; i <= e.alc; i++) {
      const sobra = e.alc - Math.abs(i);
      for (let j = -sobra; j <= sobra; j++) {
        const c = x + i, r = y + j;
        if (c >= 0 && r >= 0 && c < COLS && r < LINHAS && !this.obst.has(chave(c, r))) out.set(chave(c, r), [c, r]);
      }
    }
    return [...out.values()];
  }
  // Volta o herói que andou e ainda não agiu para a casa de origem.
  desfazer() {
    const u = this.sel, de = this.passo;
    if (this.fim || this.ocupado || this.mira || !u || !de) return;
    u.c = de.c; u.r = de.r;
    const p = this.pe(u, u.c, u.r);
    u.spr.setPosition(p.x, p.y).setDepth(p.y).setFlipX(de.flip);
    this.passo = this.ameaca = null; this.moveu = false;
    this.alcance = this.alcancar(u); this.alvos = this.noAlcance(u);
  }
  // Com herói vivo sem agir, o primeiro toque só pergunta, por 3 s; o segundo encerra.
  pedirFim() {
    if (this.fim || this.ocupado) return;
    const feito = this.moveu && this.semAcao(this.sel) ? this.sel : null; // quem já andou e não tem o que fazer não é pendência
    if (this.armadoFim === null && this.vivos(true).some((h) => !h.agiu && h !== feito)) {
      this.armadoFim = this.time.now; // o prazo conta no relógio real da cena (update), sem a aceleração da luta
      this.rotularFim('Encerrar mesmo assim?');
      return;
    }
    this.vezDosInimigos();
  }
  rotularFim(s) {
    const t = this.bFim.rotular(s).list[1];
    t.setScale(Math.min(1, (220 - 20) / t.width)); // a pergunta é mais larga que o botão
  }
  desarmarFim() {
    if (this.armadoFim === null) return;
    this.armadoFim = null;
    this.rotularFim('Fim do turno');
  }

  // Mostra só os botões que valem agora.
  botoes() {
    const u = this.ocupado || this.fim ? null : this.sel, area = !!u && !!this.mira?.area;
    const lista = !!u && !!this.mira?.magias, magias = lista ? magiasDe(u) : [];
    this.bMagias.setVisible(!!u && !this.mira);
    const r = !this.mira && u?.runico;
    this.bRunico.setVisible(!!r);
    if (r) {
      const pronto = runicoPronto(u.carga), rotulo = `${r.nome} ${u.carga}/${RUNICO.carga}`;
      if (this.bRunico.list[1].text !== rotulo) this.bRunico.rotular(rotulo); // só na troca: isto roda a cada quadro
      if (this.bRunico.pronto !== pronto) { this.bRunico.pronto = pronto; this.bRunico.marcar(pronto); }
      this.bRunico.ligar(pronto);
    }
    this.bListaVoltar.setVisible(lista);
    this.bLista.forEach((b, i) => {
      const m = magias[i];
      b.setVisible(!!m);
      if (!m) return;
      const [, t, im] = b.list, rotulo = `${m.nome} ${m.custo} MP`;
      b.y = 680 - (magias.length - i) * 84;
      if (t.text !== rotulo) { // só na troca: isto roda a cada quadro
        t.setScale(1).setText(rotulo).setScale(Math.min(1, 160 / t.width));
        porIcone(im, m.icone, -84, im.y, 38);
        desenharCusto(b.custo.clear(), 70, 22, m.acoes);
      }
      b.ligar(this.podeMagia(u, m));
    });
    this.bPocoes.setVisible(!!u && !this.mira);
    this.bDesfazer.setVisible(!!u && !this.mira && !!this.passo);
    this.bOk.setVisible(area);
    this.bVoltar.setVisible(!!u && !!this.mira && !lista).x = area ? 770 : this.frascos?.voltar ?? 640;
    if (u && !this.mira) this.bPocoes.ligar(temPocao());
    if (area) this.bOk.ligar(this.miraVale());
  }
  async mover(u, c, r) {
    this.ocupado = true;
    const mapa = this.alcance, de = { c: u.c, r: u.r, flip: u.spr.flipX };
    this.alcance = new Map(); this.alvos = [];
    const queimou = await this.andar(u, mapa, c, r);
    this.ocupado = false; this.moveu = true;
    this.passo = queimou ? null : de; // quem se queimou no caminho não desfaz
    if (!u.vivo) { // caiu no fogo do caminho
      this.soltar();
      if (!this.acabou() && this.vivos(true).every((h) => h.agiu)) this.vezDosInimigos();
      return;
    }
    this.alvos = this.noAlcance(u);
    // sem o que fazer, a vez só fica aberta para poder desfazer o passo
    if (!this.passo && this.semAcao(u)) this.gastar(u);
  }
  async atacar(u, alvo) {
    this.ocupado = true; this.alcance = new Map(); this.alvos = [];
    const dx = alvo.spr.x - u.spr.x, dy = alvo.spr.y - u.spr.y;
    if (dx) u.spr.setFlipX(dx < 0);
    const lista = ataquesDe(u.cls), encostado = dist(u, alvo) === 1, avanco = { dx: dx * 0.35, dy: dy * 0.35 };
    const golpe = lista.find((g) => !!g.perto === encostado) ?? lista[0];
    this.adaga = !!golpe.perto; // só a flecha derruba o arqueiro da torre
    if (u.runico) u.carga = carregarRunico(u.carga);
    const acertar = (a) => {
      const { dano, critico } = rolarGolpe(atkDe(u, golpe), golpe);
      // o golpe secundário alcança os monstros encostados no alvo
      const perto = () => this.vivos(false).filter((o) => o !== a && casas(o).some(([x, y]) => casas(a).some(([i, j]) => Math.abs(x - i) <= 1 && Math.abs(y - j) <= 1)));
      const r = !golpe.perto && u.runas.length ? aplicarRunas(this, u, a, dano, perto(), { bater: (o, d) => ferir(this, o, d), atrasar: (o) => this.atrasar(o) }) : null;
      return Promise.all([...(r?.feitos ?? []), ferir(this, a, (dano + (r?.bonus ?? 0)) * rende(a.tex, HEROIS[u.cls].tipo), critico)]);
    };
    if (golpe.perto) await adagar(this, u, alvo, acertar, avanco);
    else await golpear(this, u, [alvo], acertar, aDistancia(u.cls) ? null : avanco);
    this.ocupado = false;
    if (!this.acabou()) this.usar(u);
  }
  atrasar(e) { e.atrasado = true; } // age por último na vez dos inimigos
  // Golpe rúnico: os de um alvo só esperam o toque num monstro, a qualquer distância; os outros saem na hora.
  mirarRunico() {
    const u = this.sel;
    if (this.ocupado || this.fim || !u?.runico || !runicoPronto(u.carga)) return;
    if (DANO_RUNICO[u.runico.id].em !== 'um') { this.runico(u, null); return; }
    this.alcance = new Map(); this.alvos = this.vivos(false);
    this.mira = { runico: true };
  }
  async runico(u, alvo) {
    this.ocupado = true; this.mira = null; this.alcance = new Map(); this.alvos = [];
    u.carga = usarRunico();
    await soltarRunico(this, u, alvo, { vivos: () => this.vivos(false), herois: () => this.vivos(true), bater: (o, d) => ferir(this, o, d), atrasar: (o) => this.atrasar(o) });
    this.ocupado = false;
    if (!this.acabou()) this.usar(u);
  }
  // Cada ação gasta as suas cargas (acoesDe). Com carga sobrando, o herói continua escolhido e ainda pode andar, se não andou.
  usar(u, acoes = 1) {
    u.cargas -= acoes;
    this.adaga = false;
    if (u.cargas <= 0 || !u.vivo) { this.gastar(u); return; }
    this.passo = null; // quem agiu não desfaz mais o passo
    this.alcance = this.moveu ? new Map() : this.alcancar(u); this.alvos = this.noAlcance(u);
    if (this.moveu && this.semAcao(u)) this.gastar(u);
  }
  // Encerra a vez do herói; a carga que sobrou se perde.
  async gastar(u) {
    u.agiu = true; u.cargas = 0; u.spr.setTint(0x8a8a9a);
    passarPocoes(u);
    this.soltar();
    if (u.favor) { // sem o favor nada espera, e a vez passa na hora
      this.ocupado = true;
      await this.favorAgir(u);
      this.ocupado = false;
      if (this.acabou()) return;
      if (this.sel) { this.alvos = this.noAlcance(this.sel); if (!this.moveu) this.alcance = this.alcancar(this.sel); } // quem já foi escolhido no meio-tempo
    }
    if (this.vivos(true).every((h) => h.agiu)) this.vezDosInimigos();
  }

  // Último favor: o esqueleto não ocupa casa. Surge ao lado do monstro mais perto do Necromante, até 4 casas, bate e some.
  // Sem ninguém no alcance, o golpe não é gasto.
  async favorAgir(u) {
    if (favorPronto(u)) await this.favorGolpe(u);
  }
  async favorGolpe(u) {
    const alvo = this.vivos(false).filter((e) => dist(u, e) <= 4).sort((a, b) => dist(u, a) - dist(u, b))[0];
    if (!alvo) return;
    const spr = esqueleto(this, alvo.spr.x - 70, alvo.spr.y + 2, 80);
    this.adaga = true; // corte de perto: não derruba o arqueiro da torre
    await golpeDoFavor(this, u, spr, alvo, (dano) => ferir(this, alvo, dano));
    this.adaga = false;
    if (spr.scene) spr.destroy();
  }
  async andar(u, mapa, c, r) {
    const passos = [];
    for (let n = mapa.get(chave(c, r)); n?.pai; n = n.pai) passos.unshift(n);
    if (!passos.length) return;
    if (!u.heroi) { // o monstro pula direto até a casa; o goblin, mais rasteiro
      const p = this.pe(u, c, r);
      u.c = c; u.r = r;
      await pular(this, u, p.x, p.y, u.tam === 2 ? 120 : INIMIGOS[u.tex].corpo ? 30 : 60);
      return;
    }
    u.spr.play(`${u.cls}-walk`);
    let queimou = false;
    for (const n of passos) {
      const p = this.pe(u, n.c, n.r);
      if (p.x !== u.spr.x) u.spr.setFlipX(p.x < u.spr.x);
      u.c = n.c; u.r = n.r;
      u.spr.setDepth(p.y);
      await tween(this, { targets: u.spr, x: p.x, y: p.y, duration: 160 });
      // atravessar o fogo fere uma vez por caminhada; quem para nele se queima no fim do turno (queimar)
      if (!queimou && n !== passos.at(-1) && this.fogo?.area.has(chave(n.c, n.r))) {
        queimou = true;
        const dor = this.arder(u);
        if (!u.vivo) { await dor; return queimou; }
      }
    }
    u.spr.play(`${u.cls}-idle`);
    return queimou;
  }

  // ---- inimigos ----
  async vezDosInimigos() {
    this.soltar();
    this.desarmarFim();
    const parados = this.vivos(true).filter((h) => !h.agiu);
    parados.forEach(passarPocoes); // quem não agiu também gastou a vez
    this.ocupado = true; this.bFim.ligar(false);
    for (const h of parados.filter((x) => x.favor)) { await this.favorAgir(h); if (this.acabou()) return; }
    this.rodada += 1;
    this.aviso = '';
    await espera(this, 300);
    if (this.fogo) { await this.queimar(); if (this.acabou()) return; }
    if (this.torre) { await this.arderTorre(); if (this.acabou()) return; }
    for (const e of this.vivos(false).filter((x) => x.veneno)) await ferir(this, e, doVeneno(e)); // antes de qualquer golpe deles
    if (this.acabou()) return;
    if (this.marca) { await this.golpeAnunciado(() => this.cuspir()); if (this.acabou()) return; }
    if (this.obra) { await this.atirarVigias(); if (this.acabou()) return; }
    const ordem = this.vivos(false).sort((a, b) => !!a.atrasado - !!b.atrasado);
    for (const e of ordem) {
      e.atrasado = false;
      if (!e.vivo || e.estrutura) continue; // a torre atira à parte, e a barricada não age
      const provocou = this.provocador(e), alvo = provocou ?? this.preferido(e) ?? this.vivos(true).sort((a, b) => dist(e, a) - dist(e, b))[0];
      // quem guarda um posto não sai atrás de quem está longe: volta para onde começou
      const volta = e === this.chefe && this.cfg.guarda && !provocou && !this.vivos(true).some((h) => dist(e, h) <= this.cfg.guarda);
      const mapa = this.alcancar(e), deLonge = e.alc > 1, foge = e === this.chefe && this.cfg.foge && this.vivos(true).some((h) => dist(e, h) === 1);
      const nota = (n) => {
        if (volta) return -Math.abs(n.c - this.cfg.em[0]) - Math.abs(n.r - this.cfg.em[1]);
        const d = dist(e, alvo, n.c, n.r), chega = d <= e.alc ? 1000 : 0;
        // quem atira de longe fica onde está se já alcança; encostado, procura a casa mais longe de todos
        if (foge) return chega + Math.min(...this.vivos(true).map((h) => dist(e, h, n.c, n.r))) * 20 - n.d * 0.1;
        return chega - (deLonge && chega ? 0 : d * 10) - n.d * 0.1;
      };
      const melhor = [...mapa.values()].reduce((a, b) => (nota(b) > nota(a) ? b : a));
      await this.andar(e, mapa, melhor.c, melhor.r);
      if (e === this.chefe) e.cargas -= this.reservadas();
      while (e.vivo && e.cargas > 0) {
        const perto = this.noAlcance(e).sort((a, b) => a.vida - b.vida);
        if (this.obra && dist(e, this.obra) <= e.alc) perto.push(this.obra); // por último: herói encostado vem antes
        const quem = this.provocador(e), brasas = this.preferido(e), vitima = [quem, brasas].find((h) => perto.includes(h)) ?? perto[0]; // sem chegar em quem provocou, bate em quem alcançar
        if (!vitima) break;
        e.cargas -= 1;
        await this.bater(e, vitima);
        if (this.acabou()) return;
        await espera(this, 120);
      }
    }
    if (this.torre) { await this.golpeAnunciado(() => this.tiroDaTorre()); if (this.acabou()) return; }
    if (this.vaiReforcar()) await this.reforcar();
    if (this.chefe?.vivo && this.rodada % 2 && !this.caido) await this.marcar(); // sem o arqueiro, a torre não anuncia
    if (this.torre) this.passarTorre();
    this.passarEfeitos();
    if (this.obra) await this.chegarOndas(this.rodada + 1);
    this.todos.forEach(recarregar);
    this.vivos(true).forEach((h) => { h.agiu = false; h.spr.clearTint(); pulsar(this, h); });
    this.ocupado = false; this.bFim.ligar(true);
  }
  // Na Fumaça, o golpe inteiro do chefe erra ou acerta (combate.js, `esquiva`); o fogo que fica no chão não é golpe.
  async golpeAnunciado(golpe) {
    this.esquiva = erra(this.chefe);
    await golpe();
    this.esquiva = false;
  }
  vaiReforcar() { const { reforco } = this.cfg; return !!reforco && !this.reforcou && this.chefe.vivo && this.chefe.vida <= this.chefe.max * reforco.com; }
  // Cargas do chefe que não viram pancada nesta vez: anunciar o próximo golpe gasta uma, e chamar reforço, outra.
  reservadas() { return (this.rodada % 2) + this.vaiReforcar(); }
  // Golpe de monstro num herói (ou na obra): com Guardar, quem leva é o Paladino.
  golpeDoMonstro(mirado, dano) {
    const [h, k] = interceptar(this, mirado);
    return ferir(this, h, dano * k);
  }
  // Golpe de um alvo só: dá para aparar (aparo.js).
  async bater(e, alvo) {
    if (this.obra && INIMIGOS[e.tex].golpes.includes('salto')) return this.baterSaltando(e, alvo);
    if (this.obra && INIMIGOS[e.tex].golpes.includes('martelo')) return this.baterMartelando(e, alvo);
    if (this.obra && INIMIGOS[e.tex].golpes.includes('montante')) return this.baterDeMontante(e, alvo);
    const { basico } = this.cfg, errou = erra(e), aparo = errou || alvo === this.obra ? SEM_APARO : armarAparo(this, e, alvo); // o que vai errar não se apara, e a obra não apara
    const longe = alvo === this.obra && 90;
    // o Esqueleto na defesa bate com a Espadada da luta por turnos
    const comEspada = this.obra && INIMIGOS[e.tex].golpes.includes('espadada') ? GOLPES.espadada.mult : 1;
    const acertar = async (h) => {
      if (errou) { if (h !== this.obra) await desviar(this, h); }
      else if (!aparo.aparou()) await this.golpeDoMonstro(h, rolar(e.atk, e === this.chefe ? basico?.mult : comEspada));
    };
    const { corpo } = INIMIGOS[e.tex];
    if (e !== this.chefe) {
      aparo.investida(corpo ? 'facada' : 'chicote');
      await (corpo ? facada(this, e, alvo, acertar, longe || 56) : chicotear(this, e, alvo, acertar, 18));
    } else if (basico) { // o Mago atira sem sair do lugar, e volta a erguer o cajado se já tinha marcado
      const segura = e.base;
      await aparo.fogo();
      await atirarFogo(this, e, [{ x: alvo.spr.x, y: alvo.spr.y - alvo.alt / 2 }], 0.9);
      e.base = segura; posar(e);
      await acertar(alvo);
    } else if (corpo) { // o de duas mãos chega e desce a espada (o golem, o punho), e volta a erguê-la se já tinha marcado
      const segura = e.base, golem = INIMIGOS[e.tex].macico;
      aparo.investida(golem ? 'soco' : 'montante');
      await (golem ? socar(this, e, alvo, acertar) : montante(this, e, alvo, acertar, 104));
      e.base = segura; posar(e);
    } else {
      await erguerMartelo(this, e);
      aparo.punho();
      await martelar(this, e, alvo, acertar);
    }
    await aparo.revidar();
  }
  // O Saltador na defesa, com os golpes dele da luta por turnos: o corte duplo, ou agacha numa vez e salta na outra.
  async baterSaltando(e, alvo) {
    const pulo = e.agachado || sorte() < 0.45;
    if (pulo && !e.agachado) { e.agachado = true; e.cargas = 0; await agachar(this, e); return; } // agachar toma o resto da vez: o salto é da próxima
    e.agachado = false;
    const errou = erra(e), aparo = errou || alvo === this.obra ? SEM_APARO : armarAparo(this, e, alvo);
    const { mult } = GOLPES[pulo ? 'salto' : 'duplo'];
    const acertar = async (h) => {
      if (errou) { if (h !== this.obra) await desviar(this, h); }
      else if (!aparo.aparou()) await this.golpeDoMonstro(h, rolar(e.atk, mult));
    };
    aparo.investida(pulo ? 'salto' : 'duplo');
    await (pulo ? saltar(this, e, alvo, acertar) : duplo(this, e, alvo, acertar, alvo === this.obra ? 90 : undefined));
    await aparo.revidar();
  }
  // O Slime Azul e o Glacial na defesa, com o martelo da luta por turnos: uma vez ergue, na outra bate.
  async baterMartelando(e, alvo) {
    if (!e.arma) { e.cargas = 0; await erguerMartelo(this, e); return; } // erguer toma o resto da vez
    const errou = erra(e), aparo = errou || alvo === this.obra ? SEM_APARO : armarAparo(this, e, alvo);
    const acertar = async (h) => {
      if (errou) { if (h !== this.obra) await desviar(this, h); }
      else if (!aparo.aparou()) await this.golpeDoMonstro(h, rolar(e.atk, GOLPES.martelo.mult));
    };
    aparo.punho();
    await martelar(this, e, alvo, acertar);
    await aparo.revidar();
  }
  // O Guarda do Templo e o Guarda Sangrento na defesa, com os golpes da luta por turnos: a Varrida, que pega um segundo herói ao alcance,
  // ou o Montante, que numa vez ergue e na outra bate.
  async baterDeMontante(e, alvo) {
    const cai = !!e.arma;
    if (!cai && sorte() < 0.5) { e.cargas = 0; await erguerMartelo(this, e); return; } // erguer toma o resto da vez
    const errou = erra(e), aparo = errou || alvo === this.obra ? SEM_APARO : armarAparo(this, e, alvo);
    const nome = cai ? 'montante' : 'varrida', outro = cai ? null : this.noAlcance(e).find((h) => h !== alvo) ?? null;
    const acertar = async (h) => {
      if (errou) { if (h !== this.obra) await desviar(this, h); }
      else if (!aparo.aparou()) await this.golpeDoMonstro(h, rolar(e.atk, GOLPES[nome].mult));
    };
    aparo.investida(nome);
    await (cai ? montante(this, e, alvo, acertar) : varrida(this, e, alvo, outro, acertar));
    await aparo.revidar();
  }
  // Anuncia o próximo golpe: marca a área, que só acerta no turno seguinte, para dar tempo de sair. Chamar batedores age na hora.
  marcar() {
    if (this.torre) return this.marcarTorre();
    const h = this.provocador(this.chefe) ?? this.preferido(this.chefe) ?? Phaser.Utils.Array.GetRandom(this.vivos(true));
    const { marcas, golpes } = this.cfg, area = new Set(), por = (c, r) => { if (c >= 0 && r >= 0 && c < COLS && r < LINHAS) area.add(chave(c, r)); };
    let tipo = marcas[this.marcadas++ % marcas.length], passo = null;
    if (tipo === 'chamar') {
      if (this.batedores() < golpes.chamar.vivos) return this.chamar();
      tipo = marcas[this.marcadas++ % marcas.length]; // já há o bastante em campo: passa para o golpe seguinte
    }
    if (['fogo', 'bola', 'fogueira'].includes(tipo)) for (let i = -golpes[tipo].raio; i <= golpes[tipo].raio; i++) for (let j = -golpes[tipo].raio; j <= golpes[tipo].raio; j++) por(h.c + i, h.r + j);
    if (tipo === 'parede') { // a linha ou a coluna do alvo, a que pegar mais gente
      const naLinha = this.vivos(true).filter((u) => u.r === h.r).length, naColuna = this.vivos(true).filter((u) => u.c === h.c).length;
      if (naLinha > naColuna || (naLinha === naColuna && Math.random() < 0.5)) for (let c = 0; c < COLS; c++) por(c, h.r); else for (let r = 0; r < LINHAS; r++) por(h.c, r);
    }
    if (tipo === 'giro') for (let c = 0; c < COLS; c++) for (let r = 0; r < LINHAS; r++) { const d = dist({ c, r, tam: 1 }, this.chefe); if (d && d <= golpes.giro.raio) por(c, r); }
    if (tipo === 'cruz') { for (let c = 0; c < COLS; c++) por(c, h.r); for (let r = 0; r < LINHAS; r++) por(h.c, r); }
    if (tipo === 'punho' || tipo === 'investida') { // da borda do chefe até o fim do campo, na direção do herói
      const b = this.chefe, dc = h.c - b.c - 0.5, dr = h.r - b.r - 0.5;
      passo = Math.abs(dc) >= Math.abs(dr) ? [Math.sign(dc), 0] : [0, Math.sign(dr)];
      for (let n = 1; n < COLS; n++) for (const [c, r] of casas(b)) if (!casas(b).some(([x, y]) => x === c + passo[0] * n && y === r + passo[1] * n)) por(c + passo[0] * n, r + passo[1] * n);
    }
    if (tipo === 'chuva') {
      for (const u of this.vivos(true)) por(u.c, u.r);
      for (let i = 0; i < golpes.chuva.soltas; i++) por(Math.floor(Math.random() * COLS), Math.floor(Math.random() * LINHAS));
    }
    this.marca = { tipo, area, passo, c: h.c, r: h.r };
    if (this.cfg.basico) erguerCajado(this, this.chefe);
    else if (INIMIGOS[this.chefe.tex].corpo) { this.chefe.base = 'armar'; posar(this.chefe); }
  }
  naMarca(c, r) { const k = chave(c, r); return !!(this.marca?.area.has(k) || this.fogo?.area.has(k)); }
  centroDe(c, r) { return { x: OX + (c + 0.5) * C, y: OY + (r + 0.5) * C }; }
  async cuspir() {
    if (this.torre) return this.soltarTorre();
    const { tipo, area, passo } = this.marca, centro = (c, r) => this.centroDe(c, r), p = centro(this.marca.c, this.marca.r), s = this.chefe.spr, golpe = this.cfg.golpes[tipo];
    if (this.chefe.vivo) {
      const pedra = INIMIGOS[this.chefe.tex].macico;
      if (tipo !== 'giro' && tipo !== 'investida') tocar(this, pedra ? 'marreta' : 'fogo', 0.8);
      const casasDela = [...area].map((k) => k.split(',').map(Number));
      if (tipo === 'fogo') {
        await soprar(this, this.chefe, p.x, () => projetil(this, 'bola-de-fogo', s.x, s.y - this.chefe.alt * 0.6, p.x, p.y, 1.6));
        efeito(this, 'mage', p.x, p.y, 1.9);
      } else if (tipo === 'bola') {
        await atirarFogo(this, this.chefe, [p], 1.9);
      } else if (tipo === 'parede' || tipo === 'cruz') {
        if (pedra) await pisar(this, this.chefe); // o golem não atira: racha o chão
        else await atirarFogo(this, this.chefe, casasDela.map(([c, r]) => centro(c, r)), 0.8);
        this.fogo = { area, turnos: golpe.turnos };
      } else if (tipo === 'fogueira') {
        await atirarFogo(this, this.chefe, [p], 2.1);
        this.fogo = { area, turnos: golpe.turnos, cura: golpe.cura };
      } else if (tipo === 'giro') {
        await (pedra ? pisar : girar)(this, this.chefe);
      } else if (tipo === 'investida') {
        this.chefe.base = null;
      } else if (tipo === 'punho') {
        const de = { x: s.x, y: s.y - this.chefe.alt * 0.45 }, longe = (k) => k[0] * passo[0] + k[1] * passo[1], fim = centro(...casasDela.sort((a, b) => longe(b) - longe(a))[0] ?? [this.chefe.c, this.chefe.r]);
        await punho(this, this.chefe, de, passo[0] ? { x: fim.x, y: de.y } : { x: de.x, y: fim.y });
      } else {
        await chover(this, this.chefe, casasDela.map(([c, r]) => centro(c, r)));
      }
      tocar(this, pedra || tipo === 'giro' || tipo === 'investida' ? 'marreta' : 'explosao', 0.9);
      this.cameras.main.shake(180, 0.006);
      const pegos = this.vivos(true).filter((h) => area.has(chave(h.c, h.r)));
      this.marca = null;
      await Promise.all([espera(this, 350), ...pegos.map((h) => ferir(this, h, rolar(this.chefe.atk, golpe.mult)))]);
      if (tipo === 'investida') await this.investir(passo); // depois do dano: a casa de quem caiu já está livre
    }
    this.marca = null;
  }
  arder(h) {
    const { golpes } = this.cfg;
    tocar(this, fogoDe(this.chefe.tex).som ?? 'fogo', 0.6);
    efeito(this, fogoDe(this.chefe.tex).estouro, h.spr.x, h.spr.y - h.alt / 2, 0.8);
    return ferir(this, h, rolar(this.chefe.atk, (golpes.parede ?? golpes.cruz ?? golpes.fogueira).resto));
  }
  // A investida termina na última casa da faixa em que ele cabe sem ficar em cima de ninguém.
  async investir([dc, dr]) {
    const b = this.chefe;
    let fim = null;
    for (let n = 1; n < COLS; n++) if (this.cabe(b, b.c + dc * n, b.r + dr * n)) fim = [b.c + dc * n, b.r + dr * n];
    if (!fim) { posar(b); return; }
    const p = this.pe(b, ...fim);
    [b.c, b.r] = fim;
    await correr(this, b, p.x, p.y);
  }
  // O fogo da parede fere quem terminou o turno nele, e apaga depois de `turnos` vezes. A fogueira do clã ainda cura os orcs parados nela.
  async queimar() {
    const { area, cura } = this.fogo, pegos = this.vivos(true).filter((h) => area.has(chave(h.c, h.r)));
    if (cura) this.vivos(false).filter((o) => casas(o).some(([c, r]) => area.has(chave(c, r)))).forEach((o) => this.sarar(o, cura));
    await Promise.all(pegos.map((h) => this.arder(h)));
    if ((this.fogo.turnos -= 1) <= 0) this.fogo = null;
  }
  // `fracao` da vida máxima de volta, sem passar dela.
  sarar(o, fracao) {
    const ganho = Math.min(o.max - o.vida, Math.round(o.max * fracao));
    if (ganho <= 0) return;
    o.vida += ganho;
    numero(this, o.spr.x, o.spr.y - o.alt - 10, ganho, false, false, '#8ee07a');
  }
  // Um slime ou goblin que entra pela borda, na casa (c, r).
  async entrar(tex, c, r, mov) {
    const u = this.inimigo(tex, c, r, 1, mov), { x, y } = u.spr;
    u.spr.setPosition(x + (c < COLS / 2 ? -260 : 260), y);
    await pular(this, u, x, y, 80);
  }
  batedores() { return this.vivos(false).filter((u) => u.tex === this.cfg.golpes.chamar.tex).length; }
  async chamar() {
    const { tex, vivos, em, nome } = this.cfg.golpes.chamar;
    this.aviso = nome;
    await (this.cfg.basico ? erguerCajado : convocar)(this, this.chefe);
    let falta = vivos - this.batedores();
    for (const [c, r] of em) if (falta > 0 && !this.em(c, r)) { falta -= 1; await this.entrar(tex, c, r, 3); }
    this.chefe.base = null; posar(this.chefe);
  }
  async reforcar() {
    this.reforcou = true;
    const { tex, em, quantos = em.length } = this.cfg.reforco;
    let falta = quantos;
    for (const [c, r] of em) if (falta > 0 && !this.em(c, r)) { falta -= 1; await this.entrar(tex, c, r, 3); }
  }

  // Vence ao derrubar o chefe; os que sobrarem somem com ele.
  acabou() {
    if (this.fim) return true;
    if (this.obra) return this.acabouDefesa();
    if (!this.chefe.vivo) {
      this.fim = true; this.soltar(); this.marca = this.fogo = null;
      this.todos.forEach(dispensar); this.aviso = ''; this.bFim.setVisible(false);
      const derrotados = this.todos.filter((u) => !u.heroi && !u.vivo).map((u) => u.tex); // os que sobraram somem, sem dar moedas
      this.vivos(false).filter((e) => !e.estrutura).forEach((e) => { e.vivo = false; e.respiro?.remove(); this.tweens.add({ targets: e.spr, alpha: 0, duration: 400 }); });
      terminarLuta('vitoria');
      const cajado = CAJADO[this.chefe.tex];
      if (cajado) this.queimarAro(...cajado);
      // a torre paga só o prêmio dela, sem moedas pelos defensores
      const herois = this.todos.filter((u) => u.heroi), mostrar = (ganho) => this.time.delayedCall(cajado ? 2200 : 900, () => trocarCena(this, 'Resultado', { ganho, lugar: this.etapa }));
      if (gancho.conta) { // o servidor paga: só conta quantos o chefe chamou e caíram
        const { cfg } = this, teto = this.torre ? 0 : cfg.reforco ? cfg.reforco.quantos ?? cfg.reforco.em.length : cfg.golpes.chamar ? 8 : 0;
        vencerNaConta({ herois, ...(teto && { invocados: Math.max(0, Math.min(teto, derrotados.length - 1)) }) }).then(mostrar);
      } else mostrar(vencer(this.cfg, { herois, derrotados: this.torre ? [this.cfg.tex] : derrotados }));
    } else if (!this.vivos(true).length) { this.fim = true; this.soltar(); derrota(this); }
    return this.fim;
  }

  // O aro que esquentou o cajado aparece nele, caído, com o chiado.
  queimarAro(fx, fy) {
    const s = this.chefe.spr, chao = `${this.chefe.tex}-caido`, im = this.textures.exists(chao) ? this.textures.get(chao).getSourceImage() : s; // com folha, a queda ainda está tocando
    const x = s.x + (fx - 0.5) * im.width * s.scaleX * (s.flipX ? -1 : 1), y = s.y - (1 - fy) * im.height * s.scaleY;
    this.aro = this.add.image(x, y, 'aro').setDepth(s.depth + 1).setAlpha(0).setScale(0.4);
    this.tweens.add({ targets: this.aro, alpha: 1, scale: 0.9, delay: this.chefe.queda || 0, duration: 300, ease: 'Back.easeOut' });
    tocar(this, 'chiado', 0.9);
  }

  // O fogo que fica no chão: terra queimada e três chamas por casa, diferente da área que ainda vai cair.
  acender() {
    if (this.aceso === this.fogo) return;
    this.labaredas?.forEach((o) => o.destroy());
    this.aceso = this.fogo;
    this.labaredas = [...(this.fogo?.area ?? [])].flatMap((k) => {
      const [c, r] = k.split(',').map(Number), x = OX + c * C, y = OY + r * C;
      const { chama } = fogoDe(this.cfg.tex);
      return [[0.27, 0.56, 0.3], [0.75, 0.62, 0.34], [0.5, 0.95, 0.4]].map(([dx, dy, k2], i) => {
        const s = this.add.sprite(x + dx * C, y + dy * C, `fx-${chama}-1`).setOrigin(0.5, 0.95).setScale(k2 * C / 64).setFlipX((c + r + i) % 2 === 1).setDepth(y + dy * C);
        return s.play({ key: `fx-${chama}`, repeat: -1, startFrame: (c + r * 3 + i * 2) % 4 });
      });
    });
  }
  queimado(g, c, r, tempo) {
    const x = OX + (c + 0.5) * C, y = OY + (r + 0.6) * C, luz = 0.2 + 0.06 * Math.sin(tempo / 110 + c + r * 2);
    const [terra, cor] = QUEIMADO[this.cfg.tex] ?? [0x1c0a05, 0xff6a1a];
    g.fillStyle(terra, 0.5).fillEllipse(x, y, C * 0.98, C * 0.78).fillStyle(cor, luz).fillEllipse(x, y, C * 0.86, C * 0.64);
  }

  update(tempo) {
    if (this.nada) return;
    const m = this.marcas.clear(), casa = (c, r, cor, alfa) => m.fillStyle(cor, alfa).fillRect(OX + c * C + 3, OY + r * C + 3, C - 6, C - 6);
    this.botoes();
    if (this.armadoFim !== null && this.time.now - this.armadoFim >= 3000) this.desarmarFim();
    if (this.mira || this.ocupado || this.fim) this.ameaca = null;
    const pulso = 0.4 + 0.14 * Math.sin(tempo / 140);
    this.nomeMarca.setText((this.marca && this.cfg.golpes[this.marca.tipo].nome) || this.aviso);
    this.acender();
    if (this.fogo) for (const k of this.fogo.area) this.queimado(m, ...k.split(',').map(Number), tempo);
    if (this.marca) for (let c = 0; c < COLS; c++) for (let r = 0; r < LINHAS; r++) if (this.naMarca(c, r)) {
      casa(c, r, 0xff4a12, pulso + 0.15);
      m.lineStyle(3, 0xffd76a, 0.95).strokeRect(OX + c * C + 3, OY + r * C + 3, C - 6, C - 6);
    }
    for (const n of this.alcance.values()) if (n.d) casa(n.c, n.r, 0x5fb0ff, 0.42);
    for (const [c, r] of this.ameaca?.casas ?? []) casa(c, r, 0xff3b3b, 0.4);
    for (const a of this.alvos) for (const [c, r] of casas(a)) casa(c, r, 0xff3b3b, pulso + 0.1);
    this.desenharMira(casa, pulso);
    if (this.sel) m.lineStyle(4, COR.ouroN, 1).strokeRect(OX + this.sel.c * C + 2, OY + this.sel.r * C + 2, C - 4, C - 4);
    this.barras.clear();
    for (const u of this.todos) if (u.vivo && u !== this.chefe && !u.aliado) barraVida(this.barras, u.spr.x - 26, u.spr.y + 1, 52, 7, u.vida / u.max, u.heroi);
    for (const u of this.todos) if (u.heroi && u.vivo) barraMp(this.barras, u.spr.x - 26, u.spr.y + 12, 52, 4, u.mp / u.mpMax);
    for (const u of this.todos) if (u.vivo && u !== this.chefe && !u.estrutura) desenharCargas(this.barras, u.spr.x, u.spr.y + (u.heroi ? 23 : 16), u, 4);
    if (this.chefe?.vivo && !this.torre) desenharCargas(this.barras, 870, 70, this.chefe, 7);
    this.desenharEfeitos(this.barras);
    for (const u of this.todos) {
      iconesPocao(this, u, u.spr.x + (u.heroi ? 37 : -37 * u.tam), u.spr.y + 3, 22, 0, -21); // nos monstros, do outro lado
      if (u.heroi) pintarAura(this, u);
    }
    const topo = this.obra ?? this.chefe; // na defesa, a barra grande é a da obra
    barraVida(this.barras, 440, 62, 400, 16, topo.vida / topo.max, !!this.obra);
    if (this.aura) this.desenharBarreira(tempo);
    if (this.portador) this.desenharBrasas(tempo);
    if (this.fagulha) this.desenharFagulha(tempo);
  }
  // A brasa no peito do Golem Glacial brilha por dentro do gelo; apaga quando ele cai.
  desenharFagulha(tempo) {
    const b = this.chefe, s = b.spr, g = this.fagulha.clear();
    if (!b.vivo) return;
    const [fx, fy] = this.cfg.peito, k = 1 + 0.16 * Math.sin(tempo / 260), x = s.x + (fx - 0.5) * s.displayWidth * (s.flipX ? -1 : 1), y = s.y - (1 - fy) * b.alt;
    g.setDepth(s.depth + 0.5);
    for (const [r, a] of [[20, 0.16], [12, 0.3], [6, 0.6]]) g.fillStyle(0xff7a1a, a).fillCircle(x, y, r * k);
  }
  // Brilho quente em volta de quem leva as brasas, enquanto estiver de pé.
  desenharBrasas(tempo) {
    const h = this.portador, g = this.brilho.clear();
    if (!h.vivo) return;
    const k = 1 + 0.07 * Math.sin(tempo / 180), x = h.spr.x, y = h.spr.y - h.alt * 0.48;
    g.setDepth(h.spr.depth - 0.5);
    for (const [w, a] of [[1.05, 0.14], [0.82, 0.2], [0.6, 0.26]]) g.fillStyle(0xff7a1a, a).fillEllipse(x, y, h.alt * w * k, h.alt * (w + 0.25) * k);
    g.lineStyle(3, 0xffc45a, 0.75).strokeEllipse(x, y, h.alt * 1.02 * k, h.alt * 1.26 * k);
  }
  // Aura azul em volta do Esqueleto Mago e o selo ao lado da cabeça, só enquanto a barreira corta.
  desenharBarreira(tempo) {
    const b = this.chefe, s = b.spr, ligada = b.vivo && b.barreira > 0, g = this.aura.clear().setDepth(s.depth - 0.5);
    this.selo.setVisible(ligada).setPosition(s.x - b.alt * 0.42, s.y - b.alt * 0.82);
    if (!ligada) return;
    const k = 1 + 0.05 * Math.sin(tempo / 220), y = s.y - b.alt * 0.48;
    for (const [w, a] of [[1.12, 0.1], [0.94, 0.14], [0.76, 0.16]]) g.fillStyle(0x3aa0ff, a).fillEllipse(s.x, y, b.alt * w * k, b.alt * (w + 0.18) * k);
    g.lineStyle(3, 0x9fd8ff, 0.7).strokeEllipse(s.x, y, b.alt * 1.12 * k, b.alt * 1.3 * k);
  }
}

Object.assign(Tatico.prototype, habilidades, torre, defesa);
