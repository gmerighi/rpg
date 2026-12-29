// Mapa-múndi: viajar entre os lugares da história e enfrentar os slimes que andam soltos, para ganhar nível e armas.
// Regiões, estradas, lugares, slimes e baús estão em dados/mapa.json, que também desenha a arte (ferramentas/mapa_mundi.py).
import { INIMIGOS, ETAPAS, ETAPA_FLORESTA, ETAPA_RUINAS, ETAPA_MINA, ETAPA_MONTANHA, ETAPA_POS_MONTANHA, ETAPA_FIM, TORRE_NOSSA, TORRE_NO_MAPA, lutaSolta, exclusivoDe } from '../dados.js';
import { CIDADES } from '../cidades.js';
import { jogo, gancho, abrirBau, fimPendente, lugarAtual, apagarLuta, emCurso, turmaCompleta, passarNoMapa, emboscar, erguerTorre, rendeTorre, recolherTorre, lugarLivre, entregue, faltaMissao, lutaDaqui, capitaoDe, lutaDoCapitao } from '../progresso.js';
import { ITENS, BAU } from '../itens.js';
import { MISSOES, cumprida } from '../missoes.js';
import { pedir } from '../conta.js';
import { casaItem, bau, fumaca, contador, ponto, acompanhar } from '../pecas.js';
import { L, A, COR, RARIDADE } from '../cores.js';
import { texto, botao, painel, trocarCena, entrar, conversar } from '../interface.js';
import { criarInimigo, pular } from '../combate.js';
import { Caminhada } from '../andar.js';
import { clima, tocar, temMusica, botaoSom } from '../som.js';
import { explorar } from '../partidas.js';
import { caminho } from '../rota.js';
import { temMelhor } from '../melhor.js';
import { enfeitar } from '../capitao.js';
import { posto } from './posto.js';
import { LUGARES_DOS_POSTOS, limiteDaRonda } from '../postos.js';
import { ronda, derrubado } from './ronda.js';

const TORRE = { x: TORRE_NO_MAPA[0], y: TORRE_NO_MAPA[1], alt: 110 }; // na ponte entre a floresta e as Ruínas
const GUARDIAO = { dx: 66, dy: 92, alt: 74 }; // o Golem Glacial, de pé ao lado do lugar dele depois de vencido
// O que o mapa em duas partes mostra na Mina: a porta da frente da forja do clã, riscada, e a boca do túnel de serviço.
const PORTA = { x: 1575, y: 235 }, TUNEL = { x: 2185, y: 228 };
const SEMPRE_ABRE = [0, 10]; // a Vila e a Coveira
const VOLTA = 45000; // ms até o grupo de slimes vencido reaparecer
const RONDA = 85; // até onde o slime se afasta do ponto dele, em px
const BORDA = { x: 44, cima: 130, baixo: 44 }; // até onde a seta chega; em cima ficam os botões
const vencidos = new Map(); // índice do grupo -> quando foi vencido (só nesta sessão)
const FOLGA = 5000; // ms em que o grupo de que se fugiu não pega de novo
export const fugidos = new Map(); // índice do grupo -> quando se fugiu dele
// Os dados de uma luta solta: `n` é o índice do grupo em mapa.json (o título os remonta para retomar a luta).
// `guardada`: a da foto, ao retomar, que volta com o nível e o visitante com que começou.
const daqui = (grupo, regiao, guardada, feridos) => (guardada ? lutaSolta(grupo, regiao, guardada) : lutaDaqui(grupo, regiao, feridos));
// `feridos`: o jogador entrou na briga dos soldados.
export const lutaDoMapa = (n, grupo, regiao, guardada, feridos) => ({ solta: daqui(grupo, regiao, guardada, feridos), n, aoVencer: () => vencidos.set(n, Date.now()), aoFugir: () => fugidos.set(n, Date.now()) });
// A emboscada não é grupo do mapa: sem `n`, não conta como bando para as missões.
export const lutaDaEmboscada = (grupo, regiao, guardada) => ({ solta: { ...daqui(grupo, regiao, guardada), emboscada: true, doMapa: guardada?.daRegiao ?? regiao } }); // `doMapa`: a região, para o servidor e o capitão
// A revanche contra um capitão. O do grupo do mapa leva `n`: vencido, o grupo normal volta depois dos 45 s de sempre.
export const lutaDeRevanche = (solta) => {
  const { n, id } = solta.capitao;
  return { solta, ...(n !== undefined && { n, aoVencer: () => vencidos.set(n, Date.now()) }), aoFugir: () => fugidos.set(n ?? `c${id}`, Date.now()) };
};
// presa na tela: o clique dos filhos segue o fator de rolagem de cada um, e não só o do conjunto
export const fixar = (o) => { o.setScrollFactor(0); o.list?.forEach(fixar); return o; };

