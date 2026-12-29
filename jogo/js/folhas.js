// Monstros animados no Synfig: uma folha de quadros por movimento (ferramentas/folha_synfig.py gera as folhas e escreve as medidas).
// Elas só entram quando a luta abre e saem da memória quando ela acaba. Monstro ou pose sem folha segue com as imagens soltas,
// com a respiração de parado.js e a de combate.js.
import { VERSAO } from './versao.js';

// `k`: quanto a folha foi reduzida para caber na memória; `w` e `h`: o quadro dentro da folha; `pes`: onde os pés ficam nele; o meio é o do quadro.
export const FOLHAS = {
  'iron-golem': {"k": 0.85, "parado": {"w": 238, "h": 220, "pes": 0.9884, "ms": [250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250]}, "golpe": {"w": 357, "h": 243, "pes": 0.986, "armar": 5, "bater": 3}, "dano": {"w": 275, "h": 257, "pes": 0.9901, "ms": [143, 143, 214, 286]}, "caido": {"w": 287, "h": 198, "pes": 0.9871, "ms": [214, 214, 214, 71]}, "caido-chao": {"w": 270, "h": 126, "pes": 0.9797, "ms": [214, 286, 71]}},
  'golem-cinzas': {"k": 0.75, "parado": {"w": 230, "h": 194, "pes": 0.9884, "ms": [250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250]}, "golpe": {"w": 328, "h": 226, "pes": 0.9901, "armar": 5, "bater": 3}, "dano": {"w": 252, "h": 220, "pes": 0.9898, "ms": [143, 143, 214, 286]}, "caido": {"w": 288, "h": 178, "pes": 0.9873, "ms": [214, 214, 214, 71]}, "caido-chao": {"w": 232, "h": 109, "pes": 0.9793, "ms": [214, 286, 71]}},
  'moss-golem': {"k": 0.85, "parado": {"w": 260, "h": 219, "pes": 0.9884, "ms": [250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250]}, "golpe": {"w": 374, "h": 256, "pes": 0.99, "armar": 5, "bater": 3}, "dano": {"w": 287, "h": 249, "pes": 0.9898, "ms": [143, 143, 214, 286]}, "caido": {"w": 326, "h": 201, "pes": 0.9873, "ms": [214, 214, 214, 71]}, "caido-chao": {"w": 264, "h": 124, "pes": 0.9795, "ms": [214, 286, 71]}},
  'red-slime': {"k": 0.425, "parado": {"w": 280, "h": 226, "pes": 0.9662, "ms": [286, 143, 143, 286, 143, 143, 286, 143, 143, 286, 286]}, "golpe": {"w": 435, "h": 305, "pes": 0.9749, "armar": 4, "bater": 1}, "dano": {"w": 338, "h": 242, "pes": 0.9684, "ms": [83, 83, 83, 83]}, "caido": {"w": 323, "h": 205, "pes": 0.9627, "ms": [91, 91, 91, 91, 91, 91]}, "cuspir": {"w": 320, "h": 252, "pes": 0.9697, "ms": [83, 83, 83, 83, 167]}, "encher": {"w": 321, "h": 265, "pes": 0.9712, "ms": [83, 83, 83, 83, 83, 83]}, "bracos": {"w": 364, "h": 289, "pes": 0.9735, "ms": [83, 83, 83, 83, 83, 83]}},
  'blue-flame-elemental': {"k": 0.85, "parado": {"w": 214, "h": 228, "pes": 0.9851, "ms": [67, 67, 67, 67, 67, 67, 67, 67, 67, 67, 67, 67]}, "golpe": {"w": 303, "h": 213, "pes": 0.9721, "armar": 4, "bater": 3}, "dano": {"w": 296, "h": 220, "pes": 0.9807, "ms": [83, 83, 83, 83]}, "caido": {"w": 212, "h": 211, "pes": 1.0, "ms": [111, 111, 111, 111]}, "caido-chao": {"w": 265, "h": 120, "pes": 0.9858, "ms": [111, 111, 111, 111]}},
  'fire-elemental': {"k": 0.85, "parado": {"w": 216, "h": 230, "pes": 0.9852, "ms": [91, 91, 91, 91, 91, 91, 91, 91, 91, 91, 91, 91, 91, 91, 91, 91]}, "golpe": {"w": 296, "h": 203, "pes": 0.9791, "armar": 4, "bater": 3}, "dano": {"w": 289, "h": 210, "pes": 0.9838, "ms": [83, 83, 83, 83]}, "caido": {"w": 214, "h": 211, "pes": 1.0, "ms": [111, 111, 111, 111]}, "caido-chao": {"w": 264, "h": 139, "pes": 0.9878, "ms": [111, 111, 111, 111]}},
  'dark-knight': {"k": 1, "parado": {"w": 276, "h": 257, "pes": 0.9883, "ms": [250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250]}, "golpe": {"w": 514, "h": 278, "pes": 0.9856, "armar": 6, "bater": 2}, "dano": {"w": 262, "h": 242, "pes": 0.9752, "ms": [143, 214, 214, 71]}, "caido": {"w": 300, "h": 258, "pes": 0.9729, "ms": [214, 214, 214, 71]}, "caido-chao": {"w": 300, "h": 154, "pes": 0.9481, "ms": [143, 143, 143, 214, 71]}},
  'ice-elemental': {"k": 0.75, "parado": {"w": 201, "h": 193, "pes": 0.9922, "ms": [250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250]}, "golpe": {"w": 290, "h": 190, "pes": 0.9842, "armar": 6, "bater": 2}, "dano": {"w": 200, "h": 172, "pes": 0.9869, "ms": [143, 214, 214, 71]}, "caido": {"w": 246, "h": 200, "pes": 0.9624, "ms": [214, 214, 214, 71]}, "caido-chao": {"w": 225, "h": 121, "pes": 0.9689, "ms": [143, 143, 143, 214, 71]}},
  'shadow-stalker': {"k": 0.85, "parado": {"w": 207, "h": 221, "pes": 0.9769, "ms": [143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143]}, "golpe": {"w": 291, "h": 224, "pes": 0.9696, "armar": 5, "bater": 3}, "dano": {"w": 252, "h": 206, "pes": 0.9959, "ms": [67, 67, 67, 67]}, "caido": {"w": 211, "h": 201, "pes": 0.9873, "ms": [83, 83, 83, 83]}, "caido-chao": {"w": 274, "h": 115, "pes": 0.9852, "ms": [83, 83, 83, 83, 83]}},
  'ghost-wraith': {"k": 0.85, "parado": {"w": 230, "h": 224, "pes": 0.9734, "ms": [182, 182, 182, 182, 182, 182, 182, 182, 182, 182, 182, 182, 182, 182, 182, 182]}, "golpe": {"w": 323, "h": 215, "pes": 1.0, "armar": 5, "bater": 3}, "dano": {"w": 269, "h": 215, "pes": 1.0, "ms": [67, 67, 67, 67]}, "caido": {"w": 252, "h": 207, "pes": 0.9918, "ms": [83, 83, 83, 83]}, "caido-chao": {"w": 264, "h": 113, "pes": 0.9774, "ms": [83, 83, 83, 83, 83]}},
  'golem-incandescente': {"k": 1, "parado": {"w": 324, "h": 259, "pes": 0.9884, "ms": [250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250]}, "golpe": {"w": 388, "h": 350, "pes": 0.9457, "armar": 5, "bater": 2}, "dano": {"w": 336, "h": 277, "pes": 0.9892, "ms": [143, 143, 214, 286]}, "caido": {"w": 372, "h": 243, "pes": 0.9877, "ms": [214, 214, 214, 71]}, "caido-chao": {"w": 354, "h": 167, "pes": 0.982, "ms": [214, 286, 71]}},
  'stone-golem': {"k": 1, "parado": {"w": 324, "h": 259, "pes": 0.9884, "ms": [250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250]}, "golpe": {"w": 386, "h": 351, "pes": 0.943, "armar": 5, "bater": 2}, "dano": {"w": 336, "h": 276, "pes": 0.9891, "ms": [143, 143, 214, 286]}, "caido": {"w": 374, "h": 243, "pes": 0.9877, "ms": [214, 214, 214, 71]}, "caido-chao": {"w": 354, "h": 166, "pes": 0.9819, "ms": [214, 286, 71]}},
  'slime-glacial': {"k": 0.75, "parado": {"w": 254, "h": 248, "pes": 0.9848, "ms": [143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143]}, "golpe": {"w": 504, "h": 327, "pes": 0.8853, "armar": 4, "bater": 5}, "dano": {"w": 300, "h": 249, "pes": 0.9819, "ms": [83, 83, 83, 83]}, "caido": {"w": 282, "h": 230, "pes": 0.9772, "ms": [91, 91, 91, 91, 91, 91]}, "boca": {"w": 278, "h": 320, "pes": 0.9836, "ms": [83, 83, 83, 83, 83, 83]}, "cheio": {"w": 284, "h": 274, "pes": 0.9863, "ms": [100, 100, 100, 100, 100, 100]}},
  'blue-slime': {"k": 0.85, "parado": {"w": 286, "h": 225, "pes": 0.9811, "ms": [143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143]}, "golpe": {"w": 570, "h": 370, "pes": 0.8897, "armar": 4, "bater": 5}, "dano": {"w": 333, "h": 232, "pes": 0.9817, "ms": [83, 83, 83, 83]}, "caido": {"w": 314, "h": 200, "pes": 0.9702, "ms": [91, 91, 91, 91, 91, 91]}, "boca": {"w": 314, "h": 293, "pes": 0.9797, "ms": [83, 83, 83, 83, 83, 83]}, "cheio": {"w": 325, "h": 258, "pes": 0.9836, "ms": [100, 100, 100, 100, 100, 100]}},
  'orc-fornalha': {"k": 0.85, "parado": {"w": 328, "h": 227, "pes": 0.9888, "ms": [167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167]}, "golpe": {"w": 362, "h": 307, "pes": 0.964, "armar": 4, "bater": 2}, "dano": {"w": 282, "h": 228, "pes": 0.9888, "ms": [133, 200, 200, 267]}, "caido": {"w": 377, "h": 245, "pes": 0.9896, "ms": [200, 133, 133, 67]}, "caido-chao": {"w": 289, "h": 157, "pes": 0.9838, "ms": [67, 67, 133, 133, 200, 67]}, "grito": {"w": 321, "h": 278, "pes": 0.9908, "ms": [250, 250, 167, 167, 250, 333]}},
  'berserker-fogo': {"k": 0.85, "parado": {"w": 500, "h": 237, "pes": 0.9892, "ms": [333, 333, 250, 250, 250, 167, 83, 83, 83, 167, 167, 167, 167, 167, 167, 167]}, "golpe": {"w": 512, "h": 307, "pes": 0.9501, "armar": 4, "bater": 2}, "dano": {"w": 500, "h": 218, "pes": 0.9883, "ms": [200, 200, 267, 267]}, "caido": {"w": 544, "h": 306, "pes": 0.9694, "ms": [200, 133, 133, 67]}, "caido-chao": {"w": 330, "h": 160, "pes": 0.9681, "ms": [67, 67, 133, 133, 200, 67]}},
  'esqueleto-rubro': {"k": 1, "parado": {"w": 270, "h": 257, "pes": 0.9883, "ms": [133, 133, 133, 133, 133, 133, 133, 133, 133, 133, 133, 133, 133, 133, 133, 133]}, "golpe": {"w": 358, "h": 274, "pes": 0.9307, "armar": 4, "bater": 2}, "dano": {"w": 282, "h": 255, "pes": 0.9882, "ms": [67, 133, 133, 200]}, "caido": {"w": 366, "h": 266, "pes": 0.9511, "ms": [200, 200, 200, 200, 333, 67]}},
  'goblin-tormenta': {"k": 0.85, "parado": {"w": 274, "h": 223, "pes": 0.9885, "ms": [167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167]}, "golpe": {"w": 423, "h": 225, "pes": 0.9887, "armar": 4, "bater": 2}, "dano": {"w": 357, "h": 275, "pes": 0.9907, "ms": [133, 200, 200, 267]}, "caido": {"w": 505, "h": 279, "pes": 0.9238, "ms": [133, 133, 200, 133, 133, 67]}, "caido-chao": {"w": 427, "h": 207, "pes": 0.9753, "ms": [133, 133, 133, 133, 200, 67]}},
  'slime-geada': {"k": 0.75, "parado": {"w": 266, "h": 226, "pes": 0.9767, "ms": [143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143]}, "golpe": {"w": 351, "h": 242, "pes": 0.9627, "armar": 4, "bater": 5}, "dano": {"w": 310, "h": 228, "pes": 0.977, "ms": [83, 83, 83, 83]}, "caido": {"w": 291, "h": 212, "pes": 0.9717, "ms": [91, 91, 91, 91, 91, 91]}, "cuspir": {"w": 268, "h": 240, "pes": 0.9375, "ms": [83, 83, 83, 83, 83, 83]}, "encher": {"w": 256, "h": 228, "pes": 0.9671, "ms": [83, 83, 83, 83, 83, 83]}},
  'orc-warrior': {"k": 0.85, "parado": {"w": 330, "h": 228, "pes": 0.9888, "ms": [167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167]}, "golpe": {"w": 348, "h": 307, "pes": 0.964, "armar": 4, "bater": 5}, "dano": {"w": 282, "h": 228, "pes": 0.9888, "ms": [133, 200, 200, 267]}, "caido": {"w": 379, "h": 246, "pes": 0.9896, "ms": [200, 133, 133, 67]}, "caido-chao": {"w": 289, "h": 157, "pes": 0.9838, "ms": [67, 67, 133, 133, 200, 67]}, "grito": {"w": 323, "h": 279, "pes": 0.9909, "ms": [250, 250, 167, 167, 250, 333]}},
  'orc-berserker': {"k": 0.85, "parado": {"w": 415, "h": 224, "pes": 0.9886, "ms": [333, 333, 250, 250, 250, 167, 83, 83, 83, 167, 167, 167, 167, 167, 167, 167]}, "golpe": {"w": 425, "h": 287, "pes": 0.9379, "armar": 4, "bater": 4}, "dano": {"w": 418, "h": 208, "pes": 0.9878, "ms": [200, 200, 267, 267]}, "caido": {"w": 466, "h": 280, "pes": 0.9726, "ms": [200, 133, 133, 67]}, "caido-chao": {"w": 330, "h": 159, "pes": 0.9679, "ms": [67, 67, 133, 133, 200, 67]}},
  'goblin-scout': {"k": 1, "parado": {"w": 334, "h": 261, "pes": 0.9885, "ms": [167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167, 167]}, "golpe": {"w": 520, "h": 265, "pes": 0.9887, "armar": 4, "bater": 3}, "dano": {"w": 406, "h": 322, "pes": 0.9907, "ms": [133, 200, 200, 267]}, "caido": {"w": 582, "h": 317, "pes": 0.9432, "ms": [133, 133, 200, 133, 133, 67]}, "caido-chao": {"w": 502, "h": 238, "pes": 0.9748, "ms": [133, 133, 133, 133, 200, 67]}},
  'skeleton-warrior': {"k": 1, "parado": {"w": 298, "h": 257, "pes": 0.9883, "ms": [133, 133, 133, 133, 133, 133, 133, 133, 133, 133, 133, 133, 133, 133, 133, 133]}, "golpe": {"w": 392, "h": 278, "pes": 0.9281, "armar": 4, "bater": 3}, "dano": {"w": 284, "h": 254, "pes": 0.9882, "ms": [67, 133, 133, 200]}, "caido": {"w": 340, "h": 259, "pes": 0.9768, "ms": [200, 200, 200, 200, 333, 67]}},
  'green-slime': {"k": 1, "parado": {"w": 352, "h": 264, "pes": 0.9735, "ms": [143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143, 143]}, "golpe": {"w": 460, "h": 326, "pes": 0.9693, "armar": 4, "bater": 5}, "dano": {"w": 370, "h": 261, "pes": 0.9732, "ms": [83, 83, 83, 83]}, "caido": {"w": 394, "h": 245, "pes": 0.9714, "ms": [91, 91, 91, 91, 91, 91]}, "cuspir": {"w": 360, "h": 285, "pes": 0.9298, "ms": [83, 83, 83, 83, 83, 83]}, "encher": {"w": 344, "h": 268, "pes": 0.9627, "ms": [83, 83, 83, 83, 83, 83]}},
};
// duração de cada pose, em ms: o teto para caber nas esperas de golpes.js e de ferir (combate.js), que mandam no tempo do aparo
// Gestos que duram sempre o mesmo. `caido-chao` é a segunda parte da queda, que alguns monstros têm; `grito` é o gesto de gritar() (golpes.js).
export const TOTAL = { caido: 480, 'caido-chao': 200, grito: 620 };
const FIXA = { armar: 160, bater: 110 }, TETO = { dano: 270, parado: Infinity }, OUTRAS = 320;
const PRAZO = 6000; // internet ruim: passado isto, a luta abre com as imagens soltas

