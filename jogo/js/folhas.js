// Monstros animados no Synfig: uma folha de quadros para o corpo parado e outra para o golpe (ferramentas/folha_synfig.py escreve as medidas).
// Quem não está aqui segue com as poses e com a respiração de parado.js.
export const FOLHAS = {
  'orc-berserker': {"parado": {"w": 492, "h": 268, "pes": 0.9813, "ms": [250, 250, 167, 167, 83, 83, 167, 167, 83, 83, 83, 83, 83, 83, 83, 83, 83, 83, 83, 83, 167, 167, 167, 167]}, "golpe": {"w": 506, "h": 341, "pes": 0.9326, "armar": 4, "bater": 4}},
};
const ARMAR = 160, BATER = 110; // quanto dura cada parte, em ms: cabem na espera e na investida de golpes.js, que mandam no tempo do aparo

export function carregarFolhas(scene, versao) {
  for (const [quem, f] of Object.entries(FOLHAS)) for (const parte of ['parado', 'golpe']) {
    scene.load.spritesheet(`folha-${quem}-${parte}`, `img/folhas/${quem}-${parte}.webp?v=${versao}`, { frameWidth: f[parte].w, frameHeight: f[parte].h });
  }
}
// Toca `pose` ('parado', 'armar' ou 'bater') na folha de `quem`. Devolve false se ele não tem essa folha.
export function tocarFolha(spr, quem, pose, doMeio = false) {
  const f = FOLHAS[quem], parte = pose === 'parado' ? 'parado' : 'golpe', folha = `folha-${quem}-${parte}`, { anims, textures } = spr.scene;
  if (!f || (parte === 'golpe' && pose !== 'armar' && pose !== 'bater') || !textures.exists(folha)) return false;
  const chave = `${folha}-${pose}`;
  if (!anims.exists(chave)) {
    const de = pose === 'bater' ? f.golpe.armar : 0, n = pose === 'parado' ? f.parado.ms.length : f.golpe[pose], total = pose === 'armar' ? ARMAR : BATER;
    const frames = Array.from({ length: n }, (_, i) => ({ key: folha, frame: de + i, duration: pose === 'parado' ? f.parado.ms[i] : total / n }));
    anims.create({ key: chave, frames, frameRate: 1000, repeat: pose === 'parado' ? -1 : 0 });
  }
  spr.play({ key: chave, startFrame: doMeio ? Math.floor(Math.random() * f.parado.ms.length) : 0 }).setOrigin(0.5, f[parte].pes);
  return true;
}