export class Mapa extends Phaser.Scene {
  constructor() { super('Mapa'); }

  create() {
    entrar(this);
    explorar();
    apagarLuta(); // no mapa não há luta em curso, seja como for que se tenha saído dela
    const m = this.cache.json.get('mapa');
    this.add.image(0, 0, 'mapa').setOrigin(0).setDisplaySize(m.largura, m.altura).setDepth(-10);
    const barrada = jogo.torre === 'de-pe'; // com a torre de pé, a ponte para as Ruínas fica fechada
    const chegou = (r) => !r.etapa || (jogo.etapa >= r.etapa && !(barrada && r.etapa >= ETAPA_RUINAS));
    const fechado = (i) => barrada && i >= ETAPA_RUINAS;
    const abertas = m.regioes.filter((r) => r.aberta && chegou(r)).map((r) => ({ id: r.id, terra: new Phaser.Geom.Polygon(r.terra.flat()) }));
    const livre = (x, y) => abertas.some((p) => p.terra.contains(x, y));
    this.abertas = abertas; // a emboscada é da região onde o grupo está
    this.livre = livre;
    this.comMusica = m.regioes.filter((r) => r.aberta && chegou(r) && temMusica(r.id)).map((r) => ({ id: r.id, terra: new Phaser.Geom.Polygon(r.terra.flat()) }));
    const escondido = (i) => i >= jogo.etapa && !!ETAPAS[i]?.requer && !entregue(ETAPAS[i].requer); // o que só o mapa da missão mostra
    this.lugares = m.lugares.map(([x, y], i) => ({ x, y, i, aberto: i <= jogo.etapa && !fechado(i) && !escondido(i) }));
    // o véu de quem abre antes fica por cima: mapa_mundi.py tira cada um já com as anteriores abertas
    const ordem = m.regioes.filter((r) => r.etapa).sort((a, b) => a.etapa - b.etapa);
    for (const r of m.regioes) {
      // a estrada que a história ainda não abriu fica sob a névoa; a imagem sai de ferramentas/mapa_mundi.py
      if (!chegou(r)) this.add.image(r.veu[0], r.veu[1], `veu-${r.id}`).setOrigin(0).setDepth(-5 - ordem.indexOf(r) / 10);
      if (!r.nome) continue;
      const [x, y] = r.cidade;
      const aberta = r.aberta && chegou(r);
      // a região com "etapa" mantém o desenho da cidade depois de aberta; antes, ele fica apagado
      if (!r.aberta || r.etapa) this.add.image(x, y, `cidade-mapa-${r.id}`).setScale(0.9).setDepth(0).setTint(aberta || !r.etapa ? 0xffffff : 0x77748a);
      // nas Ruínas o nome vai por cima do desenho: embaixo há um lugar da floresta
      texto(this, x, y + (r.id === 'ruinas' ? -88 : 88), r.nome, 26, { titulo: true, color: aberta ? COR.ouro : '#a79c94' }).setDepth(1);
    }
    for (const p of this.lugares) {
      // os lugares de uma região ainda fechada não aparecem
      if ([ETAPA_FLORESTA, ETAPA_RUINAS, ETAPA_MINA, ETAPA_MONTANHA].some((e) => p.i >= e && jogo.etapa < e) || fechado(p.i) || escondido(p.i)) continue;
      const im = p.im = this.add.image(p.x, p.y, `lugar-mapa-${p.i}`).setScale(p.i ? 0.62 : 0.9).setDepth(0);
      if (!p.aberto) im.setTint(0x5a5a6a);
      else im.setInteractive({ useHandCursor: true }).on('pointerdown', (e, lx, ly, ev) => { ev.stopPropagation(); this.segurando = false; this.passeio.destino = { x: p.x, y: p.y }; this.rumo = p; });
    }

    this.marcasDaMina();
    this.guardiao = null;
    if (jogo.etapa >= ETAPA_POS_MONTANHA) { // fica de guarda na estrada, sem luta
      const { x, y } = this.lugares[ETAPA_POS_MONTANHA - 1];
      this.guardiao = criarInimigo(this, 'glacial-golem', x + GUARDIAO.dx, y + GUARDIAO.dy, GUARDIAO.alt);
    }

    // as cidades de fora da vila: entra-se pelo desenho delas
    const cidades = m.regioes.filter((r) => r.etapa && CIDADES[r.id] && chegou(r)).map((r) => ({ x: r.cidade[0], y: r.cidade[1], cidade: r.id, aberto: true }));
    for (const c of cidades) {
      this.add.zone(c.x, c.y, 130, 130).setInteractive({ useHandCursor: true })
        .on('pointerdown', (e, lx, ly, ev) => { ev.stopPropagation(); this.segurando = false; this.passeio.destino = { x: c.x, y: c.y }; this.rumo = c; });
    }
    this.paradas = [...this.lugares, ...cidades]; // onde se entra
    // lugar já vencido só abre com toque; continuam abrindo ao encostar a Vila, a Coveira, o de agora e o do fim de fase por contar
    for (const p of this.lugares) p.soToque = p.i < jogo.etapa && !SEMPRE_ABRE.includes(p.i) && p.i !== lugarAtual();
    this.porTorre();
    this.soltos = null; // o esquadrão só se monta com os grupos no chão, no fim
    this.porPostos();

    const guardado = jogo.mapa && livre(...jogo.mapa) ? jogo.mapa : m.lugares[0];
    this.passeio = new Caminhada(this, ...guardado, { alt: 66, fila: 34, vel: 0.21, livre, quem: jogo.grupo[0] });
    jogo.grupo.slice(1).forEach((c) => this.passeio.juntar(c));
    this.musica = null;
    this.trocarMusica();
    this.rumo = null;
    this.estradas = m.estradas;
    this.rota = null; // o caminho que a seta manda seguir

    const agora = Date.now();
    this.soltos = [];
    m.slimes.forEach((s, i) => { if (livre(...s.em) && !capitaoDe({ n: i }) && agora - (vencidos.get(i) ?? 0) > VOLTA && !derrubado(i)) this.soltar(s, i); });
    for (const c of jogo.capitaes) { // à vista, sem os 45 s de volta
      const em = c.n === undefined ? c.em : m.slimes[c.n]?.em;
      if (em && livre(...em)) this.soltar({ em, grupo: c.grupo }, c.n ?? `c${c.id}`, c);
    }
    this.camada = null; // o que cobre a tela enquanto um baú é aberto
    this.baus = m.baus.flatMap(({ em: [x, y], tipo, frente }, n) => (livre(x, y) ? [this.porBau(n, tipo, x, y, frente)] : [])); // `n`, a posição na lista, é o que fica salvo: baú novo entra no fim
    // quem já está encostado ao abrir o mapa não dispara: é preciso sair de perto primeiro
    this.trava = [...this.paradas.filter((p) => p.aberto), ...this.soltos].filter((p) => this.passeio.dist(p) < 120);

    this.seta = this.add.triangle(0, 0, 0, 0, 30, 0, 15, 22, COR.ouroN).setStrokeStyle(3, COR.noite).setDepth(6000);
    this.toqueSeta = this.add.zone(0, 0, 96, 96).setDepth(6001).setInteractive({ useHandCursor: true })
      .on('pointerdown', (p, lx, ly, ev) => { ev.stopPropagation(); this.segurando = false; this.irAoObjetivo(p); });
    this.cameras.main.setBounds(0, 0, m.largura, m.altura).startFollow(this.passeio.lider.spr, true, 0.12, 0.12);
    this.cameras.main.centerOn(...guardado);
    const fixos = [botao(this, 90, 50, 140, 60, 'Grupo', () => this.sair('Grupo', { de: 'Mapa' }), { tam: 26 }),
      botao(this, 250, 50, 160, 60, 'Mochila', () => this.sair('Mochila', { de: 'Mapa' }), { tam: 26 }),
      botao(this, L - 90, 50, 140, 60, 'Início', () => this.sair('Titulo'), { tam: 26 }), botaoSom(this, L - 205, 50),
      this.saldo = contador(this, 370, 50, 'moeda', jogo.moedas).setDepth(7000)];
    if (jogo.liberados.some(temMelhor)) fixos.push(ponto(this, 322, 26).setDepth(7001));
    fixos.forEach(fixar);
    acompanhar(this, emCurso());

    this.neve = null; // a cena é reaproveitada
    if (jogo.infesta === 'ligada') this.nevar();
    this.segurando = false;
    this.input.on('pointerdown', () => { if (this.camada) return; this.segurando = true; this.rumo = null; });
    this.input.on('pointerup', () => { this.segurando = false; });
    this.grupos = m.slimes; // o que volta depois que os soldados derrubam
    this.limites = Object.fromEntries(Object.keys(LUGARES_DOS_POSTOS).map((id) => { // quantos os soldados de cada região podem deixar fora
      const terra = abertas.find((r) => r.id === id)?.terra;
      return [id, limiteDaRonda(terra ? m.slimes.filter((s) => terra.contains(...s.em)).length : 0)];
    }));
    this.verEsquadrao();
    this.avisarSemMapa();
  }
  // Na estrada que acaba em branco, uma conversa curta, uma vez: só para quem chegou ao chefe da Montanha sem o mapa.
  async avisarSemMapa() {
    this.falando = false; // a cena é reaproveitada
    if (ETAPAS[jogo.etapa]?.requer !== 'mapa5' || !faltaMissao() || jogo.semMapaContado) return;
    this.falando = true;
    await conversar(this, 'f7-semmapa');
    gancho.contar('semMapaContado');
    this.falando = false;
  }

