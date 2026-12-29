// Peças da mochila e das recompensas: casas de item, abas, botão com ícone e baú. Catálogo: design.html.
import { COR, RARIDADE } from './cores.js';
import { CLASSES, HEROIS, SEM_PECA } from './dados.js';
import { texto, botao } from './interface.js';
import { chapa } from './chapas.js';
import { tocar } from './som.js';
import { MORADORES } from './falas.js';
import { VERSAO } from './versao.js';
import { adiar, adiada, garantir } from './vestido.js';

export const POCOES = ['pocao-vida', 'pocao-forca', 'pocao-protecao', 'pocao-rapidez', 'pocao-mana', 'elixir-grupo', 'brasa-vida'];
export const BAUS = ['bau-madeira', 'bau-ferro', 'bau-forja'];
export const ICONES = ['mochila', 'grupo', 'mapa', 'inicio', 'moeda', 'chave'];
// Casas em volta do boneco, [x, y, largura, altura] a partir do centro dele. `apoio` é a segunda mão: escudo, adaga, orbe ou livro.
// As imagens do nicho e da silhueta entalhada saem de ferramentas/pecas.py, no dobro do tamanho.
export const NICHOS = {
  cabeca: [0, -187, 63, 63], corpo: [-156, -158, 71, 88], pernas: [156, -158, 71, 88], maos: [-156, -56, 71, 71], pes: [156, -56, 71, 71],
  arma: [-156, 106, 88, 204], apoio: [156, 106, 88, 204], amuleto: [76, -187, 63, 63], fivela: [-76, -187, 63, 63],
};
export function carregarPecas(scene) {
  const casas = Object.entries(NICHOS).flatMap(([l, [, , w, h]]) => [`nicho-${w}x${h}`, `gravado-${l}`]);
  for (const k of new Set(['lugar-maos', ...casas, ...POCOES, ...BAUS.flatMap((b) => [b, `${b}-aberto`]), ...ICONES.map((i) => `icone-${i}`)])) scene.load.image(k, `img/pecas/${k}.webp?v=${VERSAO}`);
}

export function caber(im, lado) { return im.setScale(lado / Math.max(im.width, im.height)); }

// Só a cabeça e o peito do retrato (que é o herói de corpo inteiro), para casa pequena continuar legível no celular.
function busto(im, lado) {
  const { width: w, height: h, texture } = im, meio = Math.round(w / 2), alcance = 90;
  let topo = 0; // a primeira linha pintada acima do corpo (lâmina e cajado ficam dos lados)
  for (; topo < h - alcance; topo += 2) if ([-12, -6, 0, 6, 12].some((dx) => im.scene.textures.getPixelAlpha(meio + dx, topo, texture.key) > 40)) break;
  return im.setCrop(meio - alcance / 2, topo, alcance, alcance).setOrigin(0.5, (topo + alcance / 2) / h).setScale(lado / alcance);
}

// Imagem que pode ainda estar vindo (vestido.js): até chegar fica invisível, nunca o quadrado de imagem ausente.
function imagem(scene, x, y, chave, ajustar) {
  const falta = !scene.textures.exists(chave), im = scene.add.image(x, y, falta ? '__DEFAULT' : chave);
  if (!falta) { ajustar(im); return im; }
  garantir(scene.game, chave).then((ok) => { if (ok && im.active) ajustar(im.setTexture(chave).setVisible(true)); });
  return im.setVisible(false);
}

