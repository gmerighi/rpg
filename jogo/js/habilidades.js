// Habilidades no modo tático: escolher o alvo ou a área, confirmar e aplicar. São métodos da cena Tatico (`this` é a cena).
import { HEROIS, INIMIGOS, MAGIAS, rolar, acoesDe, daTempo, magiaEm, quemLeva } from './dados.js';
import { comDegrau } from './magias.js';
import { POCAO } from './itens.js';
import { jogo, gastarPocao, rende, degrauDe, emCampo, magiasEmUso, efeitosDe } from './progresso.js';
import { VERSAO } from './versao.js';
import { casaItem, caber } from './pecas.js';
import { espera, tween } from './interface.js';
import { tocar, tocarMagia } from './som.js';
import { ferir, golpear, adagar, efeito, numero, aDistancia, dispensar } from './combate.js';
import { COLS, LINHAS, C, OX, OY, casas, dist } from './grade.js';
import { textura } from './icones.js';
import { recarregar } from './cargas.js';

// ---- poções: valem nos dois modos; o efeito fica em `u.pocao[id]` e não passa para a próxima luta ----
export const temPocao = () => Object.keys(POCAO).some((id) => jogo.pocoes[id] > 0);
export const atkDe = (u, golpe) => (golpe?.perto && u.atkPerto !== undefined ? u.atkPerto : u.atk) * (u.pocao?.['pocao-forca']?.atk ?? 1) * Math.max(1, magiaEm(u, 'furia')?.atk ?? 1, magiaEm(u, 'reforjar')?.atk ?? 1); // Fúria e Reforjar não somam: vale a maior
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
    const m = magiaEm(h, id);
    if (!m.cura && !m.mp) continue;
    pingar(scene, h, m);
    if ((h.efeitos[id] -= 1) <= 0) delete h.efeitos[id];
  }
}
// Em quem a magia de apoio pode cair agora. `scene.levantou`: Levantar já foi usada nesta luta.
export function alvosDe(scene, u, a) {
  if (a.em === 'inimigos' || a.em === 'inimigo') return scene.vivos(false);
  if (a.em === 'si') return a.vezes && u.favor ? [] : [u]; // um esqueleto por vez
  if (a.em === 'caido') return scene.levantou ? [] : scene.todos.filter((h) => h.heroi && !h.vivo);
  if (a.em === 'amigos') return scene.vivos(true);
  // `casas`: no tabuleiro, só quem está a essa distância (Guardar)
  return scene.vivos(true).filter((h) => !h.preso && !(a.outro && h === u) && !(a.casas && u.c !== undefined && dist(u, h) > a.casas));
}
// O caído volta limpo, sem nada do que tinha.
export function reanimar(h, volta) {
  Object.assign(h, { vivo: true, vida: Math.max(1, Math.round(h.max * volta)), acido: null, atordoado: false, preso: null, defendendo: false, guarda: null, pocao: {}, efeitos: {}, forca: {}, auras: [] });
  h.novos.clear();
  recarregar(h);
  h.spr.setAlpha(1).clearTint().play(`${h.cls}-idle`);
}
// `u` lança em `alvos`. O primeiro pingo sai na hora; lançar de novo renova, sem somar. Muralha e Provocar ficam com cada cena.
export async function lancar(scene, u, a, alvos) {
  u.spr.play(`${u.cls}-defend`);
  tocarMagia(scene, a.id);
  await tween(scene, { targets: u.spr, scaleX: u.esc * 1.12, scaleY: u.esc * 1.12, duration: 160, yoyo: true });
  for (const o of alvos) {
    if (a.vezes) { // Último favor: fica no herói até o último golpe; `novo`: a vez em que foi chamado não conta
      o.favor = { resta: a.vezes, novo: true, a, spr: scene.erguerFavor?.(o) ?? null };
      continue;
    }
    if (a.em === 'caido') {
      scene.levantou = true;
      scene.reerguer(o, a.volta);
      numero(scene, o.spr.x, o.spr.y - o.alt - 10, o.vida, true, false, '#8ee07a');
      continue;
    }
    if (a.sofre) { o.sofre = { mult: a.sofre, turnos: a.turnos }; continue; } // Marcar alvo: no monstro
    if (a.erro) { if (!o.estrutura || o === scene.chefe) o.fumaca = { chance: a.erro, turnos: a.turnos }; continue; } // Fumaça: idem; barricada não golpeia
    if (a.id === 'guardar') { // um amigo por vez
      for (const h of scene.vivos(true)) if (h.guarda?.por === u) h.guarda = null;
      o.guarda = { por: u, corte: a.corte, turnos: a.turnos, casas: a.casas };
      marcarAura(o, a.id);
      continue;
    }
    if (a.id === 'purificar') { o.acido = null; o.atordoado = false; }
    (o.forca ??= {})[a.id] = a; // com a força do livro de quem lançou (magiaEm)
    marcarAura(o, a.id);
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

// Guardar: quem leva o golpe mirado em `h`, e com que fração. O guardião ergue a guarda na hora.
export function interceptar(scene, h) {
  const [quem, k] = quemLeva(h);
  if (quem !== h) {
    const { spr } = quem;
    spr.play(`${quem.cls}-defend`);
    scene.time.delayedCall(380, () => { if (quem.vivo && !quem.defendendo && spr.active && spr.anims.currentAnim?.key === `${quem.cls}-defend`) spr.play(`${quem.cls}-idle`); });
  }
  return [quem, k];
}
// Quem cai e volta não retoma quem estava guardando.
export function soltarGuarda(scene, u) {
  for (const h of scene.vivos(true)) if (h.guarda?.por === u) h.guarda = null;
}

// ---- o que as magias deixam no monstro: `veneno`, `sofre` (Marcar alvo) e `fumaca`. Somem com a luta. ----
export function doVeneno(e) {
  const { dano } = e.veneno;
  if ((e.veneno.vezes -= 1) <= 0) e.veneno = null;
  return dano;
}
// Fim de uma vez do monstro.
export function passarMal(e) {
  for (const k of ['sofre', 'fumaca']) if (e[k] && (e[k].turnos -= 1) <= 0) e[k] = null;
}
// Se a Fumaça faz este golpe errar: um sorteio por golpe.
export const erra = (e) => !!e.fumaca && Math.random() < e.fumaca.chance;
// O que a magia de dano faz no monstro além de ferir.
export function depoisDoGolpe(scene, u, m, e) {
  if (!e.vivo) return;
  if (m.atrasa) scene.atrasar(e);
  if (m.veneno) e.veneno = { dano: Math.round(atkDe(u) * m.veneno.mult), vezes: m.veneno.vezes }; // lançar de novo renova
}
// Luz: a mais em monstro de osso.
export const noOsso = (m, e) => (m.osso && INIMIGOS[e.tex]?.osso ? m.osso : 1);

// ---- a aura no chão do herói: uma só, a da última magia lançada que ainda vale ----
const DE_AURA = { bencao: 'bencao', cura: 'cura', fonte: 'fonte', furia: 'furia', manto: 'manto', muralha: 'muralha', provocar: 'provocar', purificar: 'purificar',
  casca: 'muralha', reforjar: 'furia', guardar: 'guardar' };
export const AURAS = [...new Set(Object.values(DE_AURA))].map((a) => `aura-${a}`);
const FRACA = 0.55;
// As mesmas auras em quadros: acendem, ficam em ciclo e apagam sozinhas; a transparência já vem na folha. O número é o tempo de cada quadro do ciclo, em ms.
const RITMO = { 'aura-furia': 70, 'aura-provocar': 80, 'aura-cura': 110, 'aura-fonte': 100, 'aura-purificar': 110, 'aura-bencao': 120, 'aura-manto': 120, 'aura-muralha': 120, 'aura-guardar': 110 };
const FASES = { entra: [0, 3], fica: [4, 15], sai: [16, 19] };
const folhaDaAura = (k) => `${k}-quadros`;
// Só as das magias que o grupo leva ou ainda tem valendo, e sem segurar a luta: até a folha chegar, ou sem internet, fica a imagem parada.
// Saem da memória no fim da luta.
export function carregarAuras(scene, quem = emCampo({ historia: true, chefe: true })) {
  const { load, textures, anims } = scene;
  const ids = quem.flatMap((c) => [...magiasEmUso(c).map((m) => m.id), ...Object.keys(efeitosDe(c))]).filter((id) => Object.hasOwn(DE_AURA, id));
  const quais = [...new Set(ids.map((id) => `aura-${DE_AURA[id]}`))];
  for (const k of quais) {
    const folha = folhaDaAura(k);
    const animar = () => {
      for (const [fase, [start, end]] of Object.entries(FASES)) {
        if (!anims.exists(`${k}-${fase}`)) anims.create({ key: `${k}-${fase}`, frames: anims.generateFrameNumbers(folha, { start, end }), duration: (end - start + 1) * (fase === 'fica' ? RITMO[k] : 70), repeat: fase === 'fica' ? -1 : 0 });
      }
    };
    if (textures.exists(folha)) { animar(); continue; } // a que chegou depois do fim da luta anterior ficou sem as animações
    load.once(`filecomplete-spritesheet-${folha}`, animar);
    load.spritesheet(folha, `img/efeitos/${folha}.webp?v=${VERSAO}`, { frameWidth: 196, frameHeight: 220 });
  }
  load.start();
  scene.events.once('shutdown', () => {
    for (const k of quais) {
      for (const fase of Object.keys(FASES)) if (anims.exists(`${k}-${fase}`)) anims.remove(`${k}-${fase}`);
      if (textures.exists(folhaDaAura(k))) textures.remove(folhaDaAura(k));
    }
  });
}
export function marcarAura(u, id) {
  if (!Object.hasOwn(DE_AURA, id)) return;
  u.auras = [...(u.auras ?? []).filter((x) => x !== id), id];
  u.estouro = id;
}
// Como o herói entra na luta: o que sobrou da anterior vale com a força atual dos livros.
export function herdar(u) {
  const ids = u.heroi ? Object.keys(u.efeitos) : [];
  u.forca = Object.fromEntries(ids.map((id) => [id, comDegrau(MAGIAS[id], degrauDe(id))]));
  u.auras = ids.filter((id) => Object.hasOwn(DE_AURA, id));
}
const valendo = (scene, u, id) => (id === 'guardar' ? quemLeva(u)[0] !== u : id === 'muralha' ? !!u.armadura : id === 'provocar' ? scene.todos.some((e) => e.vivo && e.provocado?.por === u) : !!u.efeitos[id]);
// A cada quadro. Fica abaixo dos anéis (1) e dos sprites: não cobre ninguém.
export function pintarAura(scene, u) {
  const id = u.vivo && !u.preso ? u.auras?.findLast((i) => valendo(scene, u, i)) : undefined;
  const viva = !!id && scene.anims.exists(`aura-${DE_AURA[id]}-fica`);
  if (u.aura && (u.aura.id !== id || u.estouro === id || (viva && !u.aura.im.anims))) { // a folha pode chegar com a parada já no chão
    const { im, id: antiga } = u.aura;
    u.aura = null;
    scene.tweens.killTweensOf(im);
    if (im.anims) im.play(`aura-${DE_AURA[antiga]}-sai`).once('animationcomplete', () => im.destroy());
    else scene.tweens.add({ targets: im, alpha: 0, duration: 250, onComplete: () => im.destroy() });
  }
  if (!id) return;
  if (!u.aura) {
    const chave = `aura-${DE_AURA[id]}`, fica = viva ? 1 : FRACA;
    const im = scene.add[viva ? 'sprite' : 'image'](u.spr.x, u.spr.y, viva ? folhaDaAura(chave) : chave).setOrigin(0.5, 0.83).setDepth(0.5), k = (u.alt * 1.45) / im.height;
    u.aura = { id, im };
    if (u.estouro === id) {
      im.setScale(k * 0.6).setAlpha(1);
      scene.tweens.add({ targets: im, scale: k * 1.18, duration: 240, ease: 'Back.easeOut', onComplete: () => scene.tweens.add({ targets: im, scale: k, alpha: fica, duration: 320 }) });
      if (viva) im.play(`${chave}-entra`).chain(`${chave}-fica`);
    } else {
      im.setScale(k).setAlpha(fica);
      if (viva) im.play(`${chave}-fica`);
    }
  }
  u.estouro = null;
  u.aura.im.setPosition(u.spr.x, u.spr.y);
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
  const males = [u.veneno && 'veneno', u.sofre && 'marcar', u.fumaca && 'fumaca'].filter(Boolean); // no monstro
  const ids = u.vivo ? [...Object.keys(u.pocao), ...Object.keys(u.efeitos ?? {}), ...(u.favor && !u.favor.spr ? ['favor'] : []), ...males] : [], icones = (u.icones ??= new Map());
  for (const [id, im] of icones) if (!ids.includes(id)) { im.destroy(); icones.delete(id); }
  ids.forEach((id, i) => {
    if (!icones.has(id)) icones.set(id, caber(scene.add.image(0, 0, MAGIAS[id] ? textura(MAGIAS[id].icone) : id === 'favor' ? textura(u.favor.a.icone) : id), lado).setDepth(5001));
    icones.get(id).setPosition(x + i * dx, y + i * dy).setVisible(true);
  });
}

// As magias que o herói leva (`u.magias`, de magiasEmUso), na ordem do menu: a de dano em `golpe`, a de apoio em `apoio`.
export const magiasDe = (u) => u.magias.map((m) => ({ nome: m.nome, custo: m.custo, acoes: acoesDe(m), icone: m.icone ?? m.id, [m.em ? 'apoio' : 'golpe']: m }));
// A primeira de dano: a que vale quando ninguém diz qual.
export const magiaDeDano = (u) => u?.magias.find((m) => !m.em);

// O Clarão no tabuleiro: acende as casas que ele pega (raio em volta, cortado na borda) e o círculo cobre a área toda.
function clarearArea(scene, [cc, cr], raio) {
  const g = scene.add.graphics().setDepth(1).setBlendMode('ADD').fillStyle(0xffd76a, 0.34).lineStyle(2, 0xfff1b0, 0.8);
  for (let c = Math.max(0, cc - raio); c <= Math.min(COLS - 1, cc + raio); c++) {
    for (let r = Math.max(0, cr - raio); r <= Math.min(LINHAS - 1, cr + raio); r++) g.fillRect(OX + c * C + 3, OY + r * C + 3, C - 6, C - 6).strokeRect(OX + c * C + 3, OY + r * C + 3, C - 6, C - 6);
  }
  scene.tweens.add({ targets: g, alpha: 0, delay: 450, duration: 400, onComplete: () => g.destroy() });
  const e = efeito(scene, null, OX + (cc + 0.5) * C, OY + (cr + 0.5) * C, 1, 'clarao'), k = ((2 * raio + 1) * C) / 225; // 225: a largura do anel dourado na arte, no quadro cheio
  e.setScale(k, k * 1.7).setDepth(1.1); // mais alto que a arte, para pegar as fileiras de cima e de baixo
}

export const habilidades = {
  // Segundo nível do menu: a lista de magias do herói escolhido.
  listarMagias() {
    if (this.ocupado || this.fim || !this.sel) return;
    this.alcance = new Map(); this.alvos = [];
    this.mira = { magias: true };
  },
  podeMagia(u, m) { return m.apoio ? this.podeApoio(u, m.apoio) : this.podeHab(u, m.golpe); },
  usarMagia(i) {
    if (!this.sel) return;
    const m = magiasDe(this.sel)[i];
    if (m.apoio) this.mirarApoio(m.apoio); else this.mirarHab(m.golpe);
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
  // Todos os que estão na área, dos dois lados. Na área em volta (`si`), quem lança fica de fora; a obra do posto (`aliado`) também.
  naArea(u, [c, r], hab = this.mira?.hab ?? magiaDeDano(u)) {
    const { raio, area } = hab.tatico;
    return this.todos.filter((o) => o.vivo && !o.aliado && !(area === 'si' && o === u) && casas(o).some(([x, y]) => Math.abs(x - c) <= raio && Math.abs(y - r) <= raio));
  },
  // Os alvos de uma magia de um só: a de perto pede o monstro encostado.
  alvosDoGolpe(u, hab) { return hab.perto ? this.noAlcance(u).filter((e) => dist(u, e) === 1) : this.noAlcance(u); },
  podeHab(u, hab = magiaDeDano(u)) {
    if (!u || !hab || u.mp < hab.custo || !daTempo(u, hab)) return false;
    if (!hab.tatico) return this.alvosDoGolpe(u, hab).length > 0;
    const centros = hab.tatico.area === 'si' ? [[u.c, u.r]] : this.centros(u);
    return centros.some((p) => this.naArea(u, p, hab).some((o) => !o.heroi));
  },
  mirarHab(hab = magiaDeDano(this.sel)) {
    const u = this.sel;
    if (this.ocupado || this.fim || !this.podeHab(u, hab)) return;
    const t = hab.tatico, emVolta = t?.area === 'si'; // em volta de quem lança: não se escolhe casa, só se confirma
    this.alcance = new Map();
    this.alvos = t ? [] : this.alvosDoGolpe(u, hab);
    this.mira = { magia: true, hab, area: !!t, centros: t && !emVolta ? this.centros(u) : [], centro: emVolta ? [u.c, u.r] : null };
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
    if (m.um) { const h = m.amigos.find((o) => o === u || (o.c === c && o.r === r)); if (h) this.usarApoio(m.apoio, [h]); return; } // o caído não está em `u`
    if (m.apoio) { if (u && this.alvosApoio(m.apoio).includes(u)) this.confirmar(); return; }
    if (m.runico) { if (this.alvos.includes(u)) this.runico(this.sel, u); return; }
    if (!m.area) { if (this.alvos.includes(u)) this.usarHab([u]); return; }
    if (m.centro && m.centro[0] === c && m.centro[1] === r) { this.confirmar(); return; } // segundo toque na mesma casa
    if (m.hab.tatico.area === 'mira' && m.centros.some(([x, y]) => x === c && y === r)) m.centro = [c, r];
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
    if (!['amigo', 'caido', 'inimigo'].includes(a.em)) { this.mira = { magia: true, area: true, apoio: a, centros: [], centro: null }; return; }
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
      tocarMagia(this, a.id);
      await tween(this, { targets: u.spr, scaleX: u.esc * 1.12, scaleY: u.esc * 1.12, duration: 160, yoyo: true });
      for (const o of alvos) {
        if (a.id === 'muralha') { o.armadura = { corte: a.corte, turnos: a.turnos }; marcarAura(o, a.id); }
        else o.provocado = { por: u, turnos: a.turnos };
      }
      if (a.id === 'provocar') marcarAura(u, a.id);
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
    soltarGuarda(this, h);
    Object.assign(h, { agiu: true, cargas: 0 });
    h.spr.setTint(0x8a8a9a);
  },
  provocador(e) { return e.provocado?.por.vivo ? e.provocado.por : null; },
  // Fim da vez dos inimigos: cada efeito perde um turno e some no zero.
  passarEfeitos() {
    for (const u of this.todos) {
      for (const k of ['armadura', 'provocado', 'guarda']) if (u[k] && (u[k].turnos -= 1) <= 0) u[k] = null;
      passarMal(u);
    }
  },
  // Escudo em quem está com a Muralha e exclamação em quem foi provocado, ao lado da barra de vida.
  desenharEfeitos(g) {
    for (const u of this.todos) {
      const guardado = u.vivo && u.heroi && quemLeva(u)[0] !== u; // o selo do Guardar, o mesmo ícone da magia
      if (guardado && !u.selo) u.selo = caber(this.add.image(0, 0, textura('guardar')), 28).setDepth(5001);
      u.selo?.setVisible(guardado).setPosition(u.spr.x + 18, u.spr.y - 15); // à direita, como nos turnos, mas dentro da casa: a barra ao lado é do vizinho
      if (!u.vivo) continue;
      if (u.armadura) { // azul: Muralha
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

  async usarHab(alvos, centro = null, hab = this.mira?.hab ?? magiaDeDano(this.sel)) {
    const u = this.sel, { tipo } = HEROIS[u.cls], som = () => tocarMagia(this, hab.id);
    this.ocupado = true; this.mira = null; this.alcance = new Map(); this.alvos = [];
    u.mp -= hab.custo;
    if (centro) {
      const p = { x: OX + (centro[0] + 0.5) * C, y: OY + (centro[1] + 0.5) * C };
      if (p.x !== u.spr.x) u.spr.setFlipX(p.x < u.spr.x);
      await golpear(this, u, [{ spr: p, alt: 0 }], async () => {
        if (hab.fx === 'clarao') { clarearArea(this, centro, hab.tatico.raio); await espera(this, 400); } // os raios sobem antes do número
        else efeito(this, u.cls, p.x, p.y, 1.9);
        this.cameras.main.shake(180, 0.006);
        await Promise.all(alvos.map((a) => ferir(this, a, rolar(atkDe(u), hab.tatico.mult) * (a.heroi ? 1 : noOsso(hab, a) * rende(a.tex, tipo)))));
      }, null, som, hab.fx);
    } else {
      for (let i = 0; i < hab.golpes; i++) {
        const outros = hab.outro && i ? this.noAlcance(u).filter((e) => e !== alvos[0]) : [];
        const a = outros.length ? Phaser.Utils.Array.GetRandom(outros) : alvos[0];
        if (!a.vivo) break;
        const dx = a.spr.x - u.spr.x, dy = a.spr.y - u.spr.y;
        if (dx) u.spr.setFlipX(dx < 0);
        const bater = (o, k = 1) => ferir(this, o, rolar(atkDe(u, hab), hab.mult) * k * noOsso(hab, o) * rende(o.tex, tipo), !!hab.certo);
        const perto = hab.respinga ? this.vivos(false).filter((o) => o !== a && casas(o).some(([x, y]) => Math.abs(x - u.c) <= 1 && Math.abs(y - u.r) <= 1)) : [];
        const antes = a.vida;
        const acertar = (o) => Promise.all([bater(o), ...perto.map((v) => bater(v, hab.respinga))]);
        const avanco = { dx: dx * 0.35, dy: dy * 0.35 };
        this.adaga = !!hab.perto; // golpe de perto: não derruba o arqueiro da torre
        if (hab.perto) await adagar(this, u, a, acertar, avanco, som);
        else await golpear(this, u, [a], acertar, aDistancia(u.cls) ? null : avanco, i ? () => {} : som, hab.fx); // o som da magia já traz todos os golpes
        if (hab.dreno) drenar(this, u, antes - a.vida, hab.dreno);
        depoisDoGolpe(this, u, hab, a);
      }
    }
    this.ocupado = false;
    if (!this.acabou()) this.usar(u, acoesDe(hab));
  },

  // Casas onde dá para centrar, a área escolhida e quem está nela.
  desenharMira(casa, pulso) {
    for (const o of this.mira?.amigos ?? []) for (const [c, r] of casas(o)) casa(c, r, o.heroi ? 0x57c25a : 0xff9a3c, pulso + 0.1);
    if (!this.mira?.area) return;
    if (this.mira.apoio) {
      const a = this.mira.apoio;
      for (const o of this.alvosApoio(a)) for (const [c, r] of casas(o)) casa(c, r, a.em === 'amigos' || a.em === 'si' ? 0x57c25a : 0xff9a3c, pulso + 0.1);
      return;
    }
    for (const [c, r] of this.mira.centros) casa(c, r, 0xb06bff, 0.22);
    if (this.mira.centro) {
      const [cc, cr] = this.mira.centro, { raio } = this.mira.hab.tatico;
      for (let c = cc - raio; c <= cc + raio; c++) for (let r = cr - raio; r <= cr + raio; r++) if (c >= 0 && r >= 0 && c < COLS && r < LINHAS) casa(c, r, 0xb06bff, pulso + 0.1);
      // quem vai ser atingido, amigo ou inimigo, fica com a casa vermelha
      for (const o of this.naArea(this.sel, this.mira.centro)) for (const [c, r] of casas(o)) casa(c, r, 0xff3b3b, pulso + 0.15);
    }
  },
};