  // A torre da ponte, onde o chão já está aberto: de pé, toca-se ou encosta-se para lutar. Caída, tocar nos restos leva o grupo
  // até lá para erguer a nossa; pronta, para recolher o que ela rende. Só de passar por ela nada se abre.
  porTorre() {
    const { x, y } = TORRE, nossa = ['caida', 'nossa'].includes(jogo.torre);
    this.torre = this.obra = null;
    if (!this.livre(x, y)) return;
    const im = this.add.image(x, y + 14, 'torre-arco').setOrigin(0.5, 1).setDepth(y);
    if (nossa) { this.obra = { x, y, im }; this.verObra(); } else {
      im.setScale(TORRE.alt / im.height);
      this.torre = { x, y, torre: true, aberto: true };
      this.paradas.push(this.torre);
    }
    this.add.zone(x, y - TORRE.alt / 2, 100, TORRE.alt + 20).setInteractive({ useHandCursor: true })
      .on('pointerdown', (e, lx, ly, ev) => { ev.stopPropagation(); this.segurando = false; this.passeio.destino = { x, y }; this.rumo = this.torre ?? this.obra; });
  }
  // Os restos ou a nossa torre, com o ponto dourado quando há o que recolher.
  verObra() {
    const { x, y, im } = this.obra, tem = rendeTorre().xp > 0;
    im.setTexture(jogo.torre === 'nossa' ? 'torre-nossa' : 'torre-arco-caida');
    im.setScale(TORRE.alt / im.height);
    this.obra.sinal?.destroy();
    this.obra.sinal = tem ? ponto(this, x, y - TORRE.alt - 6).setDepth(6000) : null;
  }
  abrirObra() {
    this.rota = null; this.rumo = null; this.segurando = false;
    this.passeio.parar();
    const pronta = jogo.torre === 'nossa', ganho = rendeTorre(), im = this.add.image(L / 2 - 190, 360, pronta ? 'torre-nossa' : 'torre-arco-caida');
    im.setScale(Math.min(300 / im.width, 330 / im.height));
    const valores = pronta
      ? [texto(this, L / 2 + 160, 235, `+${ganho.xp} XP`, 40, { color: COR.ouro }), contador(this, L / 2 + 125, 300, 'moeda', `+${ganho.moedas}`)]
      : [contador(this, L / 2 + 120, 270, 'moeda', TORRE_NOSSA.preco)];
    const agir = botao(this, L / 2 + 160, 390, 300, 76, pronta ? 'Recolher' : 'Reconstruir', () => {
      if (!(pronta ? recolherTorre() : erguerTorre())) return;
      tocar(this, 'item', 0.5);
      this.saldo.list[1].setText(String(jogo.moedas));
      this.fecharBau(); this.verObra();
    }, { principal: true, tam: 34, prof: 8003 }).ligar(pronta ? ganho.xp > 0 : jogo.moedas >= TORRE_NOSSA.preco);
    const voltar = botao(this, L / 2 + 160, 485, 300, 76, 'Voltar', () => this.fecharBau(), { tam: 34, prof: 8003 });
    const fundo = this.add.rectangle(0, 0, L, A, COR.noite, 0.82).setOrigin(0).setInteractive().setDepth(8000); // segura o toque
    this.camada = [fundo, painel(this, L / 2, 360, 760, 420).setDepth(8001), im.setDepth(8002), ...valores.map((o) => o.setDepth(8002)), agir, voltar].map(fixar);
  }
  // Neve leve enquanto a Infestação dura: um emissor preso na tela, com um floco desenhado aqui. Com "reduzir movimento", nada.
  nevar() {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    if (!this.textures.exists('floco')) {
      const t = this.textures.createCanvas('floco', 8, 8), c = t.getContext();
      c.fillStyle = '#eef4ff'; c.beginPath(); c.arc(4, 4, 3.5, 0, Math.PI * 2); c.fill();
      t.refresh();
    }
    this.neve = this.add.particles(0, 0, 'floco', { x: { min: 0, max: L + 240 }, y: -10, lifespan: 9000, advance: 9000, frequency: 160,
      speedX: { min: -40, max: -10 }, speedY: { min: 75, max: 130 }, scale: { min: 0.4, max: 1 }, alpha: { min: 0.45, max: 0.85 } }).setScrollFactor(0).setDepth(5990);
  }
  marcasDaMina() {
    const g = this.add.graphics().setDepth(0), TINTA = 0x261c18;
    this.marcas = [];
    // um arco de pedra com o vão dentro; (x, y) é o meio da soleira
    const arco = ({ x, y }, larg, alt, vao) => [[larg + 18, alt + 9, 0x9a8a76], [larg, alt, vao]].forEach(([w, h, cor]) => {
      const canto = { tl: w / 2, tr: w / 2, bl: 0, br: 0 };
      g.fillStyle(cor).fillRoundedRect(x - w / 2, y - h, w, h, canto).lineStyle(3, TINTA).strokeRoundedRect(x - w / 2, y - h, w, h, canto);
    });
    if (entregue('mapa1')) {
      const { x, y } = PORTA;
      arco(PORTA, 46, 60, 0x6e4a2c);
      g.lineStyle(3, TINTA).lineBetween(x, y - 58, x, y);
      g.lineStyle(9, TINTA).lineBetween(x - 30, y - 62, x + 30, y - 4).lineBetween(x + 30, y - 62, x - 30, y - 4);
      g.lineStyle(5, 0xc0392b).lineBetween(x - 29, y - 61, x + 29, y - 5).lineBetween(x + 29, y - 61, x - 29, y - 5);
      this.marcas.push('porta');
    }
    if (entregue('mapa2')) {
      const { x, y } = TUNEL;
      arco(TUNEL, 40, 42, 0x17110f);
      g.lineStyle(3, 0x6e4a2c).lineBetween(x - 12, y, x - 5, y - 16).lineBetween(x + 12, y, x + 5, y - 16).lineBetween(x - 10, y - 5, x + 10, y - 5).lineBetween(x - 7, y - 12, x + 7, y - 12);
      this.marcas.push('tunel');
    }
  }
  // Para onde a seta manda: o lugar da próxima luta, ou a torre, se é ela que fecha o caminho.
  objetivo() {
    if (jogo.etapa >= ETAPA_FIM) return null;
    const falta = faltaMissao();
    if (falta) { // sem o mapa, a seta leva a quem tem a folha; com a missão em curso, só volta quando der para entregar
      const s = jogo.missoes.pessoas[falta], { quem } = MISSOES[falta];
      if (s && !cumprida(MISSOES[falta], s.p)) return null;
      const cidade = Object.keys(CIDADES).find((c) => CIDADES[c].moradores[quem]);
      return cidade === 'vila' ? this.lugares[0] : this.paradas.find((q) => q.cidade === cidade) ?? null;
    }
    return jogo.torre === 'de-pe' && jogo.etapa >= ETAPA_RUINAS ? this.torre : this.lugares[jogo.etapa];
  }