// Casa de item. `raridade` pinta o filete e põe losangos embaixo, para não depender só da cor.
export function casaItem(scene, x, y, { lado = 96, img, qtd, raridade, em = false, vazio, cb, rosto = false } = {}) {
  const ct = scene.add.container(x, y), r = RARIDADE[raridade];
  const f = scene.add.image(0, 0, chapa(scene, lado, lado, img ? 'casa-cheia' : 'casa', r?.cor));
  const m = lado / 2 + 6, c = 17; // realce com os mesmos cantos cortados da chapa
  const cantos = [[-m + c, -m], [m - c, -m], [m, -m + c], [m, m - c], [m - c, m], [-m + c, m], [-m, m - c], [-m, -m + c]].map(([px, py]) => ({ x: px, y: py }));
  const foco = scene.add.graphics().lineStyle(4, COR.ouroN, 1).strokePoints(cantos, true, true).setVisible(false);
  ct.add([f, foco]);
  if (vazio && !img) ct.add(caber(scene.add.image(0, 0, vazio), lado * 0.56)); // silhueta do que cabe ali
  if (img) ct.add(imagem(scene, 0, r ? -3 : 0, img, (im) => (rosto ? busto(im, lado * 0.88) : caber(im, lado * 0.72))));
  if (r) ct.add(losangos(scene, r, lado / 2 - 12));
  if (qtd > 1) ct.add(texto(scene, lado / 2 - 9, lado / 2 - 16, String(qtd), 25).setOrigin(1, 0.5));
  if (em) { // em uso: canto dourado
    const k = lado / 2 - 5, e = scene.add.graphics();
    e.fillStyle(COR.noite, 1).fillTriangle(-k, -k, -k + 36, -k, -k, -k + 36).fillStyle(COR.ouroN, 1).fillTriangle(-k, -k, -k + 30, -k, -k, -k + 30);
    e.lineStyle(4, COR.noite, 1).beginPath().moveTo(-k + 5, -k + 10).lineTo(-k + 9, -k + 14).lineTo(-k + 17, -k + 5).strokePath();
    ct.add(e);
  }
  ct.focar = (v) => { foco.setVisible(v); return ct; };
  if (cb) f.setInteractive({ useHandCursor: true }).on('pointerup', () => { tocar(scene, 'toque', 0.35); cb(ct); });
  return ct;
}

// Ponto dourado de "há coisa melhor".
export const ponto = (scene, x, y) => scene.add.circle(x, y, 9, COR.ouroN).setStrokeStyle(3, COR.noite);

export function losangos(scene, r, py) {
  const g = scene.add.graphics();
  for (let i = 0; i < r.marcas; i++) {
    const px = (i - (r.marcas - 1) / 2) * 13;
    for (const [t, cor] of [[7, COR.noite], [4.5, r.corN]]) g.fillStyle(cor, 1).fillTriangle(px - t, py, px + t, py, px, py - t).fillTriangle(px - t, py, px + t, py, px, py + t);
  }
  return g;
}

// A arte das armas é na diagonal: nas casas altas ela fica em pé. Gira e apara as sobras, uma vez por imagem.
function emPe(scene, chave) {
  const nome = `${chave}-empe`;
  if (scene.textures.exists(nome)) return nome;
  const im = scene.textures.get(chave).getSourceImage(), lado = Math.ceil(Math.hypot(im.width, im.height));
  const c = document.createElement('canvas'); c.width = c.height = lado;
  const g = c.getContext('2d', { willReadFrequently: true });
  g.translate(lado / 2, lado / 2); g.rotate(-Math.PI / 4); g.drawImage(im, -im.width / 2, -im.height / 2);
  const d = g.getImageData(0, 0, lado, lado).data;
  let x0 = lado, y0 = lado, x1 = 0, y1 = 0;
  for (let y = 0; y < lado; y++) for (let x = 0; x < lado; x++) if (d[(y * lado + x) * 4 + 3] > 12) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
  const t = scene.textures.createCanvas(nome, x1 - x0 + 1, y1 - y0 + 1);
  t.getContext().drawImage(c, -x0, -y0);
  t.refresh();
  return nome;
}

