// Heróis e inimigos na tela: criar, pular, golpear, atirar e ferir. Usado pelos dois modos de luta.
import { HEROIS, INIMIGOS, danoEm } from './dados.js';
import { COR, RARIDADE } from './cores.js';
import { COR_RUNA } from './runas.js';
import { fumaca } from './pecas.js';
import { texto, espera, tween } from './interface.js';
import { tocar, SOM_DE } from './som.js';
import { QUADROS, mexerParado } from './parado.js';
import { andaPorPasso, andarPorDistancia } from './passo.js';
import { FOLHAS, TOTAL, tocarFolha, temFolha } from './folhas.js';

export const POSES = { idle: 2, walk: 3, defend: 2 };
// De onde sai o tiro no quadro 5 do golpe: x a partir do centro, y a partir dos pés (px da textura)
const SAIDA = { necromancer: { x: 62, y: 135 }, priestess: { x: 76, y: 139 }, mage: { x: 76, y: 139 }, rogue: { x: 63, y: 135 } };
export const EFEITO_DE = {
  warrior: { nome: 'corte', escala: 0.9 }, mage: { nome: 'explosao-fogo', escala: 1 },
  rogue: { nome: 'faisca-flecha', escala: 0.7 }, dwarf: { nome: 'impacto-chao', escala: 0.9, chao: true },
  priestess: { nome: 'faisca-flecha', escala: 0.9 }, paladin: { nome: 'corte', escala: 0.9 },
  necromancer: { nome: 'explosao-azul', escala: 1 },
  alma: { nome: 'explosao-azul', escala: 1 }, // o estouro do fogo azul do Esqueleto Mago
  clarao: { nome: 'explosao-verde', escala: 1 }, // e o do fogo verde do Orc Xamã
};
// Efeitos próprios de magia, quatro quadros cada. `chao`: nasce no chão em volta de quem lança, que não sai do lugar.
export const FX_MAGIA = { 'golpe-de-luz': { escala: 1.15, quadros: 11 }, escudada: { escala: 1.1, quadros: 11 }, clarao: { escala: 1.1, quadros: 8, origem: [0.5, 0.63], chao: true } };
// Escalas para um herói de 122 px; o projétil acompanha a altura de quem atira. A flecha tem 58% da altura do Ladino, como na arte.
export const PROJETEIS = { flecha: { escala: 0.27, vel: 1.3 }, 'bola-de-fogo': { escala: 0.34, vel: 0.8 }, 'bola-azul': { escala: 0.34, vel: 0.8 }, 'bola-verde': { escala: 0.34, vel: 0.8 },
  luz: { escala: 0.26, vel: 1, arte: 'bola-de-fogo', cor: 0xffe9a0 } }; // `arte`: reaproveita o desenho de outro, pintado de `cor`
const PROJETIL_DE = { mage: 'bola-de-fogo', rogue: 'flecha', priestess: 'luz', necromancer: 'bola-azul' };
export const aDistancia = (cls) => !!PROJETIL_DE[cls];

// Unidade de luta: sprite e atributos. `alt` é a altura na tela.
export function criarHeroi(scene, cls, x, y, alt = 120) {
  const spr = scene.add.sprite(x, y, `${cls}-idle-1`).setOrigin(0.5, 1).setDepth(y);
  const esc = alt / (HEROIS[cls].porte ?? spr.height);
  spr.play({ key: `${cls}-idle`, startFrame: Math.floor(Math.random() * QUADROS) }); // cada um respira no seu tempo
  spr.setScale(esc);
  if (andaPorPasso(cls)) andarPorDistancia(scene, spr, cls);
  return { cls, heroi: true, vivo: true, nome: HEROIS[cls].nome, spr, alt, esc };
}
export function criarInimigo(scene, tex, x, y, alt = INIMIGOS[tex].alt) {
  const spr = scene.add.sprite(x, y, tex).setOrigin(0.5, 1).setDepth(y);
  const esc = alt / spr.height;
  spr.setScale(esc);
  const u = { tex, heroi: false, vivo: true, nome: INIMIGOS[tex].nome, spr, alt, esc };
  if (!tocarFolha(spr, tex, 'parado', true)) mexerParado(spr, tex, INIMIGOS[tex].base ?? tex);
  respirar(scene, u);
  return u;
}