  // O capitão é 25% maior, não anda e mostra o elite do grupo, se houver.
  soltar({ em: [x, y], grupo }, i, capitao = null) {
    const elite = capitao && grupo.find((t) => INIMIGOS[t].elite);
    const maior = elite || grupo.reduce((a, b) => (INIMIGOS[b].vida > INIMIGOS[a].vida ? b : a));
    const u = criarInimigo(this, maior, x, y, ((INIMIGOS[maior].corpo ? 54 : 40) + grupo.length * 7) * (capitao ? 1.25 : 1));
    const regiao = this.abertas.find((r) => r.terra.contains(x, y))?.id; // a do ponto dele, mesmo que a ronda passe da divisa
    const s = { u, i, grupo, regiao, capitao, casa: { x, y }, get x() { return u.spr.x; }, get y() { return u.spr.y; } };
    this.soltos.push(s);
    if (capitao) s.enfeite = enfeitar(this, u, { v: capitao.v, elite: elite ? INIMIGOS[elite].pedra : null, mapa: true });
    else this.rondar(s);
  }
  // De tempos em tempos, o slime dá um pulo para outro ponto em volta da casa dele.
  rondar(s) {
    this.time.delayedCall(900 + Math.random() * 2200, async () => {
      const ang = Math.random() * Math.PI * 2, d = Math.random() * RONDA, x = s.casa.x + Math.cos(ang) * d, y = s.casa.y + Math.sin(ang) * d * 0.7;
      if (this.saindo || s.fora) return; // `fora`: os soldados o derrubaram
      if (!s.brigando && this.livre(x, y)) {
        s.pulando = true;
        await pular(this, s.u, x, y, 26, 380, true);
        s.pulando = false;
      }
      this.rondar(s);
    });
  }

