// Monstros animados no Synfig: uma folha de quadros por movimento (ferramentas/folha_synfig.py gera as folhas e escreve as medidas).
// Elas só entram quando a luta abre e saem da memória quando ela acaba. Monstro ou pose sem folha segue com as imagens soltas,
// com a respiração de parado.js e a de combate.js.
import { VERSAO } from './versao.js';

// `k`: quanto a folha foi reduzida para caber na memória; `w` e `h`: o quadro dentro da folha; `pes`: onde os pés ficam nele; o meio é o do quadro.
export const FOLHAS = {
  'orc-berserker': {"k": 1, "parado": {"w": 488, "h": 264, "pes": 0.9886, "ms": [250, 250, 167, 167, 83, 83, 167, 167, 83, 83, 83, 83, 83, 83, 83, 83, 83, 83, 83, 83, 167, 167, 167, 167]}, "golpe": {"w": 502, "h": 339, "pes": 0.9351, "armar": 4, "bater": 4}},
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
  spr.play({ key: chave, startFrame: doMeio ? Math.floor(Math.random() * frames.length) : 0 }).setOrigin(0.5, f.pes);
  return frames.reduce((s, q) => s + q.duration, 0); // o `duration` da animação do Phaser não soma a duração de cada quadro
}