// Uma casa do boneco: o nicho, o que está nele (ou a silhueta entalhada) e o filete da raridade.
// `it.apagado`: a arma de duas mãos repetida na segunda casa.
function nichoItem(scene, lugar, it, cb) {
  const [x, y, w, h] = NICHOS[lugar], ct = scene.add.container(x, y), r = RARIDADE[it?.r];
  const f = scene.add.image(0, 0, `nicho-${w}x${h}`).setScale(0.5);
  const foco = scene.add.graphics().lineStyle(4, COR.ouroN, 1).strokeRect(-w / 2 - 4, -h / 2 - 4, w + 8, h + 8).setVisible(false);
  ct.add([f, foco]);
  if (!it) ct.add(scene.add.image(0, 0, `gravado-${lugar}`).setScale(0.5));
  else {
    const chave = it.tipo === 'Armas' && !it.deFrente ? emPe(scene, it.img) : it.img;
    ct.add(imagem(scene, 0, -3, chave, (im) => im.setScale(Math.min((w * 0.8) / im.width, (h * 0.82) / im.height))).setAlpha(it.apagado ? 0.32 : 1));
  }
  if (r) {
    const g = scene.add.graphics();
    for (const [larg, alfa] of [[12, 0.1], [8, 0.16], [4, 0.24], [1.5, 1]]) g.lineStyle(larg, r.corN, alfa).strokeRect(-w / 2 + 7, -h / 2 + 7, w - 14, h - 14);
    ct.add([g, losangos(scene, r, h / 2 - 13)]);
  }
  ct.focar = (v) => { foco.setVisible(v); return ct; };
  // as casas pequenas ganham área de toque até a vizinha (76 de largura: a da cabeça fica a 76 das do amuleto e da fivela)
  const larg = Math.max(w, 76), alto = Math.max(h, 84), sobra = [(larg - w), (alto - h)]; // em px de tela; a imagem do nicho está no dobro
  if (cb) f.setInteractive({ hitArea: new Phaser.Geom.Rectangle(-sobra[0], -sobra[1], larg * 2, alto * 2), hitAreaCallback: Phaser.Geom.Rectangle.Contains, useHandCursor: true }).on('pointerup', () => { tocar(scene, 'toque', 0.35); cb(ct); });
  return ct;
}

// Camadas do boneco, de baixo para cima. As peças têm todas o mesmo tamanho e já saem alinhadas de ferramentas/vestir.py.
const CAMADAS = ['forro-pernas', 'forro-corpo', 'pes', 'pernas', 'corpo', 'maos', 'cabeca'];
const vestida = (cls, camada, n) => `${cls}-${camada}-${n}`;
export function carregarRoupas(scene, roupas, cedo = () => true) {
  const pedir = (k, ja = true) => { const url = `img/vestir/${k}.webp?v=${VERSAO}`; if (ja) scene.load.image(k, url); else adiar(k, url); };
  // da Sacerdotisa, do Necromante e do Paladino não há roupa de baixo à parte
  const falta = (cls, c) => SEM_PECA[cls]?.includes(c) || (['priestess', 'necromancer', 'paladin'].includes(cls) && c.startsWith('forro-'));
  for (const cls of CLASSES) for (const c of CAMADAS) if (!falta(cls, c)) pedir(vestida(cls, c, 1));
  for (const { de, lugar, n } of roupas) {
    const ja = cedo(`${de}-${lugar}-${n}`);
    pedir(vestida(de, lugar, n), ja); pedir(`icone-${vestida(de, lugar, n)}`, ja);
    if (lugar === 'pernas' && !falta(de, 'forro-pernas')) pedir(vestida(de, 'forro-pernas', n), ja);
  }
}