  // Baú no chão, escondido: fechado solta fumaça na cor do mínimo que sai dele; aberto fica escurecido.
  // `frente`: as árvores e pedras do fundo que ficam na frente dele, repetidas por cima, [x, y, larg, alt] na folha e [x, y, pé] no mapa.
  porBau(n, tipo, x, y, frente) {
    const im = this.add.image(x, y + 9, tipo).setOrigin(0.5, 1).setDepth(y), folha = this.textures.get('baus-frente');
    let topo = y;
    const chao = this.add.ellipse(x, y + 8, 36, 9, 0x18221a, 0.35).setDepth(y - 1);
    const copas = frente.map(([ax, ay, larg, alt, fx, fy, pe], i) => {
      if (!folha.has(`${n}-${i}`)) folha.add(`${n}-${i}`, 0, ax, ay, larg, alt);
      topo = Math.max(topo, pe);
      return this.add.image(fx, fy, 'baus-frente', `${n}-${i}`).setOrigin(0).setDepth(pe);
    });
    const b = { n, tipo, x, y, im: im.setScale(30 / im.height), aberto: jogo.baus.includes(n), chao, copas };
    im.setTint(0xdddddd); // um pouco mais apagado, como o que fica à sombra
    if (b.aberto) im.setTexture(`${tipo}-aberto`).setTint(0xaaaaaa);
    else {
      b.fumaca = fumaca(this, x, y - 9, BAU[tipo].minimo, 26, 0.29).setDepth(topo + 1); // por cima da árvore: é a pista
      // a cinza do baú de madeira sumia no chão do mapa: aqui ela é quase branca e mais densa
      if (BAU[tipo].minimo === 'comum') b.fumaca.updateConfig({ tint: [0xffffff, 0xf2ece0], alpha: { start: 0.75, end: 0 }, frequency: 150 });
      b.toque = this.add.zone(x, y - 10, 120, 110).setInteractive({ useHandCursor: true })
        .on('pointerdown', (p, lx, ly, ev) => { ev.stopPropagation(); this.segurando = false; this.passeio.destino = { x, y }; this.rumo = b; });
    }
    return b;
  }
  // O item é guardado antes da animação: fechar o jogo no meio não o perde.
  async abrir(b) {
    let item;
    if (gancho.conta) { // o baú espera o sorteio do servidor, com o grupo parado
      this.camada = [];
      b.aberto = true;
      this.passeio.parar();
      this.segurando = false;
      [item] = await pedir(['abrirBau', { n: b.n }]);
      this.camada = null;
    } else item = abrirBau(b.n, b.tipo);
    this.rota = null;
    b.aberto = true;
    b.im.setTexture(`${b.tipo}-aberto`).setTint(0xaaaaaa);
    b.fumaca.destroy(); b.toque.destroy();
    this.passeio.parar();
    this.segurando = false; this.rumo = null;
    if (!item) return;
    const fundo = this.add.rectangle(0, 0, L, A, COR.noite, 0.82).setOrigin(0).setDepth(8000).setInteractive(); // segura o toque
    const grande = bau(this, L / 2, 360, b.tipo, 210, { raridade: item.r, aoAbrir: () => this.revelar(item) }).setDepth(8001);
    this.camada = [fixar(fundo), fixar(grande)];
    // quem chegou arrastando ainda está com o dedo na tela: o baú só aceita toque depois que ele soltar
    const im = grande.list.find((o) => o.input), aceitar = () => this.time.delayedCall(120, () => im.active && im.setInteractive({ useHandCursor: true }));
    if (this.input.activePointer.isDown) { im.disableInteractive(); this.input.once('pointerup', aceitar); }
  }
  // O item pula do baú e pousa abaixo dele, como no catálogo.
  revelar(item) {
    const it = ITENS[item.id], c = casaItem(this, L / 2, 230, { lado: 130, img: it.img, raridade: item.r }).setScale(0.2).setDepth(8002);
    const dono = exclusivoDe(item.id, jogo.liberados), nome = texto(this, L / 2, dono ? 553 : 562, dono ? `${it.nome}\n${dono}` : it.nome, dono ? 26 : 34, { color: RARIDADE[item.r].cor, align: 'center' }).setAlpha(0).setDepth(8002);
    this.tweens.chain({ targets: c, tweens: [{ y: 135, scale: 1, duration: 380, ease: 'Back.easeOut' }, { y: 465, delay: 350, duration: 380, ease: 'Quad.easeInOut' }] });
    this.tweens.add({ targets: nome, alpha: 1, delay: 1050, duration: 250 });
    this.camada.push(fixar(c), fixar(nome));
    this.time.delayedCall(1100, () => this.camada.push(fixar(botao(this, L / 2, 650, 320, 76, 'Continuar', () => this.fecharBau(), { principal: true, tam: 34, prof: 8003 }))));
  }
  fecharBau() {
    this.camada.forEach((o) => { this.tweens.killTweensOf(o.list ?? o); o.destroy(); });
    this.camada = null;
    this.segurando = false;
  }

