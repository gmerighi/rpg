// A ronda dos soldados no mapa: cada região com Quartel tem o seu esquadrão, que anda entre as obras dela, briga com os grupos soltos dela que vê
// e volta ao Quartel se perder.
// São métodos da cena Mapa (`this` é a cena). Tudo anda pelo `dt` de `update`: com a tela coberta ou a cena saindo, para onde está.
import { INIMIGOS } from '../dados.js';
import { postoDe, esquadraoDe, cairSoldados, capitaoDe } from '../progresso.js';
import { POSTOS, RONDA, brigaDaRonda, regiaoDoPosto } from '../postos.js';
import { sorte } from '../sorte.js';
import { caminho } from '../rota.js';
import { pararRespiro } from '../combate.js';
import { texturasFumaca } from '../pecas.js';
import { tocar } from '../som.js';
import { fugidos } from './mapa.js';
import { xDaArte } from './posto.js';

const VEL = 0.09; // px por ms: devagar, para o jogador alcançar
const ALT = 66; // a dos heróis do mapa
const PERTO = 240; // até onde o esquadrão vê um grupo e vai até ele
const CHEGA = 90; // daqui já é briga
const LARGO = 110; // o que se passa longe de um grupo com quem não se briga
const PARADA = 1500; // ms em cada obra
const POUPA = 30000; // ms sem brigar com o grupo de que o jogador fugiu
const QUEDA = 1800; // ms com o time caído à vista
const PARADO = 0, ARMAR = 4, BATER = 5, DEFENDER = 6, CAIDO = 7;
const PASSOS = [1, 2, 3, 2];
const FORMA = [[24, 0], [-26, 4], [72, -6], [-74, -4]]; // o lugar de cada um em volta do ponto do esquadrão
const VAGAS = [[56, 6], [88, -30], [98, 34], [128, 0]]; // e na briga, a partir do grupo, do lado de onde vieram

const ATRAS = { larg: 58, alto: 60, pe: 46 }; // a sombra da obra, em volta do meio do lugar: ali o soldado pareceria em pé na parede
const FOLGA = 26; // entre um soldado e outro na briga

// O esquadrão para no chão limpo, à vista da obra: logo abaixo de quase todas ficam as copas. [x, y] do mapa, por lugar.
// Com uma obra só, ele anda pela estrada em volta dela (`VOLTA_NA_ESTRADA`, as distâncias; na Floresta a estrada passa mais longe).
const PARADAS = { 1: [665, 912], 2: [765, 920], 3: [915, 1165], 4: [712, 790], 5: [566, 712], 6: [779, 658], 7: [575, 660],
  8: [704, 378], 9: [855, 335], 11: [535, 340], 12: [385, 272], 13: [285, 200], 14: [286, 490], 15: [308, 334] };
const FILA_JUNTA = [[0, 0], [-33, 0], [33, 0], [-63, 32]];
const JUNTOS = { 6: FILA_JUNTA, 9: FILA_JUNTA, 12: FILA_JUNTA, 13: [[0, 0], [-33, 0], [33, 0], [18, -28]], 14: [[0, 0], [-28, 4], [14, -32], [-14, -28]], 15: [[0, 0], [-28, 4], [14, -32], [-14, -28]] }; // onde o chão limpo não dá para a FORMA, o lugar de cada um na parada
const VOLTA_NA_ESTRADA = { vila: [70, 170], floresta: [70, 195], ruinas: [70, 195] };

const DESVIOS = [0, 0.8, -0.8, 1.5, -1.5], DESVIO = [0, 0]; // os ângulos que se tentam, e o passo escolhido

const REGIOES = Object.keys(POSTOS);
const derrubados = new Map(); // índice do grupo -> { em, regiao }: quando os soldados o derrubaram (só nesta sessão; não conta para missão)
const pendentes = new Map(); // região -> a briga em curso: sair do mapa e voltar não a desfaz nem sorteia de novo
export const derrubado = (i) => Date.now() - derrubados.get(i)?.em < RONDA.volta;
const fora = (regiao) => [...derrubados.values()].filter((d) => d.regiao === regiao).length;

