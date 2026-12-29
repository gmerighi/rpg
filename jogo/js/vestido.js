// O herói na luta e no mapa com a roupa da mochila: monta cada pose empilhando as peças equipadas e desenha o resultado
// nas texturas que o resto do jogo já usa (`<herói>-idle-1`, `-golpe-3`, `retrato-<herói>`...). Peças: ferramentas/recortar_roupas.py.
import { CLASSES, SEM_PECA } from './dados.js';
import { ITENS, ROUPAS, ARMA_INICIAL, cabeEm } from './itens.js';
import { jogo, quandoVestir } from './progresso.js';
import { VERSAO } from './versao.js';
import { fazerParado, quadrosParado } from './parado.js';
import { andaPorPasso, prepararPasso, recolherPasso, fazerPasso } from './passo.js';

// Lugar de cada pose na folha de peças, o mesmo de folha_roupas.py: 5 por linha, pés no meio de baixo da célula.
const K = 0.6, LARG = 1613, ALT = 907;
const pes = (i) => [((i % 5) * 537 + 268) * K, (Math.floor(i / 5) * 504 + 480) * K + 2];
const POSES = ['idle-1', 'idle-2', 'walk-1', 'walk-2', 'walk-3', 'golpe-1', 'golpe-2', 'golpe-3', 'golpe-4', 'golpe-5', 'golpe-6', 'defend-1', 'defend-2'];
// [largura, altura] da pose parada e da de golpe, em px: a altura da parada define a escala do herói na tela
const TELA = { warrior: [[214, 209], [256, 246]], mage: [[211, 202], [234, 259]], rogue: [[190, 211], [195, 216]], dwarf: [[198, 202], [257, 259]], priestess: [[204, 208], [224, 260]], necromancer: [[190, 216], [240, 270]], paladin: [[214, 209], [256, 246]] };
const ORDEM = ['pernas', 'pes', 'corpo', 'cabeca', 'maos', 'arma']; // de baixo para cima
// Braço livre emprestado da pose walk-1 para as poses em que o braço só existia atrás do escudo (apagado da folha de arma).
// `forma`: o braço, em px a partir dos pés; pose -> [dx, dy, apagar o que estava no lugar (senão entra por trás do corpo)].
// O mesmo de ferramentas/segunda_mao_vestida.py.
const BRACO = {
  warrior: { forma: [[19, -151], [34, -150], [49, -124], [67, -94], [64, -72], [46, -72], [38, -92], [27, -108], [19, -126]],
    poses: { 0: [-5, 0, true], 1: [-6, 0, true], 11: [-3, 9, false], 12: [-5, 10, false] } },
  dwarf: { forma: [[31, -137], [46, -135], [58, -116], [70, -100], [80, -72], [73, -52], [54, -53], [44, -80], [35, -94], [29, -115]],
    poses: { 0: [-11, 1, true], 1: [-8, 0, true], 3: [-4, -1, true], 4: [-6, 2, true] },
    // na defesa falta também a ombreira e um lado do peito: vêm inteiros, por trás da barba, das peças soltas de walk-1.
    // `contorno`: a beira direita do peito, que era o traço junto ao escudo e sai
    defesa: { forma: [[8, -162], [52, -162], [78, -130], [88, -100], [90, -72], [73, -50], [54, -52], [44, -78], [36, -90], [8, -94]],
      contorno: [[22, -122], [54, -122], [54, -84], [22, -84]], poses: { 11: [-11, 13], 12: [-21, 14] } } },
};
// o Paladino foi desenhado sobre o boneco do Guerreiro: o mesmo braço emprestado
BRACO.paladin = BRACO.warrior;
// A folha da segunda mão leva o nome do item: escudo-5, orbe, warrior-1...
const nomeApoio = (id) => ITENS[id].img.replace('arma-', '');

function emprestarBraco(folha, f, cls) {
  if (!BRACO[cls]) return;
  const { forma, poses } = BRACO[cls], original = document.createElement('canvas');
  original.width = LARG; original.height = ALT;
  original.getContext('2d').drawImage(folha, 0, 0);
  const trilha = (x, y) => { f.beginPath(); for (const [a, b] of forma) f.lineTo(x + a, y + b); f.closePath(); };
  const [x0, y0] = pes(2).map(Math.round);
  for (const [i, [dx, dy, apagar]] of Object.entries(poses)) {
    const [x, y] = pes(Number(i)).map(Math.round);
    f.save();
    trilha(x + dx, y + dy);
    f.clip();
    if (apagar) f.clearRect(0, 0, LARG, ALT);
    else f.globalCompositeOperation = 'destination-over';
    f.drawImage(original, x + dx - x0, y + dy - y0);
    f.restore();
  }
  original.width = original.height = 0;
}