const movimentos = (quem) => Object.keys(FOLHAS[quem]).filter((m) => m !== 'k');
const nome = (quem, mov) => `folha-${quem}-${mov}`;
const folhaDe = (pose) => (pose === 'armar' || pose === 'bater' ? 'golpe' : pose);
const animacao = (quem, pose) => `${nome(quem, folhaDe(pose))}-${pose}`;

// No `preload` da cena de luta, com os monstros dela e os que podem ser chamados no meio.
export function carregarFolhas(scene, monstros) {
  if (scene.renderer.type !== Phaser.WEBGL) return; // a folha reduzida só se desenha certo no WebGL
  const quais = [...new Set(monstros)].filter((q) => Object.hasOwn(FOLHAS, q));
  if (!quais.length) return;
  scene.events.once('shutdown', () => soltar(scene, quais));
  const { load, textures } = scene;
  load.maxParallelDownloads = 64; // todas saem juntas: o prazo vale para o conjunto
  for (const quem of quais) for (const mov of movimentos(quem)) {
    const { w, h } = FOLHAS[quem][mov];
    load.spritesheet(nome(quem, mov), `img/folhas/${quem}-${mov}.webp?v=${VERSAO}`, { frameWidth: w, frameHeight: h });
  }
  // o jogo carrega imagem por <img> (main.js), que não tem prazo: passado o dele, o que falta conta como erro
  const prazo = setTimeout(() => {
    for (const f of [...load.inflight]) { const im = f.data, falhar = im?.onerror; if (falhar) { im.onload = im.onerror = null; im.src = ''; falhar(); } }
  }, PRAZO);
  scene.events.once('shutdown', () => clearTimeout(prazo));
  load.once('complete', () => {
    clearTimeout(prazo);
    for (const quem of quais) {
      if (!movimentos(quem).every((m) => textures.exists(nome(quem, m)))) { soltar(scene, [quem]); continue; } // faltou uma: nenhuma
      for (const m of movimentos(quem)) ampliar(textures.get(nome(quem, m)), FOLHAS[quem].k);
    }
  });
}
// A folha reduzida é desenhada no tamanho da arte: a escala do sprite é a mesma das imagens soltas.
function ampliar(textura, k) {
  if (k === 1) return;
  textura.source[0].resolution = k;
  for (const f of Object.values(textura.frames)) f.data.sourceSize = { w: f.cutWidth / k, h: f.cutHeight / k };
}
function soltar(scene, quais) {
  for (const quem of quais) for (const mov of movimentos(quem)) {
    for (const pose of mov === 'golpe' ? ['armar', 'bater'] : [mov]) if (scene.anims.exists(animacao(quem, pose))) scene.anims.remove(animacao(quem, pose));
    if (scene.textures.exists(nome(quem, mov))) scene.textures.remove(nome(quem, mov));
  }
}