  // Andando e sem mais nada no caminho, o grupo pode ser pego de surpresa. `dt` com o mesmo teto do passo (andar.js).
  tentarEmboscada(dt) {
    const { x, y } = this.passeio, regiao = this.abertas.find((r) => r.terra.contains(x, y))?.id, grupo = emboscar(Math.min(dt, 50), regiao);
    if (grupo) this.sair('Turnos', lutaDaEmboscada(grupo, regiao));
  }

  sair(cena, dados) {
    this.passeio.parar();
    gancho.mover([Math.round(this.passeio.x), Math.round(this.passeio.y)]);
    trocarCena(this, cena, dados);
  }

  // Sobre o lugar do objetivo; com ele fora da tela, na borda, apontando para lá.
  apontar(prox, tempo) {
    this.seta.setVisible(!!prox);
    this.toqueSeta.input.enabled = !!prox;
    if (!prox) return;
    const { scrollX: x, scrollY: y } = this.cameras.main, em = (v, de, ate) => Math.min(ate, Math.max(de, v));
    const fora = prox.x < x || prox.x > x + L || prox.y < y || prox.y > y + A;
    const px = em(prox.x, x + BORDA.x, x + L - BORDA.x), py = em(prox.y - (prox.i ? 72 : 92), y + BORDA.cima, y + A - BORDA.baixo);
    const vai = Math.sin(tempo / 200) * 6, ang = fora ? Math.atan2(prox.y - py, prox.x - px) : Math.PI / 2;
    this.seta.setPosition(px + Math.cos(ang) * vai, py + Math.sin(ang) * vai).setRotation(ang - Math.PI / 2).setScale(fora ? 1.5 : 1);
    this.toqueSeta.setPosition(px, py);
  }
  irAoObjetivo(p) {
    const alvo = this.objetivo(), eu = this.passeio;
    this.rumo = alvo;
    this.rota = { alvo, toque: p.downTime, pontos: caminho(this.estradas, [eu.x, eu.y], [alvo.x, alvo.y], this.livre) };
  }
  // Leva o grupo pela rota; outro toque ou o teclado a largam, sem mexer no destino que o toque tenha dado.
  conduzir() {
    const r = this.rota, eu = this.passeio;
    if (!r) return;
    if (this.input.activePointer.downTime !== r.toque || eu.direcao()) {
      if (eu.destino === r.destino) eu.destino = null;
      this.rota = null;
      this.trava.push(...this.paradas.filter((q) => q.aberto && eu.dist(q) < 44)); // largada em cima de um lugar, não se entra nele
      return;
    }
    while (r.pontos.length > 1 && eu.dist(r.pontos[0]) < 12) r.pontos.shift();
    eu.destino = r.destino = r.pontos[0];
  }