// Tira do peito da defesa o traço escuro da beira, antes de a cabeça entrar por cima.
function tirarContorno(f, cls) {
  const d = BRACO[cls]?.defesa;
  if (!d) return;
  const xs = d.contorno.map(([a]) => a), ys = d.contorno.map(([, b]) => b), x0 = Math.min(...xs), y0 = Math.min(...ys), w = Math.max(...xs) - x0, h = Math.max(...ys) - y0;
  for (const [i, [dx, dy]] of Object.entries(d.poses)) {
    const [x, y] = pes(Number(i)).map(Math.round), im = f.getImageData(x + x0 + dx, y + y0 + dy, w, h), p = im.data;
    for (let l = 0; l < h; l++) {
      let c = w - 1;
      while (c >= 0 && p[(l * w + c) * 4 + 3] < 40) c--;
      for (let n = 0; n < 5 && c >= 0; n++, c--) {
        const o = (l * w + c) * 4;
        if (p[o + 3] > 200 && p[o] + p[o + 1] + p[o + 2] > 200) break;
        p[o + 3] = 0;
      }
    }
    f.putImageData(im, x + x0 + dx, y + y0 + dy);
  }
}
function emprestarOmbro(f, cls, passo) {
  const d = BRACO[cls]?.defesa;
  if (!d || !passo) return;
  for (const [i, [dx, dy]] of Object.entries(d.poses)) {
    const [x, y] = pes(Number(i)).map(Math.round);
    f.save();
    f.beginPath(); for (const [a, b] of d.forma) f.lineTo(x + dx + a, y + dy + b); f.clip();
    f.globalCompositeOperation = 'destination-over';
    for (const l of ['maosAndando', 'corpoAndando']) f.drawImage(passo.em(l), Math.round(x + dx - passo.w / 2), Math.round(y + dy - passo.h));
    f.restore();
  }
}
// O casaco do Paladino (corpo 1) com manopla de outra roupa: os pedaços de cima dela são a malha do braço, que só combina com
// armadura e no casaco vira bloco escuro. Fica a manga do casaco (maos-1) e, por cima, só o antebraço com a mão da manopla:
// as manchas grandes e altas da folha (a capa, que também vem nela ao andar, começa abaixo de -90 dos pés).
const MANOPLA = { area: 450, topo: -90 };
function sobAManga(manopla, manga) {
  const c = document.createElement('canvas');
  c.width = LARG; c.height = ALT;
  const g = c.getContext('2d', { willReadFrequently: true });
  g.drawImage(manopla, 0, 0);
  const im = g.getImageData(0, 0, LARG, ALT), d = im.data, visto = new Uint8Array(LARG * ALT);
  const chaos = [...Array(POSES.length)].map((_, i) => pes(i)[1]);
  for (let s = 0; s < LARG * ALT; s++) {
    if (visto[s] || !d[s * 4 + 3]) continue;
    const mancha = [s];
    visto[s] = 1;
    for (let n = 0; n < mancha.length; n++) {
      const i = mancha[n], x = i % LARG;
      for (const j of [x && i - 1, x < LARG - 1 && i + 1, i - LARG, i + LARG]) if (j !== false && j >= 0 && j < LARG * ALT && !visto[j] && d[j * 4 + 3]) { visto[j] = 1; mancha.push(j); }
    }
    const alto = Math.floor(s / LARG), topo = alto - chaos.find((y) => y > alto); // a primeira mancha achada é o alto dela
    if (mancha.length < MANOPLA.area || !(topo < MANOPLA.topo)) for (const i of mancha) d[i * 4 + 3] = 0;
  }
  g.putImageData(im, 0, 0);
  g.globalCompositeOperation = 'destination-over';
  g.drawImage(manga, 0, 0);
  return c;
}
const chaveDe = (cls, lugar, n) => `vestido-${cls}-${lugar}-${n}`;
const semPeca = (cls, lugar) => !!SEM_PECA[cls]?.includes(lugar);
// A folha da arma na mão leva o nome do item (`1`, `5`, `10`, `duas`, `varinha-1`...): ferramentas/arma_vestida.py
const nomeArma = (id) => ITENS[id].img.replace('arma-', '').replace(`${ITENS[id].de}-`, ''); // a do Guerreiro também vale no Paladino
const pecaDe = (cls, lugar, veste) => (lugar === 'arma' ? chaveDe(cls, 'punho', nomeArma(veste.arma?.id ?? ARMA_INICIAL[cls])) : chaveDe(cls, lugar, ITENS[veste[lugar]?.id]?.n ?? 1));