// As mãos do boneco, em px da folha das roupas: a da arma (à esquerda na tela) e a outra.
const MAOS = { warrior: [[37, 180], [148, 176]], mage: [[42, 178], [146, 174]], rogue: [[36, 176], [147, 175]], dwarf: [[40, 167], [165, 165]], priestess: [[68, 171], [160, 168]], necromancer: [[72, 172], [157, 172]], paladin: [[60, 170], [162, 163]] };
// Como cada tipo é segurado: `lado` é o maior lado da arte, `punho` o ponto dela na mão (0 a 1), `ponta` para onde aponta na mão da
// arma, em graus (0 = direita, 90 = cima; na outra mão é o espelho), `dx`/`dy` o deslocamento. `frente`: por cima do corpo.
// `manto`: por cima do corpo também, com a mão pintada de novo por cima do cabo; atrás, o manto do Mago escondia o cajado e a varinha.
const SEGURA = {
  warrior: { lado: 92, punho: [0.17, 0.83], ponta: -118 }, dwarf: { lado: 82, punho: [0.27, 0.73], ponta: -112 }, adaga: { lado: 58, punho: [0.2, 0.8], ponta: -118 },
  mage: { lado: 146, punho: [0.4, 0.6], ponta: 93, dx: -7, manto: true }, priestess: { lado: 138, punho: [0.4, 0.6], ponta: 93, dx: -7 }, necromancer: { lado: 150, punho: [0.17, 0.45], ponta: 45, manto: true, arte: '-mao' }, varinha: { lado: 82, punho: [0.22, 0.78], ponta: 128, dx: -5, manto: true },
  rogue: { lado: 132, punho: [0.5, 0.5], ponta: 100 },
  escudo: { lado: 100, frente: true, dx: -2, dy: -10 }, orbe: { lado: 46, frente: true, dx: 2, dy: -12 }, livro: { lado: 54, frente: true, dx: 0, dy: 6 },
};

// A arma e a segunda mão no boneco, com a mesma arte da mochila. Arma de duas mãos é uma peça só (a cópia `apagado` não entra).
function nasMaos(scene, cls, equipado) {
  return ['arma', 'apoio'].flatMap((lugar, k) => {
    const it = equipado[lugar], como = it && !it.apagado && SEGURA[it.img.split('-')[1]];
    const arte = como && it.img + (como.arte ?? ''); // a lanterna em pé é outra arte: girada, a pendurada ficaria torta
    if (!como || !scene.textures.exists(arte)) return [];
    const [mx, my] = MAOS[cls][k], espelho = k === 1 && !como.frente;
    const im = scene.add.image(mx - 95 + (como.dx ?? 0), my - 290 + (como.dy ?? 0), arte).setData('frente', !!como.frente).setData('mao', (como.manto || (cls === 'paladin' && !como.frente)) && [mx, my]); // a capa do Paladino também esconderia a espada
    im.setScale(como.lado / Math.max(im.width, im.height));
    if (como.punho) im.setOrigin(espelho ? 1 - como.punho[0] : como.punho[0], como.punho[1]).setFlipX(espelho).setAngle(espelho ? como.ponta - 45 : 45 - como.ponta);
    return [im];
  });
}