  // A música é a da região onde o grupo está. Na divisa vale a que já toca, para não trocar a cada passo.
  trocarMusica() {
    const { x, y } = this.passeio, aqui = this.comMusica.filter((r) => r.terra.contains(x, y));
    const nome = (aqui.find((r) => r.id === this.musica) ?? aqui[0])?.id ?? (jogo.brasas ? 'forja' : 'misterio');
    if (nome !== this.musica) clima(this, this.musica = nome);
  }

  update(tempo, dt) {
    const eu = this.passeio, prox = this.objetivo();
    this.apontar(prox, tempo);
    // saindo com a conta, a luta já foi pedida: um turno passado agora chegaria depois dela
    if (!(gancho.conta && this.saindo)) passarNoMapa(dt); // as magias que sobraram da luta contam com o mapa aberto
    eu.acompanhar(dt);
    if (this.saindo || this.falando) return;
    this.verArteNova();
    if (this.camada) { eu.acao(); return; } // baú aberto na tela: o grupo não anda e slime não ataca
    this.conduzir();
    const p = this.input.activePointer;
    if (this.segurando && p.isDown) { const w = this.cameras.main.getWorldPoint(p.x, p.y); eu.destino = { x: w.x, y: w.y }; }
    if (eu.direcao()) this.rumo = null;
    eu.passo(dt);
    this.andarEsquadrao(dt); // depois dos retornos de cima: com a tela coberta ou saindo, a ronda e a briga param onde estavam
    this.trocarMusica();
    if (this.rota && !eu.destino) this.rota = null; // chegou, ou parou na borda do chão

    this.trava = this.trava.filter((q) => eu.dist(q) < 120);
    const s = this.soltos.find((q) => eu.dist(q) < 46 && !this.trava.includes(q) && !(Date.now() - fugidos.get(q.i) < FOLGA));
    if (s) {
      const feridos = !!s.brigando;
      if (feridos) this.largarBriga(s);
      this.sair('Turnos', s.capitao ? lutaDeRevanche(lutaDoCapitao(s.capitao, s.regiao)) : lutaDoMapa(s.i, s.grupo, s.regiao, null, feridos));
      return;
    }
    const b = this.baus.find((q) => !q.aberto && eu.dist(q) < 44);
    if (b) { this.abrir(b); return; }
    const acao = eu.acao();
    if (this.obra && eu.dist(this.obra) < 60 && (acao || this.rumo === this.obra)) { this.abrirObra(); return; }
    const l = this.paradas.find((q) => q.aberto && eu.dist(q) < 44 && (!this.rota || q === this.rota.alvo) && !(this.obra && this.rumo === this.obra)); // de passagem pela estrada, ou a caminho da nossa torre, não se entra
    // entra quem clicou no lugar, chegou andando até ele, ou apertou a tecla em cima dele; no lugar já vencido, passar andando não basta
    if (l && (acao || this.rumo === l || (!l.soToque && !this.trava.includes(l)))) {
      // a vila de dia, depois da primeira luta; no fim da fase 1, só depois da conversa final, que é na outra
      const falta = fimPendente() === 'fim';
      if (l.torre) this.sair('Tatico', { chefe: 'torre-arco' });
      else if (l.cidade) this.sair('Cidade', { cidade: l.cidade });
      else if (lugarLivre(l.i)) this.abrirPosto(l);
      else if (l.i === 0 && turmaCompleta() && jogo.etapa > 0 && !falta) this.sair('Cidade', { cidade: 'vila' });
      else this.sair('Vila', { n: falta && l.i === 0 ? 'fim' : l.i });
    } else if (eu.andando) this.tentarEmboscada(dt);
  }
}

Object.assign(Mapa.prototype, posto, ronda);