// ---- o que fica para depois do título ----
// Na abertura vem o que não tem nível ou vai até o 10, mais o que os heróis vestem ou têm na bolsa. O resto é baixado em segundo plano,
// e quem precisar antes de chegar pede aqui: `garantir` é o único lugar que busca a peça que falta.
const adiados = new Map(); // chave -> [endereço, 'binario' ou 'imagem']
const buscando = new Map();
const PRAZO = 20000; // pedido pendurado não prende ninguém: passa a contar como falta, e a próxima chamada tenta de novo
export function naAbertura() {
  const tem = new Set([...CLASSES.flatMap((c) => Object.values(jogo.veste[c])), ...jogo.bolsa].map((i) => i.id));
  return (id) => !(ITENS[id].n > 10) || tem.has(id);
}
export const adiar = (chave, url, tipo = 'imagem') => adiados.set(chave, [url, tipo]);
export const adiada = (chave) => adiados.has(chave);
const chegou = (game, chave) => game.textures.exists(chave) || game.cache.binary.exists(chave);
// Promessa de true com o arquivo na memória; false se não veio (sem internet): a próxima chamada tenta de novo.
export function garantir(game, chave) {
  if (chegou(game, chave)) return Promise.resolve(true);
  if (!adiados.has(chave)) return Promise.resolve(false);
  if (!buscando.has(chave)) {
    const [url, tipo] = adiados.get(chave);
    const pedido = tipo === 'binario'
      ? fetch(url).then((r) => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }).then((b) => { game.cache.binary.add(chave, b); })
      : new Promise((ok, falha) => { const im = new Image(); im.onload = () => { if (!game.textures.exists(chave)) game.textures.addImage(chave, im); ok(); }; im.onerror = falha; im.src = url; });
    const prazo = new Promise((ok) => { setTimeout(ok, PRAZO, false); });
    buscando.set(chave, Promise.race([pedido.then(() => true, () => false), prazo]).finally(() => buscando.delete(chave)));
  }
  return buscando.get(chave);
}
// Tudo o que ficou para depois, poucos pedidos por vez, sem prender a troca de tela. No fim, veste quem estava esperando uma peça
// e diz se veio tudo.
export async function baixarResto(game, juntos = 3) {
  const falta = [...adiados.keys()];
  await Promise.all(Array.from({ length: juntos }, async () => { while (falta.length) await garantir(game, falta.shift()); }));
  await Promise.all(CLASSES.map((c) => vestir(game, c)));
  return [...adiados.keys()].every((k) => chegou(game, k));
}

// Ficam guardadas como arquivo, e não como textura: abertas, as folhas não caberiam na memória do celular.
export function carregarVestido(scene, cedo = () => true) {
  const pedir = (cls, lugar, n, ja = true) => {
    const chave = chaveDe(cls, lugar, n), url = `img/vestido/${cls}-${lugar}-${n}.webp?v=${VERSAO}`;
    if (ja) scene.load.binary(chave, url); else adiar(chave, url, 'binario');
  };
  for (const c of CLASSES) for (const l of ORDEM) if (l !== 'arma' && !semPeca(c, l)) pedir(c, l, 1);
  for (const c of CLASSES) for (const id of Object.keys(ITENS)) if (cabeEm(id, c, 'arma')) pedir(c, 'punho', nomeArma(id), cedo(id));
  for (const { de, lugar, n } of ROUPAS) pedir(de, lugar, n, cedo(`${de}-${lugar}-${n}`));
  const apoios = new Map(); // `herói folha` -> algum item que a usa já é da abertura
  for (const c of CLASSES) for (const id of Object.keys(ITENS)) if (cabeEm(id, c, 'apoio')) apoios.set(`${c} ${nomeApoio(id)}`, apoios.get(`${c} ${nomeApoio(id)}`) || cedo(id));
  for (const [a, ja] of apoios) { const [c, n] = a.split(' '); pedir(c, 'apoio', n, ja); }
}