// Fumaça atrás do herói, na cor do item mais raro que ele veste: só de raro para cima, e rala por causa do celular.
export function auraDeItem(scene, u, veste) {
  const marcas = (r) => RARIDADE[r]?.marcas ?? 0;
  const melhor = Object.values(veste ?? {}).map((i) => i.r).sort((a, b) => marcas(b) - marcas(a))[0];
  const pedras = veste?.arma?.runas?.map((r) => COR_RUNA[r]); // com pedra na arma, a fumaça é da cor dela
  if (marcas(melhor) < 2 && !pedras?.length) return;
  const dy = u.alt * 0.1, qual = pedras?.length ? 'epico' : melhor;
  const f = fumaca(scene, u.spr.x, u.spr.y - dy, qual, u.alt * 0.65, u.alt / 115, pedras?.length ? pedras : undefined).setDepth(u.spr.depth - 0.5);
  f.frequency = 340 - marcas(qual) * 40;
  const parar = () => scene.events.off('update', seguir);
  const seguir = () => {
    f.setPosition(u.spr.x, u.spr.y - dy).setDepth(u.spr.depth - 0.5);
    if (u.vivo) return;
    parar(); f.stop();
    scene.tweens.add({ targets: f, alpha: 0, duration: 500, onComplete: () => f.destroy() });
  };
  scene.events.on('update', seguir);
  scene.events.once('shutdown', parar);
}

// Troca o desenho do slime. Sem nome, volta ao de descanso: parado, ou `u.base` enquanto segura o martelo ou alguém dentro.
export function posar(u, pose = u.base) {
  if (!u.spr.active) return;
  const ms = tocarFolha(u.spr, u.tex, pose || 'parado'); // feito no Synfig
  if (ms) { if (!pose && u.respiro) pararRespiro(u); return ms; }
  if (FOLHAS[u.tex]) u.spr.setOrigin(0.5, 1); // a pose de dano e a de caído são imagens soltas, com os pés na borda
  const k = pose ? `${u.tex}-${pose}` : u.tex;
  const chave = u.spr.scene.textures.exists(k) ? k : `${u.tex}-boca`; // o Azul que se fundiu cospe com a boca dele
  u.spr.stop().setTexture(chave);
  if (u.vivo && pose === u.base) mexerParado(u.spr, chave, INIMIGOS[u.tex].base ?? u.tex); // de descanso, ou segurando o golpe
}
// Respiração: o corpo estica e achata por código.
export function respirar(scene, u) {
  if (!u.spr.scene) return; // sumiu da cena no meio de um pulo
  if (!u.base && temFolha(u.spr, u.tex, 'parado')) return; // o parado do Synfig já respira
  const k = INIMIGOS[u.tex].corpo ? 0 : 0.8; // o goblin e o esqueleto respiram pelos quadros de parado.js; o slime também estica e achata
  u.respiro = scene.tweens.add({ targets: u.spr, scaleX: u.esc * (1 + 0.05 * k), scaleY: u.esc * (1 - 0.06 * k), duration: 620 + Math.random() * 160, yoyo: true, repeat: -1, ease: 'Sine.easeInOut' });
}
export function pararRespiro(u) { u.respiro?.remove(); u.respiro = null; u.spr.setScale(u.esc); }

