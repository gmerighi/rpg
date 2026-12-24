// Números e configuração da fase 1. Balanceamento se mexe aqui; o dos itens, em itens.js.
import { somaDe, corteDe } from './itens.js';

export const CLASSES = ['warrior', 'mage', 'rogue', 'dwarf'];

// vida/atk no nível 1; vel decide a ordem dos turnos; alc e mov valem no modo tático (em casas)
// `hab.tatico`: a habilidade em área na luta do chefe, que acerta amigos também. `mira`: escolhe a casa; `volta`: em torno de si.
// `apoio`: habilidades do modo tático que valem para o lado inteiro, liberadas por nível. Duram `turnos` vezes dos inimigos.
// `ataques`: só para quem tem mais de um; `perto` vai até o alvo. No tático, o Ladino usa a adaga em alvo encostado e o arco de longe.
export const HEROIS = {
  warrior: {
    nome: 'Guerreiro', tipo: 'corte', vida: 60, atk: 12, vel: 8, alc: 1, mov: 4, hab: { nome: 'Golpe forte', mult: 1.9, golpes: 1 },
    apoio: [
      { id: 'muralha', nome: 'Muralha', nivel: 2, usos: 1, em: 'amigos', turnos: 2, corte: 0.4 }, // tira 40% do dano de todos
      { id: 'provocar', nome: 'Provocar', nivel: 3, usos: 2, em: 'inimigos', turnos: 1 }, // os inimigos vão atrás de quem provocou
    ],
  },
  mage: { nome: 'Mago', tipo: 'fogo', vida: 38, atk: 9, vel: 10, alc: 3, mov: 3, hab: { nome: 'Chama', mult: 1.1, golpes: 1, todos: true, tatico: { mult: 1.7, area: 'mira', raio: 1 } } },
  rogue: {
    nome: 'Ladino', tipo: 'perfuracao', vida: 45, atk: 10, vel: 12, alc: 3, mov: 4, hab: { nome: 'Flecha dupla', mult: 0.85, golpes: 2 },
    ataques: [{ nome: 'Adaga', mult: 0.8, golpes: 1, perto: true, critico: { chance: 0.35, mult: 2.5 } }, { nome: 'Arco', mult: 1, golpes: 1 }],
  },
  dwarf: { nome: 'Anão', tipo: 'impacto', vida: 70, atk: 11, vel: 6, alc: 1, mov: 3, hab: { nome: 'Martelada', mult: 1.8, golpes: 1, tatico: { mult: 1.6, area: 'volta', raio: 1 } } },
};
export const USOS_HABILIDADE = 2; // por luta

export const INIMIGOS = {
  'green-slime': { nome: 'Slime Verde', xp: 8, vida: 44, atk: 9, vel: 7, alt: 90, golpes: ['acido', 'chicote'], fracos: ['nucleo', 'fogo', 'perfuracao'], forte: 'impacto' },
  'blue-slime': { nome: 'Slime Azul', xp: 14, vida: 72, atk: 12, vel: 9, alt: 100, golpes: ['martelo', 'engolir'], fracos: ['cabeca', 'impacto', 'corte'], forte: 'fogo' },
  'red-slime': { nome: 'Slime Vermelho', vida: 310, atk: 17, vel: 7, alt: 150, chefe: true, forte: 'fogo' },
};

// Golpes dos monstros na luta por turnos. Todo golpe é anunciado uma vez antes de sair.
export const GOLPES = {
  acido: { nome: 'Cuspe ácido', mult: 0.8, turnos: 2, queima: 0.35, abre: 1.2 }, // `queima`: fração do ataque por vez do herói; `abre`: dano a mais que ele sofre
  chicote: { nome: 'Chicote de gosma', mult: 1.1 }, // derruba a defesa antes de bater
  martelo: { nome: 'Martelo de gosma', mult: 2.1 }, // uma vez erguendo, outra batendo; atordoa quem não se defendeu
  engolir: { nome: 'Engolir', mult: 0.5, digere: 0.6 }, // prende até acertarem o núcleo; `digere`: fração do ataque a cada vez do monstro
  fusao: { nome: 'Fusão', ferido: 0.5, vida: 1.25, atk: 1.35 }, // Verde e Azul com até metade da vida viram um só; uma vez por luta
};
// Aparar: tocar até `janela` ms antes do golpe chegar anula o dano e o efeito, e quem aparou revida com `contra` vezes o ataque.
export const APARAR = { janela: 240, contra: 1 };
// Onde mirar. `mult`: dano; o efeito de cada parte está em turnos.js. A parte atingida fica fechada até a próxima vez do monstro.
export const PARTES = {
  cabeca: { nome: 'Cabeça', mult: 0.9, erro: 0.45 }, // chance de o próximo golpe dele errar
  nucleo: { nome: 'Núcleo', mult: 1 }, // interrompe martelo erguido (não dois seguidos do mesmo slime) e fusão, e solta quem foi engolido
  base: { nome: 'Base', mult: 0.9 }, // joga a vez dele para o fim
};
export const FECHADA = 0.5; // com as três fechadas ainda dá para bater, com metade do dano e sem efeito

