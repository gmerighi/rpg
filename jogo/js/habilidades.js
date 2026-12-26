// Habilidades no modo tático: escolher o alvo ou a área, confirmar e aplicar. São métodos da cena Tatico (`this` é a cena).
import { HEROIS, MAGIAS, rolar, acoesDe, daTempo } from './dados.js';
import { POCAO } from './itens.js';
import { jogo, gastarPocao, rende } from './progresso.js';
import { casaItem, caber } from './pecas.js';
import { espera, tween } from './interface.js';
import { tocar } from './som.js';
import { ferir, golpear, efeito, numero, aDistancia, dispensar } from './combate.js';
import { COLS, LINHAS, C, OX, OY, casas, dist } from './grade.js';
import { textura } from './icones.js';
import { recarregar } from './cargas.js';

// ---- poções: valem nos dois modos; o efeito fica em `u.pocao[id]` e não passa para a próxima luta ----
export const temPocao = () => Object.keys(POCAO).some((id) => jogo.pocoes[id] > 0);
export const atkDe = (u, golpe) => (golpe?.perto && u.atkPerto !== undefined ? u.atkPerto : u.atk) * (u.pocao?.['pocao-forca']?.atk ?? 1) * (u.efeitos?.furia ? MAGIAS.furia.atk : 1);
export const rapido = (u) => (u.pocao?.['pocao-rapidez'] ? 1 : 0);
// Se a poção faz efeito nele agora: a de vida e a de mana não servem para quem está cheio.
export const serve = (id, u) => (POCAO[id].cura ? u.vida < u.max : POCAO[id].mp ? u.mp < u.mpMax : true);
// Em quem a poção pode ser usada agora, ou null se é das que se bebem ou se dão a um amigo (cada cena diz a quem).
export function alvosPocao(scene, u, id) {
  if (POCAO[id].volta) return scene.todos.filter((h) => h.heroi && !h.vivo);
  if (POCAO[id].grupo) return scene.vivos(true).some((h) => h.vida < h.max) ? [u] : [];
  return null;
}
// `u` bebe ou dá de beber a `alvo`. `nova`: a vez gasta bebendo não conta na duração; beber de novo renova, sem acumular.
export async function beber(scene, u, id, alvo = u) {
  const e = gastarPocao(id);
  if (!e) return;
  if (e.grupo) {
    for (const o of scene.vivos(true)) {
      const ganho = Math.min(o.max - o.vida, Math.round(o.max * e.grupo));
      if (ganho <= 0) continue;
      o.vida += ganho;
      numero(scene, o.spr.x, o.spr.y - o.alt - 10, ganho, true, false, '#8ee07a');
    }
  } else if (e.volta) {
    scene.reerguer(alvo, e.volta);
    numero(scene, alvo.spr.x, alvo.spr.y - alvo.alt - 10, alvo.vida, true, false, '#8ee07a');
  } else if (e.mp) {
    const ganho = Math.min(alvo.mpMax - alvo.mp, Math.round(alvo.mpMax * e.mp));
    alvo.mp += ganho;
    numero(scene, alvo.spr.x, alvo.spr.y - alvo.alt - 10, ganho, true, false, '#7fc4ff');
  } else if (e.cura) {
    const ganho = Math.min(alvo.max - alvo.vida, Math.round(alvo.max * e.cura));
    alvo.vida += ganho;
    numero(scene, alvo.spr.x, alvo.spr.y - alvo.alt - 10, ganho, true, false, '#8ee07a');
  } else alvo.pocao[id] = { ...e, nova: alvo === u };
  tocar(scene, 'item', 0.6);
  u.spr.play(`${u.cls}-defend`);
  await espera(scene, 500);
  u.spr.play(`${u.cls}-idle`);
}
// Fim de uma vez do herói: cada efeito perde um turno e some no zero. A cura e o MP das magias contam no pingo (pulsar), e não aqui.
export function passarPocoes(u) {
  for (const [id, e] of Object.entries(u.pocao)) {
    if (e.nova) e.nova = false;
    else if ((e.turnos -= 1) <= 0) delete u.pocao[id];
  }
  for (const id of Object.keys(u.efeitos)) {
    if (MAGIAS[id].cura || MAGIAS[id].mp || u.novos.delete(id)) continue; // `novos`: a vez em que lançou em si não conta
    if ((u.efeitos[id] -= 1) <= 0) delete u.efeitos[id];
  }
}