// Pula até (x, y) achatando na saída e na chegada.
export async function pular(scene, u, x, y, altura = 90, ms = 420, mudo = false) {
  pararRespiro(u);
  const s = u.spr, x0 = s.x, y0 = s.y;
  await tween(scene, { targets: s, scaleX: u.esc * 1.2, scaleY: u.esc * 0.72, duration: 150, ease: 'Quad.easeOut' });
  if (!mudo) tocar(scene, 'pulo', u.alt > 120 ? 0.6 : 0.35);
  s.setScale(u.esc * 0.88, u.esc * 1.16).setDepth(Math.max(y0, y) + 1);
  await new Promise((r) => {
    scene.tweens.addCounter({
      from: 0, to: 1, duration: ms, onComplete: r,
      onUpdate: (t) => { const k = t.getValue(); s.setPosition(x0 + (x - x0) * k, y0 + (y - y0) * k - Math.sin(k * Math.PI) * altura); },
    });
  });
  s.setPosition(x, y).setScale(u.esc * 1.22, u.esc * 0.74);
  scene.tweens.add({ targets: s, scaleX: u.esc, scaleY: u.esc, duration: 180, ease: 'Back.easeOut', onComplete: () => { if (u.vivo && !u.respiro) respirar(scene, u); } });
}

export function numero(scene, x, y, valor, heroi, critico, cor) {
  const t = texto(scene, x, y, String(valor), critico ? 64 : 38, { color: cor ?? (heroi ? '#ff8a70' : critico ? '#ff9a3c' : COR.ouro) }).setDepth(9000);
  scene.tweens.add({ targets: t, y: y - 70, alpha: 0, duration: 900, ease: 'Cubic.easeOut', onComplete: () => t.destroy() });
}

// A queda na folha, com a segunda parte de quem tem. Devolve quanto dura ao todo, em ms; 0 sem folha.
function cair(scene, u) {
  const ms = posar(u, 'caido') || 0;
  if (!ms || !temFolha(u.spr, u.tex, 'caido-chao')) return ms;
  scene.time.delayedCall(ms, () => { if (!u.vivo) posar(u, 'caido-chao'); });
  return ms + TOTAL['caido-chao'];
}

// Tira vida, mostra o número, a reação e a queda.
export async function ferir(scene, u, dano, critico = false, golpe = undefined) { // `golpe`: o do monstro, para o que fura a armadura
  if (!u.vivo) return;
  // `esquiva`: o golpe anunciado do chefe que a Fumaça fez errar (tatico.js); o herói se desvia e nada entra
  if (scene.esquiva && u.heroi) { tocar(scene, 'erra'); await tween(scene, { targets: u.spr, x: u.spr.x - 46, duration: 130, yoyo: true, hold: 90, ease: 'Quad.easeOut' }); return; }
  dano = danoEm(u, dano * (u.sofre?.mult ?? 1) * (1 - (u.barreira ?? 0)), golpe); // `barreira`: a do Esqueleto Mago, enquanto houver esqueleto dele em pé
  u.vida = Math.max(0, u.vida - dano);
  numero(scene, u.spr.x, u.spr.y - u.alt - 10, dano, u.heroi, critico);
  const corpo = !u.heroi && !!INIMIGOS[u.tex]?.corpo; // a obra do posto não é monstro
  const proprio = !u.heroi && SOM_DE[u.tex]; // quem tem som de dano e de queda próprios; o crítico continua valendo com ele de pé
  if (proprio && !(critico && u.vida > 0)) tocar(scene, `${proprio}-${u.vida > 0 ? 'dano' : 'queda'}`);
  else if (!u.estrutura) tocar(scene, critico && !u.heroi ? 'critico' : u.heroi && u.defendendo ? 'defesa' : u.heroi || corpo ? 'tapa' : u.vida > 0 ? 'gosma' : 'poca');
  u.spr.setTintMode(Phaser.TintModes.FILL).setTint(0xffffff);
  scene.time.delayedCall(100, () => { u.spr.clearTint(); u.spr.setTintMode(Phaser.TintModes.MULTIPLY); if (u.heroi && (!u.vivo || u.agiu)) u.spr.setTint(u.vivo ? 0x8a8a9a : 0x666666); });
  if (u.estrutura) { // torre e barricada (torre.js) trocam o próprio desenho: não têm pose de dano nem respiração
    u.vivo = u.vida > 0;
    tocar(scene, 'marreta', 0.5);
    u.estrutura();
    await espera(scene, 380);
    return;
  }
  if (!u.heroi) posar(u, 'dano');
  if (u.vida <= 0) {
    u.vivo = false;
    if (u.heroi) { dispensar(u); u.spr.stop(); u.spr.setAlpha(0.45); } else {
      pararRespiro(u);
      if (corpo) { // cai e some, em vez de achatar como slime
        const queda = u.queda = cair(scene, u), chao = `${u.tex}-caido`;
        // com folha, a queda acaba na imagem de sempre
        if (queda) scene.time.delayedCall(queda, () => { if (!u.vivo && u.spr.active && scene.textures.exists(chao)) u.spr.stop().setTexture(chao).setOrigin(0.5, 1); });
        if (!u.levanta) sumir(scene, u, queda); // quem ainda pode levantar fica no chão: quem decide é turnos.js
      } else if (temFolha(u.spr, u.tex, 'caido')) scene.tweens.add({ targets: u.spr, alpha: 0, delay: cair(scene, u), duration: 220 }); // o slime derrete na folha
      else scene.tweens.add({ targets: u.spr, alpha: 0, scaleY: u.esc * 0.12, scaleX: u.esc * 1.4, duration: 480, ease: 'Quad.easeIn' });
    }
  } else {
    // treme pela origem, e não pelo x, para não brigar com quem estiver em movimento
    scene.tweens.add({ targets: u.spr, originX: 0.44, duration: 45, yoyo: true, repeat: 2, onComplete: () => { u.spr.setOrigin(0.5, 1); if (!u.heroi) posar(u); } });
  }
  await espera(scene, 380);
}

