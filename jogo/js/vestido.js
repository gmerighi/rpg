// O herói na luta e no mapa com a roupa da mochila: monta cada pose empilhando as peças equipadas e desenha o resultado
// nas texturas que o resto do jogo já usa (`<herói>-idle-1`, `-golpe-3`, `retrato-<herói>`...). Peças: ferramentas/recortar_roupas.py.
import { CLASSES, SEM_PECA } from './dados.js';
import { ITENS, ROUPAS, ARMA_INICIAL, cabeEm } from './itens.js';
import { jogo, quandoVestir } from './progresso.js';
import { VERSAO } from './versao.js';
import { fazerParado, quadrosParado } from './parado.js';

// Lugar de cada pose na folha de peças, o mesmo de folha_roupas.py: 5 por linha, pés no meio de baixo da célula.
const K = 0.6, LARG = 1613, ALT = 907;
const pes = (i) => [((i % 5) * 537 + 268) * K, (Math.floor(i / 5) * 504 + 480) * K + 2];
const POSES = ['idle-1', 'idle-2', 'walk-1', 'walk-2', 'walk-3', 'golpe-1', 'golpe-2', 'golpe-3', 'golpe-4', 'golpe-5', 'golpe-6', 'defend-1', 'defend-2'];
// [largura, altura] da pose parada e da de golpe, em px: a altura da parada define a escala do herói na tela
const TELA = { warrior: [[214, 209], [256, 246]], mage: [[211, 202], [234, 259]], rogue: [[190, 211], [195, 216]], dwarf: [[198, 202], [257, 259]], priestess: [[204, 208], [224, 260]], necromancer: [[190, 216], [240, 270]] };
const ORDEM = ['pernas', 'pes', 'corpo', 'cabeca', 'maos', 'arma']; // de baixo para cima
// Braço livre emprestado da pose walk-1 para as poses em que o braço só existia atrás do escudo (apagado da folha de arma).
// `forma`: o braço, em px a partir dos pés; pose -> [dx, dy, apagar o que estava no lugar (senão entra por trás do corpo)].
// O mesmo de ferramentas/segunda_mao_vestida.py.
const BRACO = {
  warrior: { forma: [[19, -151], [34, -150], [49, -124], [67, -94], [64, -72], [46, -72], [38, -92], [27, -108], [19, -126]],
    poses: { 0: [-5, 0, true], 1: [-6, 0, true], 11: [-3, 9, false], 12: [-5, 10, false] } },
  dwarf: { forma: [[31, -137], [46, -135], [58, -116], [70, -100], [80, -72], [73, -52], [54, -53], [44, -80], [35, -94], [29, -115]],
    poses: { 0: [-11, 1, true], 1: [-8, 0, true], 3: [-4, -1, true], 4: [-6, 2, true], 11: [-6, 13, false], 12: [-12, 14, false] } },
};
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
const chaveDe = (cls, lugar, n) => `vestido-${cls}-${lugar}-${n}`;
const semPeca = (cls, lugar) => !!SEM_PECA[cls]?.includes(lugar);
// A folha da arma na mão leva o nome do item (`1`, `5`, `10`, `duas`, `varinha-1`...): ferramentas/arma_vestida.py
const nomeArma = (id, cls) => ITENS[id].img.replace('arma-', '').replace(`${cls}-`, '');
const pecaDe = (cls, lugar, veste) => (lugar === 'arma' ? chaveDe(cls, 'punho', nomeArma(veste.arma?.id ?? ARMA_INICIAL[cls], cls)) : chaveDe(cls, lugar, ITENS[veste[lugar]?.id]?.n ?? 1));

// Ficam guardadas como arquivo, e não como textura: abertas, as folhas não caberiam na memória do celular. Assim as das armas vêm todas
// (cerca de 40 KB cada), e equipar outra funciona sem internet.
export function carregarVestido(scene) {
  const pedir = (cls, lugar, n) => scene.load.binary(chaveDe(cls, lugar, n), `img/vestido/${cls}-${lugar}-${n}.webp?v=${VERSAO}`);
  for (const c of CLASSES) for (const l of ORDEM) if (l !== 'arma' && !semPeca(c, l)) pedir(c, l, 1);
  for (const c of CLASSES) for (const id of Object.keys(ITENS)) if (cabeEm(id, c, 'arma')) pedir(c, 'punho', nomeArma(id, c));
  for (const { de, lugar, n } of ROUPAS) pedir(de, lugar, n);
  const apoios = new Set(CLASSES.flatMap((c) => Object.keys(ITENS).filter((id) => cabeEm(id, c, 'apoio')).map((id) => `${c} ${nomeApoio(id)}`)));
  for (const a of apoios) { const [c, n] = a.split(' '); pedir(c, 'apoio', n); }
}

// Cria as texturas vazias (as animações precisam delas) e veste todos. A promessa termina com os heróis desenhados.
export function prepararVestido(scene) {
  const { textures } = scene;
  for (const c of CLASSES) {
    for (const p of POSES) textures.createCanvas(`${c}-${p}`, ...TELA[c][p.startsWith('golpe') ? 1 : 0]);
    textures.createCanvas(`retrato-${c}`, ...TELA[c][0]);
  }
  for (const c of CLASSES) for (const { key } of quadrosParado(`${c}-idle-1`)) textures.createCanvas(key, ...TELA[c][0]);
  const { game } = scene;
  quandoVestir((cls) => { for (const c of cls ? [cls] : CLASSES) vestir(game, c); });
  return Promise.all(CLASSES.map((c) => vestir(game, c)));
}

let fila = Promise.resolve();
const pronto = {}; // o que cada herói tem desenhado, para não refazer à toa
export const vestir = (game, cls) => (fila = fila.then(() => montar(game, cls)).catch((e) => console.error('roupa', cls, e)));

async function montar({ textures, cache }, cls) {
  const veste = jogo.veste[cls];
  const pecas = ORDEM.filter((l) => !semPeca(cls, l)).map((l) => pecaDe(cls, l, veste));
  // a segunda mão só existe com item nela e arma de uma mão na outra; entra antes da arma
  const apoio = veste.apoio && !ITENS[veste.arma?.id]?.duas ? chaveDe(cls, 'apoio', nomeApoio(veste.apoio.id)) : null;
  if (apoio) pecas.splice(-1, 0, apoio);
  if (pronto[cls] === pecas.join()) return;
  const folha = document.createElement('canvas');
  folha.width = LARG; folha.height = ALT;
  const f = folha.getContext('2d');
  for (const [n, k] of pecas.entries()) {
    if (n === pecas.length - (apoio ? 2 : 1)) emprestarBraco(folha, f, cls); // com o corpo pronto e antes do que vai nas mãos
    const im = await createImageBitmap(new Blob([cache.binary.get(k)], { type: 'image/webp' }));
    f.drawImage(im, 0, 0);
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
  pronto[cls] = pecas.join();
}