// O boneco: o herói de frente, com a roupa de baixo e só as peças equipadas por cima, e as casas de equipar em volta.
// `equipado`: { lugar: { n, img, r, tipo, deFrente, apagado } }. `lugares`: quais casas aparecem (amuleto e anel ainda não têm casa).
// A fumaça em volta segue o item mais raro. Tocar num lugar chama `cb(lugar, casa)`.
export function boneco(scene, x, y, { cls, equipado = {}, alt = 285, lugares = Object.keys(NICHOS), cb }) {
  const ct = scene.add.container(x, y), casas = {}, corpo = scene.add.container(0, alt / 2 - 10), chao = alt / 2 - 16;
  const melhor = Object.values(equipado).filter(Boolean).map((i) => i.r).sort((a, b) => (RARIDADE[b]?.marcas ?? 0) - (RARIDADE[a]?.marcas ?? 0))[0];
  const rara = RARIDADE[melhor]?.marcas > 1;
  const luz = scene.add.graphics(), cor = rara ? RARIDADE[melhor].corN : COR.brasa;
  for (const [r, alfa] of [[118, 0.05], [92, 0.06], [64, 0.08]]) luz.fillStyle(cor, alfa).fillEllipse(0, chao, r * 2, r * 0.5);
  const camadas = CAMADAS.map((c) => [c, c === 'forro-corpo' ? 1 : equipado[c.replace('forro-', '')]?.n ?? 1])
    .map(([c, n]) => vestida(cls, c, n)).filter((k) => scene.textures.exists(k) || adiada(k))
    .map((k) => imagem(scene, 0, 0, k, (im) => im.setOrigin(0.5, 1)).setData('chave', k));
  // todas as camadas têm a mesma altura; a do conjunto 1 vem sempre na abertura, e a vestida pode ainda estar vindo
  corpo.add(camadas).setScale(alt / scene.textures.get(vestida(cls, 'corpo', 1)).getSourceImage().height);
  const maos = nasMaos(scene, cls, equipado); // o cabo passa por trás da mão; escudo, orbe e livro vão na frente
  maos.forEach((im) => {
    const mao = im.getData('mao');
    if (!im.getData('frente') && !mao) return corpo.addAt(im, 0);
    corpo.add(im);
    if (!mao) return;
    const tronco = camadas.find((c) => c.getData('chave').startsWith(`${cls}-corpo-`));
    corpo.add(imagem(scene, 0, 0, tronco.getData('chave'), (t) => t.setOrigin(0.5, 1).setCrop(mao[0] - 9, mao[1] - 10, 18, 20)));
  });
  ct.add(rara ? [luz, fumaca(scene, 0, chao - 30, melhor, 210, 1.7), corpo, fumaca(scene, 0, chao + 4, melhor, 170, 0.8)] : [luz, corpo]);
  for (const l of Object.keys(NICHOS)) {
    if (!lugares.includes(l)) continue;
    casas[l] = nichoItem(scene, l, equipado[l], (c) => cb?.(l, c));
    ct.add(casas[l]);
  }
  // clarão ao vestir
  ct.brilhar = () => {
    camadas.forEach((im) => im.setTintMode(Phaser.TintModes.FILL).setTint(0xffe3a0));
    scene.time.delayedCall(110, () => camadas.forEach((im) => im.active && im.clearTint().setTintMode(Phaser.TintModes.MULTIPLY)));
  };
  return Object.assign(ct, { casas, camadas, maos });
}

// Abas lado a lado a partir de (x, y), pelo canto esquerdo. Tocar chama `cb(indice)`.
export function abas(scene, x, y, nomes, cb, { larg = 150, alt = 56, ativa = 0 } = {}) {
  const lista = nomes.map((n, i) => {
    const px = x + larg / 2 + i * (larg + 6), f = scene.add.image(px, y, chapa(scene, larg, alt, 'aba')), t = texto(scene, px, y, n, 26);
    const alto = Math.max(84, f.height); // como nos botões: no iPhone deitado, 60 px do jogo dão menos de 35 na tela
    f.setInteractive({ hitArea: new Phaser.Geom.Rectangle(0, (f.height - alto) / 2, f.width, alto), hitAreaCallback: Phaser.Geom.Rectangle.Contains, useHandCursor: true })
      .on('pointerup', () => { tocar(scene, 'toque', 0.35); escolher(i); cb(i); });
    return { f, t };
  });
  function escolher(k) {
    lista.forEach(({ f, t }, i) => { f.setTexture(chapa(scene, larg, alt, i === k ? 'aba-ativa' : 'aba')); t.setColor(i === k ? COR.ouro : COR.osso).setAlpha(i === k ? 1 : 0.75); });
  }
  escolher(ativa);
  return { escolher };
}

export function botaoIcone(scene, x, y, icone, cb, { lado = 76, ...opc } = {}) {
  const b = botao(scene, x, y, lado, lado, '', cb, opc);
  b.add(caber(scene.add.image(0, 0, `icone-${icone}`), lado * 0.62));
  return b;
}

// Moedas ou chaves: ícone e quantidade.
export function contador(scene, x, y, icone, n) {
  return scene.add.container(x, y, [caber(scene.add.image(0, 0, `icone-${icone}`), 40), texto(scene, 30, 0, String(n), 30, { color: COR.ouro }).setOrigin(0, 0.5)]);
}