// ---- magias de apoio que duram (dados.js, MAGIAS): valem nos dois modos; `u.efeitos[id]` são os turnos que faltam ----
function pingar(scene, h, m) {
  for (const [campo, max, fracao, cor, dy] of [['vida', h.max, m.cura, '#8ee07a', 10], ['mp', h.mpMax, m.mp, '#7fc4ff', 40]]) {
    const ganho = fracao ? Math.min(max - h[campo], Math.round(max * fracao)) : 0;
    if (ganho <= 0) continue;
    h[campo] += ganho;
    numero(scene, h.spr.x, h.spr.y - h.alt - dy, ganho, true, false, cor);
  }
}
// Começo da vez do herói (no chefe, da rodada): a cura e o MP pingam e perdem um turno. Vida cheia gasta do mesmo jeito.
export function pulsar(scene, h) {
  if (!h.vivo) return;
  for (const id of Object.keys(h.efeitos)) {
    const m = MAGIAS[id];
    if (!m.cura && !m.mp) continue;
    pingar(scene, h, m);
    if ((h.efeitos[id] -= 1) <= 0) delete h.efeitos[id];
  }
}
// Em quem a magia de apoio pode cair agora. `scene.levantou`: Levantar já foi usada nesta luta.
export function alvosDe(scene, u, a) {
  if (a.em === 'inimigos') return scene.vivos(false);
  if (a.em === 'si') return u.favor ? [] : [u]; // um esqueleto por vez
  if (a.em === 'caido') return scene.levantou ? [] : scene.todos.filter((h) => h.heroi && !h.vivo);
  return a.em === 'amigos' ? scene.vivos(true) : scene.vivos(true).filter((h) => !h.preso && !(a.outro && h === u));
}
// O caído volta limpo, sem nada do que tinha.
export function reanimar(h, volta) {
  Object.assign(h, { vivo: true, vida: Math.max(1, Math.round(h.max * volta)), acido: null, atordoado: false, preso: null, defendendo: false, pocao: {}, efeitos: {} });
  h.novos.clear();
  recarregar(h);
  h.spr.setAlpha(1).clearTint().play(`${h.cls}-idle`);
}
// `u` lança em `alvos`. O primeiro pingo sai na hora; lançar de novo renova, sem somar. Muralha e Provocar ficam com cada cena.
export async function lancar(scene, u, a, alvos) {
  u.spr.play(`${u.cls}-defend`);
  tocar(scene, 'item', 0.7);
  await tween(scene, { targets: u.spr, scaleX: u.esc * 1.12, scaleY: u.esc * 1.12, duration: 160, yoyo: true });
  for (const o of alvos) {
    if (a.em === 'si') { // Último favor: fica no herói até o último golpe; `novo`: a vez em que foi chamado não conta
      o.favor = { resta: a.vezes, novo: true, a, spr: scene.erguerFavor?.(o) ?? null };
      continue;
    }
    if (a.em === 'caido') {
      scene.levantou = true;
      scene.reerguer(o, a.volta);
      numero(scene, o.spr.x, o.spr.y - o.alt - 10, o.vida, true, false, '#8ee07a');
      continue;
    }
    if (a.id === 'purificar') { o.acido = null; o.atordoado = false; }
    const pingo = !!(a.cura || a.mp);
    if (pingo) pingar(scene, o, a);
    o.efeitos[a.id] = a.turnos - (pingo ? 1 : 0);
    if (o === u && !pingo) o.novos.add(a.id); else o.novos.delete(a.id);
  }
  await espera(scene, 420);
  u.spr.setScale(u.esc).play(`${u.cls}-idle`);
}
// Dreno: parte do dano que entrou vira vida de quem golpeou.
export function drenar(scene, u, entrou, fracao) {
  const ganho = u.vivo ? Math.min(u.max - u.vida, Math.round(entrou * fracao)) : 0;
  if (ganho <= 0) return;
  u.vida += ganho;
  numero(scene, u.spr.x, u.spr.y - u.alt - 10, ganho, true, false, '#8ee07a');
}