// Acaba o Último favor: o esqueleto do Necromante some, se estiver em campo.
export function dispensar(u) {
  const spr = u.favor?.spr;
  u.favor = null;
  if (spr?.scene) spr.scene.tweens.add({ targets: spr, alpha: 0, duration: 300, onComplete: () => spr.destroy() });
}
export const sumir = (scene, u, queda = 0) => scene.tweens.add({ targets: u.spr, alpha: 0, delay: Math.max(650, queda + 150), duration: 350 }); // a queda longa acaba antes

export function efeito(scene, cls, x, y, k = 1, fx = undefined) { // `fx`: o da magia (FX_MAGIA), no lugar do golpe do herói
  const cfg = fx ? { nome: fx, ...FX_MAGIA[fx] } : EFEITO_DE[cls];
  const e = scene.add.sprite(x, y, `fx-${cfg.nome}-1`).setOrigin(...cfg.origem ?? [0.5, 0.5]).setScale(cfg.escala * k).setDepth(8500).play(`fx-${cfg.nome}`);
  e.once('animationcomplete', () => e.destroy());
  return e;
}
export async function projetil(scene, nome, x0, y0, x1, y1, k = 1) {
  const cfg = PROJETEIS[nome], arte = cfg.arte ?? nome;
  const p = scene.add.sprite(x0, y0, `fx-${arte}-1`).setScale(cfg.escala * k).setDepth(8400).play(`fx-${arte}`);
  if (cfg.cor) p.setTintMode(Phaser.TintModes.FILL).setTint(cfg.cor);
  p.setRotation(Math.atan2(y1 - y0, x1 - x0));
  await tween(scene, { targets: p, x: x1, y: y1, duration: Math.max(140, Math.hypot(x1 - x0, y1 - y0) / cfg.vel) });
  p.destroy();
}