const LINHAS = 5; // mais que isso cobre o jogo no celular; do resto fica só a quantidade
// As missões em curso, uma por linha: nome, quanto já se fez e, menor, quem pediu e a cidade; em dourado, e na frente, a que é só entregar. Fica presa na tela.
export function acompanhar(scene, lista, y = 108) {
  const pronta = (m) => m.feito >= m.total, { regioes } = scene.cache.json.get('mapa');
  const quem = (m) => `${(MORADORES[m.quem] ?? HEROIS[m.quem]).nome}, ${regioes.find((r) => r.id === m.de).nome}`; // sem ser morador, é herói que chega depois
  const linhas = [...lista].sort((a, b) => pronta(b) - pronta(a)).map((m) => [`${m.nome} ${m.feito}/${m.total}`, pronta(m), quem(m)]);
  if (linhas.length > LINHAS) linhas.splice(LINHAS - 1, linhas.length, [`+${linhas.length - LINHAS + 1}`, false]);
  const por = (x, i, t, tam, color) => texto(scene, x, y + i * 30, t, tam, { color, strokeThickness: 5 }).setOrigin(0, 0.5).setScrollFactor(0).setDepth(7000);
  return linhas.flatMap(([t, ouro, dono], i) => {
    const nome = por(24, i, t, 23, ouro ? COR.ouro : COR.osso);
    return dono ? [nome, por(36 + nome.width, i, dono, 20, '#ddd0bf')] : [nome];
  });
}

// Texturas da fumaça, da fagulha e dos raios de luz, desenhadas uma vez.
export function texturasFumaca(scene) {
  const nova = (k, w, h, f) => { if (scene.textures.exists(k)) return; const t = scene.textures.createCanvas(k, w, h); f(t.getContext()); t.refresh(); };
  const bola = (g, x, y, r, a) => { const d = g.createRadialGradient(x, y, 0, x, y, r); d.addColorStop(0, `rgba(255,255,255,${a})`); d.addColorStop(0.55, `rgba(255,255,255,${a * 0.6})`); d.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = d; g.fillRect(0, 0, 96, 96); };
  nova('fx-fumaca', 96, 96, (g) => { for (const [x, y, r] of [[48, 52, 38], [30, 44, 24], [64, 40, 27], [46, 28, 21], [68, 60, 20]]) bola(g, x, y, r, 0.55); });
  nova('fx-fagulha', 16, 16, (g) => { const d = g.createRadialGradient(8, 8, 0, 8, 8, 8); d.addColorStop(0, '#fff'); d.addColorStop(0.35, '#fff'); d.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = d; g.fillRect(0, 0, 16, 16); });
  nova('fx-raios', 256, 256, (g) => {
    const d = g.createRadialGradient(128, 128, 0, 128, 128, 126); d.addColorStop(0, 'rgba(255,255,255,.9)'); d.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = d;
    for (let k = 0; k < 10; k++) { const a = k * Math.PI / 5, m = k % 2 ? 0.09 : 0.15; g.beginPath(); g.moveTo(128, 128); g.lineTo(128 + 128 * Math.cos(a - m), 128 + 128 * Math.sin(a - m)); g.lineTo(128 + 128 * Math.cos(a + m), 128 + 128 * Math.sin(a + m)); g.fill(); }
  });
}

// Fumaça contínua na cor da raridade: quanto mais raro, mais densa. `larg`: largura de onde ela sai.
export function fumaca(scene, x, y, raridade, larg = 80, k = 1, cor) {
  texturasFumaca(scene);
  const r = RARIDADE[raridade];
  return scene.add.particles(x, y, 'fx-fumaca', {
    x: { min: -larg / 2, max: larg / 2 }, speedY: { min: -72 * k, max: -34 * k }, speedX: { min: -9, max: 9 }, rotate: { min: 0, max: 360 },
    scale: { start: 0.35 * k, end: (0.9 + r.marcas * 0.1) * k }, alpha: { start: 0.3 + r.marcas * 0.14, end: 0 }, tint: cor ?? r.fumaca, lifespan: 1900, frequency: 260 - r.marcas * 50, advance: 1900,
  });
}

