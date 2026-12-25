// O herói na luta e no mapa com a roupa da mochila: monta cada pose empilhando as peças equipadas e desenha o resultado
// nas texturas que o resto do jogo já usa (`<herói>-idle-1`, `-golpe-3`, `retrato-<herói>`...). Peças: ferramentas/recortar_roupas.py.
import { CLASSES, SEM_PECA } from './dados.js';
import { ITENS, ROUPAS } from './itens.js';
import { jogo, quandoVestir } from './progresso.js';
import { VERSAO } from './versao.js';
import { fazerParado, quadrosParado } from './parado.js';

// Lugar de cada pose na folha de peças, o mesmo de folha_roupas.py: 5 por linha, pés no meio de baixo da célula.
const K = 0.6, LARG = 1613, ALT = 907;
const pes = (i) => [((i % 5) * 537 + 268) * K, (Math.floor(i / 5) * 504 + 480) * K + 2];
const POSES = ['idle-1', 'idle-2', 'walk-1', 'walk-2', 'walk-3', 'golpe-1', 'golpe-2', 'golpe-3', 'golpe-4', 'golpe-5', 'golpe-6', 'defend-1', 'defend-2'];
// [largura, altura] da pose parada e da de golpe, em px: a altura da parada define a escala do herói na tela
const TELA = { warrior: [[214, 209], [256, 246]], mage: [[211, 202], [234, 259]], rogue: [[190, 211], [195, 216]], dwarf: [[198, 202], [257, 259]], priestess: [[204, 208], [224, 260]] };
const ORDEM = ['pernas', 'pes', 'corpo', 'cabeca', 'maos', 'arma']; // de baixo para cima
const chaveDe = (cls, lugar, n) => `vestido-${cls}-${lugar}-${n}`;
const semPeca = (cls, lugar) => !!SEM_PECA[cls]?.includes(lugar);
const armaNaLuta = (cls) => (cls === 'priestess' ? 1 : 5); // o número da peça de arma que aparece na luta

// Ficam guardadas como arquivo, e não como textura: abertas, as 53 folhas não caberiam na memória do celular.
export function carregarVestido(scene) {
  const pedir = (cls, lugar, n) => scene.load.binary(chaveDe(cls, lugar, n), `img/vestido/${cls}-${lugar}-${n}.webp?v=${VERSAO}`);
  for (const c of CLASSES) for (const l of ORDEM) if (!semPeca(c, l)) pedir(c, l, l === 'arma' ? armaNaLuta(c) : 1);
  for (const { de, lugar, n } of ROUPAS) pedir(de, lugar, n);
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
  const pecas = ORDEM.filter((l) => !semPeca(cls, l)).map((l) => chaveDe(cls, l, l === 'arma' ? armaNaLuta(cls) : ITENS[veste[l]?.id]?.n ?? 1));
  if (pronto[cls] === pecas.join()) return;
  const folha = document.createElement('canvas');
  folha.width = LARG; folha.height = ALT;
  const f = folha.getContext('2d');
  for (const k of pecas) {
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