// ---- o esqueleto do Último favor: não é alvo, não conta como vivo e não está em `todos` ----
export function esqueleto(scene, x, y, alt = 96) {
  const spr = scene.add.sprite(x, y, 'skeleton-warrior').setOrigin(0.5, 1).setDepth(y - 1).setFlipX(true).setTint(0x8fd4ff).setAlpha(0);
  spr.setScale(alt / spr.height);
  scene.tweens.add({ targets: spr, alpha: 0.9, duration: 260 });
  return spr;
}
// Se o favor tem golpe a dar no fim desta vez: a da magia não conta (nela o golpe sai na hora do chamado).
export function favorPronto(u) {
  const f = u.favor;
  if (!u.vivo || !f) return false;
  if (f.novo) { f.novo = false; return false; }
  return true;
}
// O golpe: o esqueleto vai até ao lado do alvo, corta e volta. No último, some.
export async function golpeDoFavor(scene, u, spr, alvo, bater) {
  const de = { x: spr.x, y: spr.y }, chave = (p) => (scene.textures?.exists(`skeleton-warrior-${p}`) ? `skeleton-warrior-${p}` : 'skeleton-warrior');
  spr.setTexture(chave('armar')).setDepth(alvo.spr.y + 1);
  await tween(scene, { targets: spr, x: alvo.spr.x - Math.max(60, alvo.alt * 0.55), y: alvo.spr.y + 2, duration: 220 });
  spr.setTexture(chave('bater'));
  tocar(scene, 'espada', 0.7);
  efeito(scene, 'warrior', alvo.spr.x, alvo.spr.y - alvo.alt / 2);
  await bater(rolar(atkDe(u), u.favor.a.mult) * rende(alvo.tex, 'corte'));
  if (!u.favor) { spr.destroy(); return; } // o Necromante caiu no meio
  if ((u.favor.resta -= 1) <= 0) { dispensar(u); return; }
  spr.setTexture('skeleton-warrior');
  await tween(scene, { targets: spr, x: de.x, y: de.y, duration: 200 });
  spr.setDepth(de.y - 1);
}

// As poções que há, lado a lado e centradas junto com o "Voltar"; `voltar` é o x onde a cena põe o botão dela.
// `pode`: as que não servem para ninguém ficam apagadas.
export function fileiraPocoes(scene, y, lado, cb, pode) {
  const tem = Object.keys(POCAO).filter((id) => jogo.pocoes[id] > 0), passo = tem.length > 5 ? 96 : 110, total = tem.length * passo + 260, meio = tem.length > 5 ? 580 : 640; // o Voltar fica fora do Fim do turno
  const x0 = meio - total / 2 + 55;
  const casas = tem.map((id, i) => casaItem(scene, x0 + i * passo, y, { lado, img: id, qtd: jogo.pocoes[id], cb: pode(id) ? () => cb(id) : null }).setAlpha(pode(id) ? 1 : 0.4).setDepth(7000));
  return { casas, voltar: meio + total / 2 - 135 };
}
// Um ícone por efeito ativo, a partir de (x, y), andando (dx, dy) a cada um.
export function iconesPocao(scene, u, x, y, lado, dx, dy) {
  const ids = u.vivo ? [...Object.keys(u.pocao), ...Object.keys(u.efeitos ?? {}), ...(u.favor && !u.favor.spr ? ['favor'] : [])] : [], icones = (u.icones ??= new Map());
  for (const [id, im] of icones) if (!ids.includes(id)) { im.destroy(); icones.delete(id); }
  ids.forEach((id, i) => {
    if (!icones.has(id)) icones.set(id, caber(scene.add.image(0, 0, MAGIAS[id] ? textura(MAGIAS[id].icone) : id === 'favor' ? textura(u.favor.a.icone) : id), lado).setDepth(5001));
    icones.get(id).setPosition(x + i * dx, y + i * dy);
  });
}

// As magias do herói numa lista só, na ordem do menu: a habilidade (`golpe`) e os apoios já liberados (`apoio`).
export function magiasDe(u) {
  const { hab, tipo } = HEROIS[u.cls];
  const golpe = hab ? [{ nome: hab.nome, custo: hab.custo, acoes: acoesDe(hab), icone: tipo, golpe: hab }] : []; // a Sacerdotisa só tem apoio
  return [...golpe, ...u.apoios.map((a) => ({ nome: a.nome, custo: a.custo, acoes: acoesDe(a), icone: a.icone ?? a.id, apoio: a }))];
}

