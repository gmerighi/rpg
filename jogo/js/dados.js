// Números e configuração da fase 1. Balanceamento se mexe só aqui.
export const CLASSES = ['warrior', 'mage', 'rogue', 'dwarf'];

// vida/atk no nível 1; vel decide a ordem dos turnos; alc e mov valem no modo tático (em casas)
// `hab.tatico`: a habilidade em área na luta do chefe, que acerta amigos também. `mira`: escolhe a casa; `volta`: em torno de si.
// `apoio`: habilidades do modo tático que valem para o lado inteiro, liberadas por nível. Duram `turnos` vezes dos inimigos.
// `ataques`: só para quem tem mais de um; `perto` vai até o alvo. No tático, o Ladino usa a adaga em alvo encostado e o arco de longe.
export const HEROIS = {
  warrior: {
    nome: 'Guerreiro', vida: 60, atk: 12, vel: 8, alc: 1, mov: 4, hab: { nome: 'Golpe forte', mult: 1.9, golpes: 1 },
    apoio: [
      { id: 'muralha', nome: 'Muralha', nivel: 2, usos: 1, em: 'amigos', turnos: 2, corte: 0.4 }, // tira 40% do dano de todos
      { id: 'provocar', nome: 'Provocar', nivel: 3, usos: 2, em: 'inimigos', turnos: 1 }, // os inimigos vão atrás de quem provocou
    ],
  },
  mage: { nome: 'Mago', vida: 38, atk: 9, vel: 10, alc: 3, mov: 3, hab: { nome: 'Chama', mult: 1.1, golpes: 1, todos: true, tatico: { mult: 1.7, area: 'mira', raio: 1 } } },
  rogue: {
    nome: 'Ladino', vida: 45, atk: 10, vel: 12, alc: 3, mov: 4, hab: { nome: 'Flecha dupla', mult: 0.85, golpes: 2 },
    ataques: [{ nome: 'Adaga', mult: 0.8, golpes: 1, perto: true, critico: { chance: 0.35, mult: 2.5 } }, { nome: 'Arco', mult: 1, golpes: 1 }],
  },
  dwarf: { nome: 'Anão', vida: 70, atk: 11, vel: 6, alc: 1, mov: 3, hab: { nome: 'Martelada', mult: 1.8, golpes: 1, tatico: { mult: 1.6, area: 'volta', raio: 1 } } },
};
export const USOS_HABILIDADE = 2; // por luta

export const ITENS = {
  'espada-gasta': { nome: 'Espada gasta', de: 'warrior', atk: 0, img: 'arma-warrior-1' },
  'espada-aco': { nome: 'Espada de aço', de: 'warrior', atk: 5, img: 'arma-warrior-5' },
  'cajado-cristal': { nome: 'Cajado de cristal', de: 'mage', atk: 4, img: 'arma-mage-5' },
  'arco-reforcado': { nome: 'Arco reforçado', de: 'rogue', atk: 4, img: 'arma-rogue-5' },
  'martelo-ferro': { nome: 'Martelo de ferro', de: 'dwarf', atk: 4, img: 'arma-dwarf-5' },
  'cajado-galho': { nome: 'Cajado de galho', de: 'mage', atk: 0, img: 'arma-mage-1' },
  'arco-simples': { nome: 'Arco simples', de: 'rogue', atk: 0, img: 'arma-rogue-1' },
  'martelo-pedra': { nome: 'Martelo de pedra', de: 'dwarf', atk: 0, img: 'arma-dwarf-1' },
};

export const INIMIGOS = {
  'green-slime': { nome: 'Slime Verde', xp: 8, vida: 44, atk: 9, vel: 7, alt: 90 },
  'blue-slime': { nome: 'Slime Azul', xp: 14, vida: 72, atk: 12, vel: 9, alt: 100 },
  'red-slime': { nome: 'Slime Vermelho', vida: 310, atk: 17, vel: 7, alt: 150 },
};

// Lutas em turnos, na ordem. `item` cai na vitória.
export const LUTAS = [
  { inimigos: ['green-slime', 'green-slime'], xp: 30 },
  { inimigos: ['green-slime', 'blue-slime', 'green-slime'], xp: 40 },
  { inimigos: ['blue-slime', 'green-slime', 'blue-slime'], xp: 60, item: 'espada-aco' },
];

// Luta tática do chefe. Casas em [coluna, linha]; `obst` cobre o que estiver desenhado no fundo.
export const CHEFE = {
  xp: 80, cols: 12, linhas: 7, casa: 64, ox: 240, oy: 176,
  obst: [],
  herois: { warrior: [2, 2], dwarf: [2, 4], mage: [0, 3], rogue: [1, 5] },
  chefe: [8, 2],
  nivelBase: 3, vidaPorNivel: 0.2, // a vida em INIMIGOS vale até o nível em que a história chega aqui; cada nível farmado soma essa fração
  reforco: { com: 0.5, tex: 'green-slime', em: [[11, 1], [11, 5]] }, // chega quando a vida cai a essa fração
  fogo: { mult: 1.25, raio: 1 }, // cuspe marcado: acerta no turno seguinte quem ainda estiver na área
};