const perto = (a, x, y) => Math.hypot(a.x - x, a.y - y);

export const ronda = {
  // No fim do `create` e a cada mudança nos postos: em cada região, põe, tira ou mantém o esquadrão. `this.tropas`: região -> esquadrão.
  verEsquadrao() {
    for (const regiao of REGIOES) this.verTropa(regiao);
  },
  verTropa(regiao) {
    let t = this.tropas?.[regiao];
    if (t && t.cena !== this.lugares) t = null; // a cena é reaproveitada
    // sem a folha, o soldado não aparece e não ronda
    const tipos = esquadraoDe(regiao).filter((tipo) => this.textures.exists(`soldado-${tipo === 'arqueiro' ? 'arqueira' : tipo}`));
    const quartel = tipos.length ? Object.entries(postoDe(regiao).obras).find(([, o]) => o.tipo === 'quartel')[0] : null;
    if (!quartel) {
      if (t?.queda > 0) return; // o time caído ainda está à vista
      this.tirarTropa(regiao);
      if (!esquadraoDe(regiao).length) pendentes.delete(regiao);
      return;
    }
    const chave = `${quartel} ${tipos.join()}`;
    if (t && (t.chave === chave || t.briga)) return; // no meio da briga não se troca ninguém
    this.tirarTropa(regiao);
    const q = this.lugares[quartel], casa = this.peDaObra(q);
    const tropa = { regiao, chave, cena: this.lugares, x: casa.x, y: casa.y, rota: [], espera: PARADA, passo: 0, obra: +quartel, briga: null, alvo: null, preso: 0, queda: 0 };
    (this.tropas ??= {})[regiao] = tropa;
    tropa.soldados = tipos.map((tipo, i) => {
      const s = { tipo, x: casa.x, y: casa.y, i, quadro: PARADO, ate: {} };
      Object.assign(s, this.pontoNaFila(tropa, s));
      s.im = this.soldado(s.x, s.y - ALT / 2, tipo, PARADO, ALT).setPosition(s.x, s.y).setDepth(s.y);
      return s;
    });
    this.retomarBriga(tropa);
  },
  tirarEsquadrao() {
    for (const regiao of REGIOES) this.tirarTropa(regiao);
  },
  tirarTropa(regiao) {
    const t = this.tropas?.[regiao];
    if (!t) return;
    delete this.tropas[regiao];
    if (t.cena !== this.lugares) return;
    this.fimDaBriga(t);
    t.soldados.forEach((s) => s.im.destroy());
  },
  // Onde o esquadrão para: o de PARADAS; num lugar novo, logo abaixo da arte da obra.
  peDaObra(p) {
    const [x, y] = PARADAS[p.i] ?? [p.x, p.y + 78];
    return this.livre(x, y) ? { x, y } : { x: p.x, y: p.y };
  },
  // Os pontos de estrada em volta da obra em que a fila inteira cabe, sem ninguém na frente dela.
  pontosNaEstrada(p) {
    const regiao = regiaoDoPosto(p.i), [de, ate] = VOLTA_NA_ESTRADA[regiao], pontos = [this.peDaObra(p)];
    const terra = this.abertas.find((a) => a.id === regiao).terra; // a estrada da região vizinha pode passar perto
    for (const linha of this.estradas) {
      for (let i = 1; i < linha.length; i++) {
        const [ax, ay] = linha[i - 1], [bx, by] = linha[i], passos = Math.ceil(Math.hypot(bx - ax, by - ay) / 12);
        for (let k = 0; k <= passos; k++) {
          const x = ax + ((bx - ax) * k) / passos, y = ay + ((by - ay) * k) / passos, d = Math.hypot(x - p.x, y - p.y);
          if (d >= de && d <= ate && terra.contains(x, y) && FORMA.every(([dx, dy]) => this.livre(x + dx, y + dy) && !this.obraNaFrente(x + dx, y + dy))) pontos.push({ x, y });
        }
      }
    }
    return pontos;
  },
  // O lugar do soldado na fila; na borda do chão, chega mais para o meio. Escreve em `s.ate`, para não criar objeto a cada passo.
  pontoNaFila(t, s) {
    const parado = JUNTOS[t.obra] && perto(t, ...PARADAS[t.obra]) < 2;
    const [dx, dy] = (parado ? JUNTOS[t.obra] : FORMA)[s.i];
    const k = this.livre(t.x + dx, t.y + dy) ? 1 : this.livre(t.x + dx / 2, t.y + dy / 2) ? 0.5 : 0;
    s.ate.x = t.x + dx * k; s.ate.y = t.y + dy * k;
    if (k < 1 && s.i > 1) s.ate.y += this.livre(s.ate.x, s.ate.y + 24) ? 24 : -24; // os de fora, recuados, ficam em outra linha
    const o = this.obraNaFrente(s.ate.x, s.ate.y);
    if (o) s.ate.y = o.y + ATRAS.pe;
    return s.ate;
  },
  // A obra que ficaria por trás de quem parasse em (x, y), ou null.
  obraNaFrente(x, y) {
    for (const regiao of REGIOES) for (const l in postoDe(regiao)?.obras) {
      const p = this.lugares[l];
      if (Math.abs(x - xDaArte(p)) < ATRAS.larg && y > p.y - ATRAS.alto && y < p.y + ATRAS.pe) return p;
    }
    return null;
  },

  andarEsquadrao(ms) {
    const dt = Math.min(ms, 50);
    if (derrubados.size) this.voltarGrupos();
    for (const regiao of REGIOES) if (this.tropas?.[regiao]) this.andarTropa(this.tropas[regiao], dt);
  },
  andarTropa(t, dt) {
    if (t.queda > 0) {
      t.queda -= dt;
      for (const s of t.soldados) s.im.setAlpha(Math.min(1, t.queda / 400));
      if (t.queda <= 0) this.tirarTropa(t.regiao);
      return;
    }
    if (t.briga) { this.brigar(t, dt); return; }
    t.passo += dt;
    this.procurarBriga(t);
    if (t.espera > 0) t.espera -= dt;
    else this.marchar(t, dt);
    for (const s of t.soldados) this.levar(s, this.pontoNaFila(t, s), VEL * 1.4 * dt, t);
  },
  // Um soldado anda até `p`, no passo da arte; parado, volta ao quadro de pé.
  levar(s, p, max, t) {
    const dx = p.x - s.x, dy = p.y - s.y, d = Math.hypot(dx, dy);
    let quadro = PARADO;
    if (d > 0.5) {
      const k = Math.min(1, max / d);
      s.x += dx * k; s.y += dy * k;
      s.im.setPosition(s.x, s.y).setDepth(s.y);
      if (Math.abs(dx) > 1.5) s.im.setFlipX(dx < 0);
      quadro = PASSOS[Math.floor((t.passo + s.i * 90) / 150) % PASSOS.length];
    }
    this.porQuadro(s, quadro);
    return d <= max;
  },
  porQuadro(s, quadro) {
    if (s.quadro === quadro) return false;
    s.quadro = quadro;
    s.im.setFrame(quadro);
    return true;
  },

  // O ponto seguinte da rota: o grupo à vista ou a próxima obra.
  marchar(t, dt) {
    if (!t.alvo && !t.rota.length) this.proximaObra(t);
    const p = t.alvo ?? t.rota[0];
    if (!p) return;
    let dx = p.x - t.x, dy = p.y - t.y;
    const d = Math.hypot(dx, dy), passo = VEL * dt;
    if (d > passo) {
      const [nx, ny] = this.desviando(t, dx / d, dy / d, passo), antes = { x: t.x, y: t.y };
      if (this.livre(t.x + nx, t.y + ny)) { t.x += nx; t.y += ny; } else if (Math.abs(nx) > 0.2 && this.livre(t.x + nx, t.y)) t.x += nx; else if (Math.abs(ny) > 0.2 && this.livre(t.x, t.y + ny)) t.y += ny;
      t.preso = perto(antes, t.x, t.y) > passo / 3 ? 0 : t.preso + dt;
      if (t.preso < 600) return;
      t.ignora = t.alvo; t.alvo = null; t.rota = []; t.preso = 0; // sem passagem: segue para outro canto
      return;
    }
    t.x = p.x; t.y = p.y;
    if (t.alvo) return;
    t.rota.shift();
    if (!t.rota.length) t.espera = PARADA;
  },
  // Passando por um grupo com quem não vai brigar, contorna. `dx, dy`: a direção; devolve o passo, de tamanho `passo`.
  desviando(t, dx, dy, passo) {
    for (const ang of DESVIOS) {
      const c = Math.cos(ang) * passo, s = Math.sin(ang) * passo, x = dx * c - dy * s, y = dx * s + dy * c;
      if (this.livre(t.x + x, t.y + y) && !this.encostaEmGrupo(t, t.x + x, t.y + y)) { DESVIO[0] = x; DESVIO[1] = y; return DESVIO; }
    }
    DESVIO[0] = dx * passo; DESVIO[1] = dy * passo;
    return DESVIO;
  },
  encostaEmGrupo(t, x, y) {
    for (const q of this.soltos) {
      if (q === t.alvo || q.regiao !== t.regiao) continue;
      const d = perto(q, x, y);
      if (d < LARGO && d < perto(q, t.x, t.y)) return true;
    }
    return false;
  },
  // Outra obra da região, pela estrada, em ordem sorteada; com uma só, um ponto da estrada em volta dela.
  proximaObra(t) {
    const obras = Object.keys(postoDe(t.regiao)?.obras ?? {}).map(Number);
    const outras = obras.filter((l) => l !== t.obra);
    let ate = null;
    if (outras.length) {
      t.obra = outras[Math.floor(Math.random() * outras.length)];
      ate = this.peDaObra(this.lugares[t.obra]);
    } else {
      const pontos = this.pontosNaEstrada(this.lugares[obras[0]]);
      ate = pontos[Math.floor(Math.random() * pontos.length)];
    }
    t.ignora = null;
    t.rota = caminho(this.estradas, [t.x, t.y], [ate.x, ate.y], this.livre);
  },

  // Os grupos que dá para atacar: soltos da região, sem capitão, sem ser o de que o jogador acabou de fugir, e até a metade fora.
  procurarBriga(t) {
    if (t.alvo && (!this.soltos.includes(t.alvo) || perto(t.alvo, t.x, t.y) > PERTO * 1.5)) t.alvo = null;
    if (!t.alvo) {
      if (fora(t.regiao) >= this.limites[t.regiao]) return;
      let menor = PERTO;
      for (const q of this.soltos) { // o mais perto
        const d = perto(q, t.x, t.y);
        if (q.regiao !== t.regiao || q.capitao || q === t.ignora || d >= menor || Date.now() - fugidos.get(q.i) < POUPA || !this.aVista(t, q)) continue;
        t.alvo = q; menor = d;
      }
      if (!t.alvo) return;
      t.espera = 0; t.rota = [];
    }
    if (perto(t.alvo, t.x, t.y) < CHEGA && !t.alvo.pulando) this.comecarBriga(t, t.alvo);
  },
  // Em linha reta até lá, sem sair do chão.
  aVista(t, q) {
    for (let k = 0.25; k < 1; k += 0.25) if (!this.livre(t.x + (q.x - t.x) * k, t.y + (q.y - t.y) * k)) return false;
    return true;
  },

  // O resultado se decide aqui; o que vem depois é só para ver.
  comecarBriga(t, s, guardada = null) {
    const [de, ate] = RONDA.briga;
    const pendente = guardada ?? { n: s.i, t: 0, dura: de + Math.random() * (ate - de), lado: t.x < s.x ? -1 : 1,
      venceu: brigaDaRonda(t.soldados.map((q) => q.tipo), s.grupo.map((tipo) => INIMIGOS[tipo].fracos), sorte) };
    pendentes.set(t.regiao, pendente);
    s.brigando = true;
    const { lado } = pendente, x = s.x, y = s.y;
    s.u.spr.setFlipX(lado > 0); // a arte do monstro olha para a esquerda
    texturasFumaca(this);
    const po = this.add.particles(0, 0, 'fx-fumaca', { speed: { min: 20, max: 70 }, scale: { start: 0.18, end: 0.55 }, alpha: { start: 0.8, end: 0 }, tint: 0xb8a790, lifespan: 600, emitting: false }).setDepth(y + 60);
    // tocar na briga leva o herói até o grupo, mesmo que o mapa tenha aberto ao lado dele
    const zona = this.add.zone(x + lado * 55, y - 30, 220, 140).setInteractive({ useHandCursor: true })
      .on('pointerdown', (e, lx, ly, ev) => { ev.stopPropagation(); this.segurando = false; this.rumo = null; this.trava = this.trava.filter((q) => q !== s); this.passeio.destino = { x, y }; });
    t.briga = { s, x, y, po, zona, dados: pendente, vagas: this.vagasNaBriga(s, lado, t.soldados.length) };
    t.alvo = null; t.rota = [];
  },
  // O mapa reaberto com a briga por acabar.
  retomarBriga(t) {
    const pendente = pendentes.get(t.regiao), s = pendente && this.soltos.find((q) => q.i === pendente.n && !q.capitao);
    if (!s) { pendentes.delete(t.regiao); return; }
    t.x = s.x + pendente.lado * CHEGA; t.y = s.y;
    const vagas = this.vagasNaBriga(s, pendente.lado, t.soldados.length);
    for (const q of t.soldados) { Object.assign(q, vagas[q.i]); q.im.setPosition(q.x, q.y).setDepth(q.y); }
    this.comecarBriga(t, s, pendente);
  },
  // O lugar de cada um: no chão, sem ser atrás de uma obra nem em cima de outro soldado. Fechado o de sempre, tenta mais perto, em outra linha e, por fim, em volta do grupo.
  vagasNaBriga(s, lado, quantos) {
    const vagas = [], roda = [62, 92, 122].flatMap((r) => Array.from({ length: 16 }, (_, k) => ({ x: s.x + lado * Math.cos((k * Math.PI) / 8) * r, y: s.y + Math.sin((k * Math.PI) / 8) * r * 0.7 })))
      .filter((p) => Math.abs(p.x - s.x) > 34).sort((a, b) => lado * (b.x - s.x > 0 ? 1 : -1) - lado * (a.x - s.x > 0 ? 1 : -1)); // o lado de onde vieram, primeiro
    for (const [dx, dy] of VAGAS.slice(0, quantos)) {
      const pontos = [1, 0.8, 0.6].flatMap((k) => [0, 30, -30, 56].map((v) => ({ x: s.x + lado * dx * k, y: s.y + dy + v })));
      const noChao = [...pontos, ...roda].filter((p) => this.livre(p.x, p.y)), limpos = noChao.filter((p) => !this.obraNaFrente(p.x, p.y));
      vagas.push(limpos.find((p) => vagas.every((v) => perto(v, p.x, p.y) >= FOLGA)) ?? limpos[0] ?? noChao[0] ?? { x: s.x + lado * dx * 0.4, y: s.y + dy * 0.4 });
    }
    return vagas;
  },
  brigar(t, dt) {
    const b = t.briga, { s, dados } = b, { lado } = dados;
    dados.t += dt;
    t.passo += dt;
    for (const q of t.soldados) {
      const vaga = b.vagas[q.i];
      if (perto(vaga, q.x, q.y) > 0.5) { this.levar(q, vaga, 0.2 * dt, t); continue; } // ainda a caminho da vaga
      const de = vaga.x > b.x ? 1 : -1; // de que lado do grupo ele está
      q.im.setFlipX(de > 0);
      const fase = (dados.t + q.i * 230) % 900, quadro = fase < 280 ? ARMAR : fase < 460 ? BATER : fase < 640 ? PARADO : DEFENDER;
      q.im.x = q.x - (quadro === BATER ? de * 12 : 0);
      if (this.porQuadro(q, quadro) && quadro === BATER) {
        b.po.explode(4, b.x + de * 22, b.y - 14);
        if (q.i === 0) tocar(this, 'tapa', 0.25);
      }
    }
    // o monstro avança contra eles
    const bote = (dados.t + 400) % 1000;
    s.u.spr.x = b.x + (bote < 180 ? lado * 16 * Math.sin((bote / 180) * Math.PI) : 0);
    if (dados.t >= dados.dura) this.acabarBriga(t);
  },
  fimDaBriga(t) {
    const b = t.briga;
    if (!b) return;
    t.briga = null;
    b.zona.destroy();
    this.time.delayedCall(700, () => b.po.destroy());
    b.s.brigando = false;
    if (b.s.u.spr.active) b.s.u.spr.x = b.x;
  },
  // O jogador entra na briga com o grupo `s` (sem ele, em todas): a luta é dele, e os soldados não brigam mais nela.
  largarBriga(s) {
    for (const regiao of REGIOES) {
      const t = this.tropas?.[regiao];
      if (s && t?.briga?.s !== s) continue;
      pendentes.delete(regiao);
      if (t?.briga) this.fimDaBriga(t);
    }
  },
  acabarBriga(t) {
    const { s, x, y, po, dados } = t.briga;
    pendentes.delete(t.regiao);
    this.fimDaBriga(t);
    if (!esquadraoDe(t.regiao).length) { this.tirarTropa(t.regiao); return; }
    po.explode(14, x, y - 20);
    if (!dados.venceu) {
      cairSoldados(t.regiao);
      for (const q of t.soldados) { q.im.x = q.x; this.porQuadro(q, CAIDO); }
      t.queda = QUEDA;
      return;
    }
    for (const q of t.soldados) { q.im.x = q.x; this.porQuadro(q, PARADO); }
    t.espera = PARADA;
    derrubados.set(s.i, { em: Date.now(), regiao: t.regiao });
    this.soltos = this.soltos.filter((q) => q !== s);
    s.fora = true;
    pararRespiro(s.u);
    this.tweens.add({ targets: s.u.spr, alpha: 0, scaleY: s.u.esc * 0.3, duration: 450, onComplete: () => s.u.spr.destroy() });
    this.verEsquadrao(); // quem foi contratado ou chamado durante a briga
  },
  // Passados os três minutos, o grupo reaparece no ponto dele.
  voltarGrupos() {
    for (const [i] of derrubados) {
      if (derrubado(i)) continue;
      derrubados.delete(i);
      const g = this.grupos[i];
      if (!this.livre(...g.em) || capitaoDe({ n: i }) || this.soltos.some((q) => q.i === i)) continue;
      this.soltar(g, i);
      const s = this.soltos.at(-1);
      if (this.passeio.dist(s) < 120) this.trava.push(s); // não se cai em luta por ele ter voltado em cima
      s.u.spr.setAlpha(0);
      this.tweens.add({ targets: s.u.spr, alpha: 1, duration: 500 });
    }
  },
};