export const habilidades = {
  // Segundo nível do menu: a lista de magias do herói escolhido.
  listarMagias() {
    if (this.ocupado || this.fim || !this.sel) return;
    this.alcance = new Map(); this.alvos = [];
    this.mira = { magias: true };
  },
  podeMagia(u, m) { return m.apoio ? this.podeApoio(u, m.apoio) : this.podeHab(u); },
  usarMagia(i) {
    if (!this.sel) return;
    const m = magiasDe(this.sel)[i];
    if (m.apoio) this.mirarApoio(m.apoio); else this.mirarHab();
  },
  mirarPocoes() {
    if (this.ocupado || this.fim || !this.sel || !temPocao()) return;
    this.alcance = new Map(); this.alvos = [];
    this.mira = { pocoes: true };
    this.frascos = fileiraPocoes(this, 672, 84, (id) => this.darPocao(id), (id) => this.amigosPara(id).length > 0);
  },
  fecharPocoes() {
    this.frascos?.casas.forEach((c) => c.destroy());
    this.frascos = null;
  },
  // Quem pode receber a poção: o próprio herói ou um amigo na casa ao lado.
  amigosPara(id) { return alvosPocao(this, this.sel, id) ?? this.vivos(true).filter((o) => (o === this.sel || dist(this.sel, o) === 1) && serve(id, o)); },
  // Com um só para receber, bebe direto; com mais, espera o toque em quem vai receber.
  darPocao(id) {
    if (this.ocupado || this.fim || !this.sel) return;
    const amigos = this.amigosPara(id);
    if (amigos.length < 2) { if (amigos[0]) this.beberPocao(id, amigos[0]); return; }
    this.fecharPocoes();
    this.mira = { frasco: id, amigos };
  },
  async beberPocao(id, alvo = this.sel) {
    const u = this.sel;
    if (this.ocupado || this.fim || !u) return;
    this.fecharPocoes();
    this.ocupado = true; this.mira = null;
    await beber(this, u, id, alvo);
    this.ocupado = false;
    this.usar(u);
  },

  // Casas onde a habilidade em área pode ser centrada.
  centros(u) {
    const out = [];
    for (let c = 0; c < COLS; c++) for (let r = 0; r < LINHAS; r++) if (Math.abs(c - u.c) + Math.abs(r - u.r) <= u.alc) out.push([c, r]);
    return out;
  },
  // Todos os que estão na área, dos dois lados.
  naArea(u, [c, r]) {
    const { raio } = HEROIS[u.cls].hab.tatico;
    return this.todos.filter((o) => o.vivo && casas(o).some(([x, y]) => Math.abs(x - c) <= raio && Math.abs(y - r) <= raio));
  },
  podeHab(u) {
    const hab = u && HEROIS[u.cls].hab;
    if (!hab || u.mp < hab.custo || !daTempo(u, hab)) return false;
    if (!HEROIS[u.cls].hab.tatico) return this.noAlcance(u).length > 0;
    return this.centros(u).some((p) => this.naArea(u, p).some((o) => !o.heroi));
  },
  mirarHab() {
    const u = this.sel;
    if (this.ocupado || this.fim || !this.podeHab(u)) return;
    const t = HEROIS[u.cls].hab.tatico;
    this.alcance = new Map();
    this.alvos = t ? [] : this.noAlcance(u);
    this.mira = { magia: true, area: !!t, centros: t ? this.centros(u) : [], centro: null };
  },
  // Um passo só: do alvo de uma magia para a lista; do resto, para o herói escolhido.
  largarMira() {
    const u = this.sel;
    if (this.mira?.magia) { this.listarMagias(); return; }
    this.fecharPocoes();
    this.mira = null;
    if (!u) return;
    this.alcance = this.moveu ? new Map() : this.alcancar(u);
    this.alvos = this.noAlcance(u);
  },
  tocarMira(c, r, u) {
    const m = this.mira;
    if (m.pocoes || m.magias) return; // fileira ou lista aberta: o tabuleiro não anda nem ataca
    if (m.frasco) { const h = m.amigos.find((o) => o === u || (o.c === c && o.r === r)); if (h) this.beberPocao(m.frasco, h); return; } // o caído não está em `u`
    if (m.um) { const h = m.amigos.find((o) => o.c === c && o.r === r); if (h) this.usarApoio(m.apoio, [h]); return; } // o caído não está em `u`
    if (m.apoio) { if (u && this.alvosApoio(m.apoio).includes(u)) this.confirmar(); return; }
    if (m.runico) { if (this.alvos.includes(u)) this.runico(this.sel, u); return; }
    if (!m.area) { if (this.alvos.includes(u)) this.usarHab([u]); return; }
    if (m.centro && m.centro[0] === c && m.centro[1] === r) { this.confirmar(); return; } // segundo toque na mesma casa
    if (HEROIS[this.sel.cls].hab.tatico.area === 'mira' && m.centros.some(([x, y]) => x === c && y === r)) m.centro = [c, r];
  },
  miraVale() { return !!this.mira?.apoio || !!this.mira?.centro && this.naArea(this.sel, this.mira.centro).some((o) => !o.heroi); },
  confirmar() {
    if (this.ocupado || !this.miraVale()) return;
    if (this.mira.apoio) this.usarApoio(this.mira.apoio);
    else this.usarHab(this.naArea(this.sel, this.mira.centro), this.mira.centro);
  },

  // ---- apoio: vale para um lado inteiro, sem escolher casa; as de um amigo só esperam o toque nele, em qualquer casa ----
  podeApoio(u, a) { return !!a && u.apoios.includes(a) && u.mp >= a.custo && daTempo(u, a) && alvosDe(this, u, a).length > 0; },
  alvosApoio(a) { return alvosDe(this, this.sel, a); },
  mirarApoio(a) {
    if (this.ocupado || this.fim || !this.sel || !this.podeApoio(this.sel, a)) return;
    this.alcance = new Map(); this.alvos = [];
    if (a.em !== 'amigo' && a.em !== 'caido') { this.mira = { magia: true, area: true, apoio: a, centros: [], centro: null }; return; }
    const amigos = this.alvosApoio(a);
    if (amigos.length < 2) this.usarApoio(a, amigos); // com um só, vai direto
    else this.mira = { magia: true, um: true, apoio: a, amigos };
  },
  async usarApoio(a, alvos = this.alvosApoio(a)) {
    const u = this.sel;
    this.ocupado = true; this.mira = null; this.alcance = new Map(); this.alvos = [];
    u.mp -= a.custo;
    if (a.id === 'muralha' || a.id === 'provocar') {
      u.spr.play(`${u.cls}-defend`);
      tocar(this, a.id === 'muralha' ? 'martelo' : 'espada', 0.7);
      await tween(this, { targets: u.spr, scaleX: u.esc * 1.12, scaleY: u.esc * 1.12, duration: 160, yoyo: true });
      for (const o of alvos) {
        if (a.id === 'muralha') o.armadura = { corte: a.corte, turnos: a.turnos };
        else o.provocado = { por: u, turnos: a.turnos };
      }
      await espera(this, 420);
      u.spr.setScale(u.esc).play(`${u.cls}-idle`);
    } else await lancar(this, u, a, alvos);
    if (a.id === 'favor') { await this.favorGolpe(u); if (this.acabou()) { this.ocupado = false; return; } }
    this.ocupado = false;
    this.usar(u, acoesDe(a));
  },
  // O caído levanta na casa dele (ou na livre mais perto) e volta a agir na rodada seguinte.
  reerguer(h, volta) {
    if (this.em(h.c, h.r)) {
      const livres = [];
      for (let c = 0; c < COLS; c++) for (let r = 0; r < LINHAS; r++) if (this.cabe(h, c, r)) livres.push([c, r]);
      [h.c, h.r] = livres.sort((a, b) => Math.abs(a[0] - h.c) + Math.abs(a[1] - h.r) - Math.abs(b[0] - h.c) - Math.abs(b[1] - h.r))[0];
      const p = this.pe(h, h.c, h.r);
      h.spr.setPosition(p.x, p.y).setDepth(p.y);
    }
    reanimar(h, volta);
    Object.assign(h, { agiu: true, cargas: 0 });
    h.spr.setTint(0x8a8a9a);
  },
  provocador(e) { return e.provocado?.por.vivo ? e.provocado.por : null; },
  // Fim da vez dos inimigos: cada efeito perde um turno e some no zero.
  passarEfeitos() {
    for (const u of this.todos) for (const k of ['armadura', 'provocado']) if (u[k] && (u[k].turnos -= 1) <= 0) u[k] = null;
  },
  // Escudo em quem está com a Muralha e exclamação em quem foi provocado, ao lado da barra de vida.
  desenharEfeitos(g) {
    for (const u of this.todos) {
      if (!u.vivo) continue;
      if (u.armadura) {
        const x = u.spr.x - 38, y = u.spr.y + 3;
        g.fillStyle(0x0a0708, 1).fillRect(x - 11, y - 13, 22, 14).fillTriangle(x - 11, y + 1, x + 11, y + 1, x, y + 15);
        g.fillStyle(0x7fc4ff, 1).fillRect(x - 8, y - 10, 16, 11).fillTriangle(x - 8, y + 1, x + 8, y + 1, x, y + 11);
      }
      if (this.provocador(u)) {
        const x = u.spr.x, y = u.spr.y - u.alt - 24;
        g.fillStyle(0x0a0708, 1).fillCircle(x, y, 16).fillStyle(0xff4a2a, 1).fillCircle(x, y, 13);
        g.fillStyle(0xffffff, 1).fillRect(x - 2, y - 8, 4, 10).fillRect(x - 2, y + 4, 4, 4);
      }
    }
  },

  async usarHab(alvos, centro = null) {
    const u = this.sel, hab = HEROIS[u.cls].hab;
    this.ocupado = true; this.mira = null; this.alcance = new Map(); this.alvos = [];
    u.mp -= hab.custo;
    if (centro) {
      const p = { x: OX + (centro[0] + 0.5) * C, y: OY + (centro[1] + 0.5) * C };
      if (p.x !== u.spr.x) u.spr.setFlipX(p.x < u.spr.x);
      await golpear(this, u, [{ spr: p, alt: 0 }], async () => {
        efeito(this, u.cls, p.x, p.y, 1.9);
        this.cameras.main.shake(180, 0.006);
        await Promise.all(alvos.map((a) => ferir(this, a, rolar(atkDe(u), hab.tatico.mult) * (a.heroi ? 1 : rende(a.tex, HEROIS[u.cls].tipo)))));
      });
    } else {
      for (let i = 0; i < hab.golpes; i++) {
        const outros = hab.outro && i ? this.noAlcance(u).filter((e) => e !== alvos[0]) : [];
        const a = outros.length ? Phaser.Utils.Array.GetRandom(outros) : alvos[0];
        if (!a.vivo) break;
        const dx = a.spr.x - u.spr.x, dy = a.spr.y - u.spr.y;
        if (dx) u.spr.setFlipX(dx < 0);
        const bater = (o, k = 1) => ferir(this, o, rolar(atkDe(u), hab.mult) * k * rende(o.tex, HEROIS[u.cls].tipo));
        const perto = hab.respinga ? this.vivos(false).filter((o) => o !== a && casas(o).some(([x, y]) => Math.abs(x - u.c) <= 1 && Math.abs(y - u.r) <= 1)) : [];
        const antes = a.vida;
        await golpear(this, u, [a], (o) => Promise.all([bater(o), ...perto.map((v) => bater(v, hab.respinga))]), aDistancia(u.cls) ? null : { dx: dx * 0.35, dy: dy * 0.35 });
        if (hab.dreno) drenar(this, u, antes - a.vida, hab.dreno);
      }
    }
    this.ocupado = false;
    if (!this.acabou()) this.usar(u, acoesDe(hab));
  },

  // Casas onde dá para centrar, a área escolhida e quem está nela.
  desenharMira(casa, pulso) {
    for (const o of this.mira?.amigos ?? []) casa(o.c, o.r, 0x57c25a, pulso + 0.1);
    if (!this.mira?.area) return;
    if (this.mira.apoio) {
      const a = this.mira.apoio;
      for (const o of this.alvosApoio(a)) for (const [c, r] of casas(o)) casa(c, r, a.em === 'amigos' || a.em === 'si' ? 0x57c25a : 0xff9a3c, pulso + 0.1);
      return;
    }
    for (const [c, r] of this.mira.centros) casa(c, r, 0xb06bff, 0.22);
    if (this.mira.centro) {
      const [cc, cr] = this.mira.centro, { raio } = HEROIS[this.sel.cls].hab.tatico;
      for (let c = cc - raio; c <= cc + raio; c++) for (let r = cr - raio; r <= cr + raio; r++) if (c >= 0 && r >= 0 && c < COLS && r < LINHAS) casa(c, r, 0xb06bff, pulso + 0.1);
      // quem vai ser atingido, amigo ou inimigo, fica com a casa vermelha
      for (const o of this.naArea(this.sel, this.mira.centro)) for (const [c, r] of casas(o)) casa(c, r, 0xff3b3b, pulso + 0.15);
    }
  },
};