// Fraquezas: a cada `ABATES` derrotados de um tipo, a próxima da lista `fracos` é revelada.
export const ABATES = 10, POR_FRAQUEZA = 0.1, CORTE_FORTE = 0.7, DANO_MESTRE = 0.05;
// Região do mapa: com todas as fraquezas dos seus monstros reveladas, o grupo ganha o Dano Mestre dela, que soma com os das outras.
export const REGIOES = [{ monstros: ['green-slime', 'blue-slime'] }];
export const reveladas = (abates, tex) => (INIMIGOS[tex].fracos ?? []).slice(0, Math.floor((abates[tex] ?? 0) / ABATES));
export const mestres = (abates) => REGIOES.filter((r) => r.monstros.every((m) => reveladas(abates, m).length === INIMIGOS[m].fracos.length)).length;
// Quanto o golpe rende: o ponto forte corta; a fraqueza já revelada soma, se o golpe acertar nela; o Dano Mestre vale contra chefe.
export function rendimento(abates, tex, tipo, parte) {
  const m = INIMIGOS[tex], fracos = reveladas(abates, tex);
  return (m.forte === tipo ? CORTE_FORTE : 1) * (fracos.some((f) => f === tipo || f === parte) ? 1 + POR_FRAQUEZA * fracos.length : 1) * (m.chefe ? 1 + DANO_MESTRE * mestres(abates) : 1);
}

// Lutas em turnos, na ordem. `item` cai na vitória; `vida` e `atk` multiplicam os números dos monstros nesta luta.
export const LUTAS = [
  { inimigos: ['green-slime', 'green-slime'], xp: 30 },
  { inimigos: ['green-slime', 'blue-slime', 'green-slime'], xp: 40, vida: 1.15, atk: 1.25 },
  { inimigos: ['blue-slime', 'green-slime', 'blue-slime'], xp: 60, item: 'espada-aco', vida: 1.5, atk: 1.8 },
];

// Luta tática do chefe. Casas em [coluna, linha]; `obst` cobre o que estiver desenhado no fundo.
export const CHEFE = {
  xp: 80, cols: 12, linhas: 7, casa: 64, ox: 240, oy: 176,
  obst: [],
  herois: { warrior: [2, 2], dwarf: [2, 4], mage: [0, 3], rogue: [1, 5] },
  chefe: [8, 2],
  nivelBase: 3, vidaPorNivel: 0.2, // a vida em INIMIGOS vale até o nível em que a história chega aqui; cada nível farmado soma essa fração
  reforco: { com: 0.5, tex: 'green-slime', em: [[11, 1], [11, 5]] }, // chega quando a vida cai a essa fração
  // Golpes marcados no chão: acertam no turno seguinte quem ainda estiver na área. Revezam nesta ordem, um a cada dois turnos.
  marcas: ['fogo', 'punho', 'chuva'],
  fogo: { mult: 1.25, raio: 1 },
  punho: { nome: 'Punho de magma', mult: 1.1 }, // faixa de duas casas, do chefe até a borda
  chuva: { nome: 'Chuva de brasas', mult: 0.6, soltas: 4 }, // a casa de cada herói e mais algumas
};

// Luta contra os slimes soltos no mapa: XP de cada um; o que cai está em DROP (itens.js).
export const lutaSolta = (inimigos) => ({ inimigos, xp: inimigos.reduce((a, t) => a + INIMIGOS[t].xp, 0), solta: true });

// XP acumulada para chegar a cada nível (posição 0 = nível 1). A história leva ao 3; o 4 e o 5 vêm de farmar no mapa.
export const XP_NIVEL = [0, 60, 130, 330, 600];
export const nivelDe = (xp) => XP_NIVEL.filter((x) => xp >= x).length;
// `veste`: o que o herói usa, { lugar: item }. `protecao` é a fração do dano que a armadura corta.
export function atributos(cls, nivel, veste) {
  const h = HEROIS[cls], k = 1 + 0.18 * (nivel - 1);
  return { vida: Math.round(h.vida * k), atk: Math.round(h.atk * k) + somaDe(veste, 'Ataque'), vel: h.vel, armadura: somaDe(veste, 'Armadura'), protecao: corteDe(somaDe(veste, 'Armadura')) };
}
export const vidaDoChefe = (nivel) => Math.round(INIMIGOS['red-slime'].vida * (1 + CHEFE.vidaPorNivel * Math.max(0, nivel - CHEFE.nivelBase)));
export const apoiosDe = (cls, nivel) => (HEROIS[cls].apoio ?? []).filter((a) => nivel >= a.nivel);
// Dano que de fato entra: a armadura vestida corta `protecao`, a defesa corta pela metade (turnos), a Muralha corta a sua fração (tático)
// e a poção de proteção, a dela. Os cortes se multiplicam.
export function danoEm(u, dano) {
  if (u.protecao) dano *= 1 - u.protecao;
  if (u.defendendo) dano /= 2;
  if (u.acido) dano *= GOLPES.acido.abre;
  if (u.armadura) dano *= 1 - u.armadura.corte;
  if (u.pocao?.['pocao-protecao']) dano *= 1 - u.pocao['pocao-protecao'].corte;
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