// Luta contra os slimes soltos no mapa: XP de cada um e, às vezes, uma arma que o grupo ainda não tem.
const DROPS = ['cajado-cristal', 'arco-reforcado', 'martelo-ferro'], CHANCE_DROP = 0.12;
export const lutaSolta = (inimigos) => ({ inimigos, xp: inimigos.reduce((a, t) => a + INIMIGOS[t].xp, 0), drops: DROPS, chance: CHANCE_DROP });

// XP acumulada para chegar a cada nível (posição 0 = nível 1). A história leva ao 3; o 4 e o 5 vêm de farmar no mapa.
export const XP_NIVEL = [0, 60, 130, 330, 600];
export const nivelDe = (xp) => XP_NIVEL.filter((x) => xp >= x).length;
export function atributos(cls, nivel, arma) {
  const h = HEROIS[cls], k = 1 + 0.18 * (nivel - 1);
  return { vida: Math.round(h.vida * k), atk: Math.round(h.atk * k) + (ITENS[arma]?.atk ?? 0), vel: h.vel };
}
export const vidaDoChefe = (nivel) => Math.round(INIMIGOS['red-slime'].vida * (1 + CHEFE.vidaPorNivel * Math.max(0, nivel - CHEFE.nivelBase)));
export const apoiosDe = (cls, nivel) => (HEROIS[cls].apoio ?? []).filter((a) => nivel >= a.nivel);
// Dano que de fato entra: a defesa corta pela metade (turnos) e a Muralha corta a sua fração (tático).
export function danoEm(u, dano) {
  if (u.defendendo) dano /= 2;
  if (u.armadura) dano *= 1 - u.armadura.corte;
  return Math.max(1, Math.round(dano));
}
// Alcance em casas no tático. Quem ataca de longe (Mago e Ladino) começa com 3 e ganha 1 por nível a partir do 4, até 6.
export const alcanceDe = (cls, nivel) => (HEROIS[cls].alc > 1 ? Math.min(6, HEROIS[cls].alc + Math.max(0, nivel - 3)) : HEROIS[cls].alc);
export const rolar = (atk, mult = 1) => Math.max(1, Math.round(atk * mult * (0.85 + Math.random() * 0.3)));
// Ataques comuns do herói; quem não tem lista própria tem um só.
export const ataquesDe = (cls) => HEROIS[cls].ataques ?? [{ nome: 'Atacar', mult: 1, golpes: 1 }];
// Dano de um golpe, com a chance de crítico quando o golpe tiver.
export function rolarGolpe(atk, g) {
  const critico = !!g.critico && Math.random() < g.critico.chance;
  return { dano: rolar(atk, g.mult * (critico ? g.critico.mult : 1)), critico };
}

// Lugares da fase, um por etapa: a cada vitória o grupo avança para o próximo. O último volta à vila, ao amanhecer.
// Todos saem da arte batalha-1, por recorte (ver ferramentas/preparar_jogo.py); a luz vai da noite ao amanhecer.
// Ao chegar a arte da cidade 1, só o primeiro e o último mudam: `fundo` vira 'vila', com posições e contorno novos.
const CHAO = [[250, 215], [430, 215], [640, 195], [960, 215], [1090, 165], [1140, 190], [1030, 270], [980, 330], [1000, 430], [1010, 560],
  [900, 590], [730, 600], [640, 640], [380, 650], [250, 600], [230, 420]];
const recortar = (x0, y0, espelhar) => ([x, y]) => [espelhar ? 1280 - (x - x0) * 1.6 : (x - x0) * 1.6, (y - y0) * 1.6];
const vila = {
  fundo: 'batalha-1', inicio: [430, 470], saida: [1010, 245], chao: CHAO,
  pessoas: { mage: [640, 270], rogue: [900, 430], dwarf: [600, 590] },
};
export const LUGARES = [
  { ...vila, tom: 0x7d8cc4, tomLuta: 0xa9b2dc },
  { fundo: 'lugar-2', inicio: [200, 540], saida: [870, 270], chao: CHAO.map(recortar(480, 80, false)), tom: 0x929ad2, tomLuta: 0xb4b9e2 },
  { fundo: 'lugar-3', inicio: [190, 540], saida: [850, 400], chao: CHAO.map(recortar(60, 60, true)), tom: 0xb39ccc, tomLuta: 0xcdbde0 },
  { fundo: 'lugar-4', inicio: [230, 420], saida: [960, 400], chao: CHAO.map(recortar(230, 180, true)), tom: 0xc4a6b8, tomLuta: 0xc9b6cc },
  { ...vila, tom: 0xffe2c0, tomLuta: 0xffffff },
];