// Cria as texturas vazias (as animações precisam delas) e veste todos. A promessa termina com os heróis desenhados.
export function prepararVestido(scene) {
  const { textures } = scene;
  for (const c of CLASSES) {
    for (const p of POSES) textures.createCanvas(`${c}-${p}`, ...TELA[c][p.startsWith('golpe') ? 1 : 0]);
    textures.createCanvas(`retrato-${c}`, ...TELA[c][0]);
  }
  for (const c of CLASSES) for (const { key } of quadrosParado(`${c}-idle-1`)) textures.createCanvas(key, ...TELA[c][0]);
  for (const c of CLASSES.filter(andaPorPasso)) prepararPasso(textures, c, ...TELA[c][0]);
  const { game } = scene;
  quandoVestir((cls) => { for (const c of cls ? [cls] : CLASSES) vestir(game, c); });
  return Promise.all(CLASSES.map((c) => vestir(game, c)));
}

let fila = Promise.resolve();
const pronto = {}; // o que cada herói tem desenhado, para não refazer à toa
// A espera pelo arquivo é fora da fila: a peça que demora de um herói não segura os outros.
export async function vestir(game, cls) {
  await Promise.all(pecasDe(cls).pecas.map((k) => garantir(game, k)));
  return (fila = fila.then(() => montar(game, cls)).catch((e) => console.error('roupa', cls, e)));
}
function pecasDe(cls) {
  const veste = jogo.veste[cls];
  const pecas = ORDEM.filter((l) => !semPeca(cls, l)).map((l) => pecaDe(cls, l, veste));
  // a segunda mão só existe com item nela e arma de uma mão na outra; entra antes da arma
  const apoio = veste.apoio && !ITENS[veste.arma?.id]?.duas ? chaveDe(cls, 'apoio', nomeApoio(veste.apoio.id)) : null;
  if (apoio) pecas.splice(-1, 0, apoio);
  return { pecas, apoio };
}

async function montar(game, cls) {
  const { textures, cache } = game;
  const { pecas, apoio } = pecasDe(cls);
  if (pronto[cls] === pecas.join()) return;
  // sem o arquivo (sem internet), o herói segue como estava desenhado; `baixarResto` tenta de novo
  if (!pecas.every((k) => cache.binary.exists(k))) return;
  const folha = document.createElement('canvas');
  folha.width = LARG; folha.height = ALT;
  const f = folha.getContext('2d');
  const passo = recolherPasso(cls, ...TELA[cls][0], pes);
  for (const [n, k] of pecas.entries()) {
    if (n === pecas.length - (apoio ? 2 : 1)) { emprestarBraco(folha, f, cls); emprestarOmbro(f, cls, passo); } // com o corpo pronto e antes do que vai nas mãos
    const abrir = (chave) => createImageBitmap(new Blob([cache.binary.get(chave)], { type: 'image/webp' }));
    let im = await abrir(k);
    const [, , lugar, nivel] = k.split('-');
    if (cls === 'paladin' && lugar === 'maos' && nivel !== '1' && pecas.includes(chaveDe(cls, 'corpo', 1))) {
      const manga = await abrir(chaveDe(cls, 'maos', 1)), junto = sobAManga(im, manga);
      im.close(); manga.close();
      im = await createImageBitmap(junto);
      junto.width = junto.height = 0;
    }
    f.drawImage(im, 0, 0);
    passo?.peca(lugar, im, Number(nivel));
    if (lugar === 'corpo') tirarContorno(f, cls);
    im.close();
  }
  const copiar = (chave, i) => {
    const t = textures.get(chave), { width: w, height: h } = t, [x, y] = pes(i), g = t.getContext();
    g.clearRect(0, 0, w, h);
    g.drawImage(folha, Math.round(x - w / 2), Math.round(y - h), w, h, 0, 0, w, h);
    t.refresh();
  };
  POSES.forEach((p, i) => copiar(`${cls}-${p}`, i));
  copiar(`retrato-${cls}`, 0);
  fazerParado(textures, `${cls}-idle-1`, cls);
  folha.width = folha.height = 0; // devolve a memória na hora: o Safari demora a soltar
  if (passo) {
    await new Promise((ok) => setTimeout(ok, 0)); // deixa a tela desenhar no meio: o andar é quase metade do trabalho
    if (BRACO[cls]) { // o mesmo braço emprestado da pose parada, agora no corpo solto
      const { forma, poses } = BRACO[cls], [dx, dy] = poses[0], { w, h } = passo;
      for (const lugar of ['corpo', 'maos']) {
        const g = passo.em(lugar).getContext('2d');
        g.save(); g.beginPath();
        for (const [a, b] of forma) g.lineTo(w / 2 + dx + a, h + dy + b);
        g.clip(); g.clearRect(0, 0, w, h); g.drawImage(passo.em(`${lugar}Andando`), dx, dy); g.restore();
      }
    }
    fazerPasso(textures, cls, passo);
  }
  pronto[cls] = pecas.join();
}