// Baú que espera soltando fumaça na cor do que tem dentro. Ao toque: treme cada vez mais, estoura e chama `aoAbrir`.
export function bau(scene, x, y, tipo, alt, { raridade = 'comum', aoAbrir } = {}) {
  texturasFumaca(scene);
  const r = RARIDADE[raridade], n = r.marcas, ct = scene.add.container(x, y);
  const im = scene.add.image(0, 0, tipo).setOrigin(0.5, 1), esc = alt / im.height, larg = im.width * esc;
  im.setScale(esc).setInteractive({ useHandCursor: true });
  const raios = scene.add.image(0, -alt * 0.75, 'fx-raios').setTint(r.fumaca[0]).setBlendMode('ADD').setAlpha(0);
  const atras = fumaca(scene, 0, -alt * 0.72, raridade, larg * 0.9), frente = fumaca(scene, 0, -alt * 0.58, raridade, larg * 0.6, 0.6);
  const estouro = scene.add.particles(0, -alt * 0.6, 'fx-fumaca', {
    angle: { min: 180, max: 360 }, speed: { min: 50, max: 130 + n * 35 }, rotate: { min: 0, max: 360 }, scale: { start: 0.4, end: 1.3 + n * 0.12 }, alpha: { start: 0.95, end: 0 }, tint: r.fumaca, lifespan: { min: 700, max: 1300 }, emitting: false,
  });
  const fagulhas = scene.add.particles(0, -alt * 0.65, 'fx-fagulha', {
    angle: { min: 215, max: 325 }, speed: { min: 140, max: 260 + n * 60 }, gravityY: 420, scale: { start: 0.9, end: 0 }, tint: [r.fumaca[0], 0xffe3a0], lifespan: { min: 600, max: 1200 }, blendMode: 'ADD', emitting: false,
  });
  ct.add([raios, atras, im, frente, estouro, fagulhas]);
  const espera = scene.tweens.add({ targets: im, scaleY: esc * 1.035, scaleX: esc * 0.985, duration: 700, yoyo: true, repeat: -1, ease: 'Sine.easeInOut' });
  ct.fechado = true;
  ct.abrir = () => {
    if (!ct.fechado) return;
    ct.fechado = false;
    im.disableInteractive();
    espera.remove(); im.setScale(esc);
    frente.setFrequency(45);
    const passos = 5 + n * 2; // o mais raro demora mais a abrir
    const tremer = (i) => {
      if (i < passos) {
        const f = (i + 1) / passos;
        if (i % 2 === 0) tocar(scene, 'martelo', 0.15 + 0.3 * f);
        scene.tweens.add({ targets: im, angle: (i % 2 ? 1 : -1) * (1.5 + 4 * f), y: -7 * f, duration: 55, yoyo: true, onComplete: () => tremer(i + 1) });
        return;
      }
      frente.stop();
      im.setAngle(0).setY(0).setTexture(`${tipo}-aberto`).setScale(esc * 1.18, esc * 0.8);
      scene.tweens.add({ targets: im, scaleX: esc, scaleY: esc, duration: 420, ease: 'Back.easeOut' });
      estouro.explode(8 + n * 6); fagulhas.explode(6 + n * 8);
      tocar(scene, 'item'); if (n > 2) tocar(scene, 'explosao', 0.35);
      if (n > 3) scene.cameras.main.shake(200, 0.005);
      raios.setScale(0.2);
      scene.tweens.add({ targets: raios, alpha: 0.2 + n * 0.13, scale: 0.8 + n * 0.2, duration: 350, ease: 'Quad.easeOut' });
      scene.tweens.add({ targets: raios, angle: 360, duration: 14000, repeat: -1 });
      aoAbrir?.();
    };
    tremer(0);
  };
  im.once('pointerup', ct.abrir);
  return ct;
}