// Bote de adaga do Ladino: a pose agachada, com as duas lâminas, avança e corta duas vezes; o dano entra no segundo corte.
export async function adagar(scene, u, alvo, aoAcertar, avanco, som = null) {
  const { spr } = u, x0 = spr.x, y0 = spr.y, lado = spr.flipX ? -1 : 1;
  const x = alvo.spr.x, y = alvo.spr.y - alvo.alt / 2;
  spr.stop().setTexture('rogue-defend-1').setScale(u.esc);
  await tween(scene, { targets: spr, x: x0 - lado * 14, angle: -9 * lado, duration: 150, ease: 'Quad.easeOut' });
  await tween(scene, { targets: spr, x: x0 + avanco.dx, y: y0 + avanco.dy, angle: 13 * lado, duration: 90, ease: 'Quad.easeIn' });
  if (som) som(); else tocar(scene, 'adaga');
  efeito(scene, 'warrior', x, y, 0.6);
  await espera(scene, 110);
  spr.setTexture('rogue-defend-2');
  await tween(scene, { targets: spr, angle: -7 * lado, duration: 70 });
  if (!som) tocar(scene, 'adaga');
  efeito(scene, 'warrior', x + 12 * lado, y - 10, 0.75);
  await aoAcertar(alvo);
  await tween(scene, { targets: spr, x: x0, y: y0, angle: 0, duration: 130 });
  if (u.vivo) spr.play('rogue-idle');
}

const ACERTO = { mage: 'explosao', rogue: 'flecha-acerta', dwarf: 'martelo', priestess: 'sino-acerta', necromancer: 'explosao' }; // som de quando o golpe chega
// Golpe do herói nos quadros 1 a 6. Mago e Ladino atiram de onde estão; `avanco` faz o corpo a corpo dar o bote.
// `som`: o da magia, no lugar dos dois do ataque comum (lançar e acertar).
export async function golpear(scene, u, alvos, aoAcertar, avanco = null, som = null, fx = undefined) {
  const { spr, cls } = u, noChao = !!FX_MAGIA[fx]?.chao;
  const { esc } = u;
  const x0 = spr.x, y0 = spr.y, lado = spr.flipX ? -1 : 1;
  const q = (n) => spr.setTexture(`${cls}-golpe-${n}`);
  spr.stop(); spr.setScale(esc);
  q(1); await espera(scene, 100);
  q(2); await espera(scene, 110);
  q(3); await espera(scene, 130);
  q(4);
  if (avanco) await tween(scene, { targets: spr, x: x0 + avanco.dx, y: y0 + avanco.dy, duration: 90, ease: 'Quad.easeIn' });
  else await espera(scene, 90);
  q(5);
  if (som) som();
  else if (PROJETIL_DE[cls] || cls === 'warrior' || cls === 'paladin') tocar(scene, { mage: 'fogo', rogue: 'flecha', warrior: 'espada', paladin: 'espada', priestess: 'sino-lanca', necromancer: 'lanterna' }[cls]);
  const emAlguem = alvos.every((a) => a.cls || a.tex); // no tabuleiro a área mira um ponto, e quem desenha o efeito é quem chamou
  if (noChao && emAlguem) efeito(scene, cls, spr.x, spr.y, 1, fx).setDepth(spr.depth - 0.5);
  const golpes = alvos.map(async (a) => {
    const x = a.spr.x, y = a.spr.y - a.alt / 2;
    if (PROJETIL_DE[cls]) await projetil(scene, PROJETIL_DE[cls], spr.x + lado * SAIDA[cls].x * esc, spr.y - SAIDA[cls].y * esc, x, y, u.alt / 122);
    if (noChao) { if (emAlguem) await espera(scene, 480); } // os raios sobem antes de o número aparecer
    else efeito(scene, cls, x, fx ? y : EFEITO_DE[cls].chao ? a.spr.y : y, 1, fx);
    if (ACERTO[cls] && !som) tocar(scene, ACERTO[cls]);
    await aoAcertar(a);
  });
  await espera(scene, 130);
  q(6);
  await Promise.all(golpes);
  if (avanco) await tween(scene, { targets: spr, x: x0, y: y0, duration: 120 });
  await espera(scene, 80);
  if (u.vivo) spr.setScale(u.esc).play(`${cls}-idle`);
}