export const temFolha = (spr, quem, pose) => !!FOLHAS[quem]?.[folhaDe(pose)] && spr.scene.textures.exists(nome(quem, folhaDe(pose)));
// Toca `pose` na folha de `quem` e devolve quanto ela dura, em ms. Devolve 0 se ele não tem essa folha.
export function tocarFolha(spr, quem, pose, doMeio = false) {
  if (!temFolha(spr, quem, pose)) return 0;
  const { anims } = spr.scene, f = FOLHAS[quem][folhaDe(pose)], chave = animacao(quem, pose);
  if (!anims.exists(chave)) {
    const de = pose === 'bater' ? f.armar : 0;
    let ms = f.ms;
    if (FIXA[pose]) ms = Array(f[pose]).fill(FIXA[pose] / f[pose]);
    else {
      const soma = ms.reduce((a, b) => a + b, 0), k = TOTAL[pose] ? TOTAL[pose] / soma : Math.min(1, (TETO[pose] ?? OUTRAS) / soma);
      ms = ms.map((d) => d * k);
    }
    const frames = ms.map((duration, i) => ({ key: nome(quem, folhaDe(pose)), frame: de + i, duration }));
    anims.create({ key: chave, frames, frameRate: 1000, repeat: pose === 'parado' ? -1 : 0 });
  }
  const { frames } = anims.get(chave);
  // já está no gesto de erguer (o pesado armado, ou quem chega no alvo com ele): pedir de novo não volta ao começo
  if (pose === 'armar' && spr.texture.key === nome(quem, 'golpe') && spr.anims.currentAnim?.key === chave) spr.setOrigin(0.5, f.pes);
  else spr.play({ key: chave, startFrame: doMeio ? Math.floor(Math.random() * frames.length) : 0 }).setOrigin(0.5, f.pes);
  return frames.reduce((s, q) => s + q.duration, 0); // o `duration` da animação do Phaser não soma a duração de cada quadro
}
