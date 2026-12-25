// Números e configuração da fase 1. Balanceamento se mexe aqui; o dos itens, em itens.js.
import { ITENS, somaDe, corteDe } from './itens.js';

export const CLASSES = ['warrior', 'mage', 'rogue', 'dwarf'];

// vida/atk no nível 1; vel decide a ordem dos turnos; alc e mov valem no modo tático (em casas)
// `hab.tatico`: a habilidade em área na luta do chefe, que acerta amigos também. `mira`: escolhe a casa.
// `apoio`: habilidades que valem para o lado inteiro, liberadas por nível, nas duas lutas. Duram `turnos` vezes dos inimigos.
// `outro`: do segundo golpe em diante, o alvo é outro monstro, sorteado (sem outro, repete o mesmo). `volta`: fração do dano que pega nos outros monstros (no chefe, os que estão encostados em quem golpeia).
// `mp`: o MP no nível 1; `custo`: o MP que a habilidade gasta. Vida e MP passam de uma luta para a outra (progresso.js).
// `ataques`: só para quem tem mais de um; `icone`: o do botão, quando não é o do tipo de dano; `perto` vai até o alvo. No tático, o Ladino usa a adaga em alvo encostado e o arco de longe.
export const HEROIS = {
  warrior: {
    nome: 'Guerreiro', tipo: 'corte', vida: 60, mp: 16, atk: 12, vel: 8, alc: 1, mov: 4, hab: { nome: 'Golpe forte', custo: 6, mult: 1.9, golpes: 1 },
    apoio: [
      { id: 'muralha', nome: 'Muralha', nivel: 2, custo: 8, em: 'amigos', turnos: 2, corte: 0.4 }, // tira 40% do dano de todos
      { id: 'provocar', nome: 'Provocar', nivel: 3, custo: 4, em: 'inimigos', turnos: 1 }, // os inimigos vão atrás de quem provocou
    ],
  },
  mage: { nome: 'Mago', tipo: 'fogo', vida: 38, mp: 30, atk: 9, vel: 10, alc: 3, mov: 3, hab: { nome: 'Chama', custo: 10, mult: 1.1, golpes: 1, todos: true, tatico: { mult: 1.7, area: 'mira', raio: 1 } } },
  rogue: {
    nome: 'Ladino', tipo: 'perfuracao', vida: 45, mp: 20, atk: 10, vel: 12, alc: 3, mov: 4, hab: { nome: 'Flecha dupla', custo: 6, mult: 0.85, golpes: 2, outro: true },
    ataques: [{ nome: 'Adaga', icone: 'adaga', mult: 0.8, golpes: 1, perto: true, critico: { chance: 0.35, mult: 2.5 } }, { nome: 'Arco', mult: 1, golpes: 1 }],
  },
  dwarf: { nome: 'Anão', tipo: 'impacto', vida: 70, mp: 16, atk: 11, vel: 6, alc: 1, mov: 3, hab: { nome: 'Martelada', custo: 6, mult: 1.8, golpes: 1, volta: 0.15 } },
};
export const MP_POR_NIVEL = 4;
export const MP_DEFENDER = 3; // defender, na luta por turnos, devolve isto
// Fração da vida máxima com que volta quem caiu numa vitória, e com que o grupo acorda na vila depois de perder.
export const VIDA_CAIDO = 0.25, VIDA_DERROTA = 0.5;

export const INIMIGOS = {
  'green-slime': { nome: 'Slime Verde', xp: 8, moedas: 3, vida: 44, atk: 9, vel: 7, alt: 90, golpes: ['acido', 'chicote'], fracos: ['nucleo', 'fogo', 'perfuracao'], forte: 'impacto' },
  'blue-slime': { nome: 'Slime Azul', xp: 14, moedas: 5, vida: 72, atk: 12, vel: 9, alt: 100, golpes: ['martelo', 'engolir'], fracos: ['cabeca', 'impacto', 'corte'], forte: 'fogo' },
  'red-slime': { nome: 'Slime Vermelho', moedas: 40, vida: 310, atk: 17, vel: 7, alt: 150, chefe: true, forte: 'fogo' },
  // `corpo` (goblins e esqueletos): cai em vez de achatar, tem peito e pernas no lugar do núcleo e da base, e não se funde nem engole
  'goblin-scout': { nome: 'Goblin Batedor', xp: 18, moedas: 6, vida: 60, atk: 13, vel: 10, alt: 108, golpes: ['facada', 'roubo'], fracos: ['cabeca', 'impacto', 'corte'], forte: 'perfuracao', goblin: true, corpo: true },
  'hopper-goblin': { nome: 'Goblin Saltador', xp: 22, moedas: 8, vida: 52, atk: 15, vel: 11, alt: 100, golpes: ['duplo', 'salto'], fracos: ['base', 'perfuracao', 'fogo'], forte: 'corte', goblin: true, corpo: true },
  'goblin-mage': { nome: 'Goblin Mago', moedas: 60, vida: 540, atk: 18, vel: 8, alt: 150, chefe: true, forte: 'fogo', goblin: true, corpo: true },
  // `osso`: cai em pedaços; tem peito e pernas como o goblin, e se levanta uma vez (GOLPES.levantar)
  'skeleton-warrior': { nome: 'Esqueleto Guerreiro', xp: 30, moedas: 10, vida: 78, atk: 16, vel: 9, alt: 120, golpes: ['espadada', 'escudo'], fracos: ['base', 'impacto', 'fogo'], forte: 'perfuracao', osso: true, corpo: true },
  'temple-guard': { nome: 'Guarda do Templo', xp: 38, moedas: 13, vida: 96, atk: 18, vel: 7, alt: 132, golpes: ['montante', 'varrida'], fracos: ['nucleo', 'impacto', 'corte'], forte: 'perfuracao', osso: true, corpo: true },
  'two-handed-skeleton': { nome: 'Esqueleto de Duas Mãos', moedas: 80, vida: 700, atk: 22, vel: 7, alt: 185, chefe: true, forte: 'perfuracao', osso: true, corpo: true },
  'skeleton-mage': { nome: 'Esqueleto Mago', moedas: 100, vida: 630, atk: 22, vel: 8, alt: 155, chefe: true, forte: 'fogo', osso: true, corpo: true },
};

// Golpes dos monstros na luta por turnos. Todo golpe é anunciado uma vez antes de sair.
export const GOLPES = {
  acido: { nome: 'Cuspe ácido', mult: 0.8, turnos: 2, queima: 0.35, abre: 1.2 }, // `queima`: fração do ataque por vez do herói; `abre`: dano a mais que ele sofre
  chicote: { nome: 'Chicote de gosma', mult: 1.1 }, // derruba a defesa antes de bater
  martelo: { nome: 'Martelo de gosma', mult: 2.1 }, // uma vez erguendo, outra batendo; atordoa quem não se defendeu
  engolir: { nome: 'Engolir', mult: 0.5, digere: 0.6 }, // prende até acertarem o núcleo; `digere`: fração do ataque a cada vez do monstro
  fusao: { nome: 'Fusão', ferido: 0.5, vida: 1.25, atk: 1.35 }, // Verde e Azul com até metade da vida viram um só; uma vez por luta
  facada: { nome: 'Facada', mult: 1.2 },
  roubo: { nome: 'Roubo', mult: 0.6, moedas: 5 }, // leva até `moedas`; voltam quando ele cai ou leva golpe no peito
  duplo: { nome: 'Corte duplo', mult: 0.65, golpes: 2 }, // um aparo anula os dois
  salto: { nome: 'Salto', mult: 2 }, // uma vez agacha, na outra cai; acertar as pernas dele agachado cancela
  espadada: { nome: 'Espadada', mult: 1.2 },
  escudo: { nome: 'Escudo erguido', corte: 0.5 }, // até a próxima vez dele, corta o dano de cabeça e peito; golpe nas pernas derruba o escudo
  montante: { nome: 'Montante', mult: 2.1 }, // uma vez erguendo, outra batendo; golpe no peito cancela
  varrida: { nome: 'Varrida', mult: 0.75, alvos: 2 }, // pega dois heróis; o aparo de quem foi mirado cancela para os dois
  levantar: { nome: 'Levantar', vida: 0.4 }, // esqueleto que cai se levanta uma vez, na vez dele, com esta fração da vida; não se levanta se caiu com golpe na cabeça ou de impacto, nem se todos caíram
};
// Aparar anula o dano e o efeito, e quem aparou revida com `contra` vezes o ataque. O tempo para tocar está em DIFICULDADES.
export const APARAR = { contra: 1 };
// Onde mirar. `mult`: dano; o efeito de cada parte está em turnos.js. A parte atingida fica fechada até a próxima vez do monstro.
export const PARTES = {
  cabeca: { nome: 'Cabeça', mult: 0.9, erro: 0.45 }, // chance de o próximo golpe dele errar
  nucleo: { nome: 'Núcleo', goblin: 'Peito', mult: 1 }, // interrompe martelo erguido (não dois seguidos do mesmo slime) e fusão, solta quem foi engolido e devolve moedas
  base: { nome: 'Base', goblin: 'Pernas', mult: 0.9 }, // joga a vez dele para o fim e cancela o salto
};
// Cada monstro tem o seu ícone para cada parte (icones.js).
export const iconeDaParte = (tex, p) => (PARTES[p] ? `${p}-${tex}` : p);
export const FECHADA = 0.5; // com as três fechadas ainda dá para bater, com metade do dano e sem efeito

// Fraquezas: a cada `ABATES` derrotados de um tipo, a próxima da lista `fracos` é revelada.
export const ABATES = 10, POR_FRAQUEZA = 0.1, CORTE_FORTE = 0.7, DANO_MESTRE = 0.05;
// Região do mapa: com todas as fraquezas dos seus monstros reveladas, o grupo ganha o Dano Mestre dela, que soma com os das outras.
export const REGIOES = [{ monstros: ['green-slime', 'blue-slime'] }, { monstros: ['goblin-scout', 'hopper-goblin'] }, { monstros: ['skeleton-warrior', 'temple-guard'] }];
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
  { inimigos: ['goblin-scout', 'goblin-scout'], xp: 100, vida: 2.65, atk: 3.2 },
  { inimigos: ['goblin-scout', 'hopper-goblin', 'goblin-scout'], xp: 120, vida: 1.6, atk: 2.35 },
  { inimigos: ['hopper-goblin', 'goblin-scout', 'hopper-goblin'], xp: 150, vida: 1.6, atk: 2.45 },
  { inimigos: ['skeleton-warrior', 'skeleton-warrior'], xp: 180, vida: 2.4, atk: 4 },
  { inimigos: ['skeleton-warrior', 'skeleton-warrior', 'skeleton-warrior'], xp: 200, vida: 1.5, atk: 2.9 },
  { inimigos: ['skeleton-warrior', 'temple-guard', 'skeleton-warrior'], xp: 230, vida: 1.4, atk: 3.2 },
  { inimigos: ['temple-guard', 'temple-guard'], xp: 280, vida: 3.4, atk: 3.4 },
  { inimigos: ['temple-guard', 'skeleton-warrior', 'temple-guard'], xp: 310, vida: 2.4, atk: 2.9 },
  { inimigos: ['temple-guard', 'temple-guard', 'temple-guard'], xp: 350, vida: 2.1, atk: 3 },
];

// O campo das lutas táticas, em casas [coluna, linha], e onde cada herói começa.
export const CAMPO = { cols: 12, linhas: 7, casa: 64, ox: 240, oy: 176, herois: { warrior: [2, 2], dwarf: [2, 4], mage: [0, 3], rogue: [1, 5] } };

// Os chefes. `modo`: o nome na contagem de partidas; `em`: a casa onde começa; `tam`: casas de lado; `obst` cobre o que estiver desenhado no fundo.
// `nivelBase`: a vida em INIMIGOS vale até o nível em que a história chega aqui; cada nível farmado soma `vidaPorNivel`.
// `marcas`: os golpes anunciados, que revezam nesta ordem, um a cada dois turnos. Os de área acertam no turno seguinte quem ainda estiver nela.
export const CHEFES = {
  'red-slime': {
    tex: 'red-slime', modo: 'chefe', xp: 80, tam: 2, mov: 3, em: [8, 2], obst: [], nivelBase: 3, vidaPorNivel: 0.2,
    reforco: { com: 0.5, tex: 'green-slime', em: [[11, 1], [11, 5]] }, // chega quando a vida cai a essa fração
    marcas: ['fogo', 'punho', 'chuva'],
    golpes: {
      fogo: { mult: 1.25, raio: 1 },
      punho: { nome: 'Punho de magma', mult: 1.1 }, // faixa de duas casas, do chefe até a borda
      chuva: { nome: 'Chuva de brasas', mult: 0.6, soltas: 4 }, // a casa de cada herói e mais algumas
    },
  },
  // Ataca de longe e se afasta de quem encosta. `basico`: o golpe de todo turno, quando tem alguém no alcance.
  'goblin-mage': {
    tex: 'goblin-mage', modo: 'chefe-2', xp: 150, brasa: 1, tam: 1, mov: 2, alc: 4, foge: true, em: [8, 3], obst: [], nivelBase: 5, vidaPorNivel: 0.2,
    basico: { mult: 1.3 },
    marcas: ['bola', 'parede', 'chamar'],
    golpes: {
      bola: { nome: 'Bola de fogo', mult: 1.7, raio: 1 },
      parede: { nome: 'Parede de chamas', mult: 1.4, turnos: 2, resto: 0.7 }, // o fogo fica `turnos` e fere, com `resto`, quem passar por ele ou terminar nele
      chamar: { nome: 'Chamar batedores', tex: 'goblin-scout', vivos: 2, em: [[11, 0], [11, 6], [6, 0], [6, 6]] }, // entram pelas bordas, até `vivos`
    },
  },
  // Guarda a porta: lento, forte de perto. A investida o leva até o fim da faixa.
  'two-handed-skeleton': {
    tex: 'two-handed-skeleton', modo: 'chefe-3', xp: 260, tam: 2, mov: 2, em: [8, 2], obst: [], nivelBase: 7, vidaPorNivel: 0.15,
    marcas: ['giro', 'investida', 'chamar'],
    golpes: {
      giro: { nome: 'Giro da espada', mult: 1.5, raio: 2 }, // todas as casas a até `raio` dele
      investida: { nome: 'Investida', mult: 1.6 }, // faixa de duas casas até a borda, e ele termina nela
      chamar: { nome: 'Chamar a guarda', tex: 'skeleton-warrior', vivos: 2, em: [[11, 0], [11, 6], [6, 0], [6, 6]] },
    },
  },
  // Atira de longe e se afasta, como o Goblin Mago. `barreira`: fração do dano cortada enquanto houver esqueleto erguido por ele em campo.
  'skeleton-mage': {
    tex: 'skeleton-mage', modo: 'chefe-4', xp: 400, brasa: 2, tam: 1, mov: 2, alc: 4, foge: true, em: [8, 3], obst: [], nivelBase: 8, vidaPorNivel: 0.15, barreira: 0.4,
    basico: { mult: 1.2 },
    marcas: ['chamar', 'cruz', 'chuva'],
    golpes: {
      chamar: { nome: 'Erguer os mortos', tex: 'skeleton-warrior', vivos: 2, em: [[11, 0], [11, 6], [6, 0], [6, 6]] },
      cruz: { nome: 'Cruz de chama azul', mult: 1.4, turnos: 2, resto: 0.6 }, // a linha e a coluna do alvo; o fogo fica, como a parede
      chuva: { nome: 'Chuva de almas', mult: 0.9, soltas: 6 },
    },
  },
};

// A história, uma etapa por vitória: a luta ou o chefe que espera, o lugar (em LUGARES) e a conversa antes dele.
// `item`: ao chegar ali o Anão mostra o que caiu na etapa anterior. Depois da última vem ETAPA_FIM.
export const ETAPAS = [
  { luta: LUTAS[0], lugar: 0, conversa: 'luta1' },
  { luta: LUTAS[1], lugar: 1, conversa: 'luta2' },
  { luta: LUTAS[2], lugar: 2, conversa: 'luta3' },
  { chefe: CHEFES['red-slime'], lugar: 3, conversa: 'chefe', item: true },
  { luta: LUTAS[3], lugar: 4, conversa: 'f2-luta1' },
  { luta: LUTAS[4], lugar: 5, conversa: 'f2-luta2' },
  { luta: LUTAS[5], lugar: 6, conversa: 'f2-luta3' },
  { chefe: CHEFES['goblin-mage'], lugar: 7, conversa: 'f2-chefe' },
  { luta: LUTAS[6], lugar: 8, conversa: 'f3-luta1' },
  { luta: LUTAS[7], lugar: 9, conversa: 'f3-luta2' },
  { luta: LUTAS[8], lugar: 10, conversa: 'f3-luta3' },
  { chefe: CHEFES['two-handed-skeleton'], lugar: 11, conversa: 'f3-chefe' },
  { luta: LUTAS[9], lugar: 12, conversa: 'f4-luta1' },
  { luta: LUTAS[10], lugar: 13, conversa: 'f4-luta2' },
  { luta: LUTAS[11], lugar: 14, conversa: 'f4-luta3' },
  { chefe: CHEFES['skeleton-mage'], lugar: 15, conversa: 'f4-chefe' },
];
export const ETAPA_FLORESTA = 4; // a primeira da floresta: antes dela, a fase 1 acabou
export const ETAPA_RUINAS = 8, ETAPA_TEMPLO = 12; // a primeira das Ruínas (fase 3) e a do templo enterrado (fase 4)
export const ETAPA_FIM = ETAPAS.length;

// Dificuldade escolhida no título: multiplica a vida e o ataque de todo monstro; `aparar`: até quantos ms antes do golpe o toque vale. XP, moedas e itens não mudam.
export const DIFICULDADES = { facil: { nome: 'Fácil', vida: 1, atk: 1, aparar: 240 }, padrao: { nome: 'Padrão', vida: 1.3, atk: 1.3, aparar: 180 }, dificil: { nome: 'Difícil', vida: 1.5, atk: 1.5, aparar: 130 } };

// Luta contra os slimes soltos no mapa: XP de cada um; o que cai está em DROP (itens.js).
export const lutaSolta = (inimigos) => ({ inimigos, xp: inimigos.reduce((a, t) => a + INIMIGOS[t].xp, 0), solta: true });

// XP acumulada para chegar a cada nível (posição 0 = nível 1). A história leva ao 3; a floresta, ao 5; o resto, até o 10, vem de farmar no mapa.
export const XP_NIVEL = [0, 60, 130, 330, 600, 950, 1400, 1950, 2600, 3400];
export const nivelDe = (xp) => XP_NIVEL.filter((x) => xp >= x).length;
// `veste`: o que o herói usa, { lugar: item }. `protecao` é a fração do dano que a armadura corta.
export function atributos(cls, nivel, veste) {
  const h = HEROIS[cls], k = 1 + 0.18 * (nivel - 1), base = Math.round(h.atk * k), armadura = somaDe(veste, 'Armadura');
  const at = { vida: Math.round(h.vida * k), mp: h.mp + MP_POR_NIVEL * (nivel - 1) + somaDe(veste, 'MP'), atk: base + somaDe(veste, 'Ataque'), vel: h.vel, armadura, protecao: corteDe(armadura) };
  if (h.ataques) at.atkPerto = base + somaDe(veste, 'Ataque', true); // o golpe de perto usa a adaga, e não o arco
  return at;
}
export const vidaDoChefe = (nivel, tex = 'red-slime') => Math.round(INIMIGOS[tex].vida * (1 + CHEFES[tex].vidaPorNivel * Math.max(0, nivel - CHEFES[tex].nivelBase)));
// Item com o mesmo nome em mais de um herói (os escudos): a descrição diz de quem é. Nos outros, null.
export const exclusivoDe = (id) => (Object.values(ITENS).filter((i) => i.nome === ITENS[id].nome).length > 1 ? `Exclusivo do ${HEROIS[ITENS[id].de].nome}` : null);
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

// Lugares da história, um por etapa (o número do lugar é o da etapa), e a vila ao amanhecer, do fim da fase 1.
// Os da vila saem da arte batalha-1, por recorte (ver ferramentas/preparar_jogo.py), e a luz vai da noite ao amanhecer;
// os da floresta saem de floresta, floresta-2 e floresta-3, com a tarde caindo aos poucos.
// `zoomLuta`: na luta o fundo cresce a partir de baixo, para a carroça e as estacas ficarem acima de quem luta.
const CHAO = [[250, 215], [430, 215], [640, 195], [960, 215], [1090, 165], [1140, 190], [1030, 270], [980, 330], [1000, 430], [1010, 560],
  [900, 590], [730, 600], [640, 640], [380, 650], [250, 600], [230, 420]];
const recortar = (x0, y0, espelhar, k = 1.6) => ([x, y]) => [espelhar ? 1280 - (x - x0) * k : (x - x0) * k, (y - y0) * k];
const vila = {
  fundo: 'batalha-1', inicio: [430, 470], saida: [1010, 245], chao: CHAO,
  pessoas: { mage: [640, 270], rogue: [900, 430], dwarf: [600, 590] },
};
// a clareira de cada arte, fora das árvores, da carroça e das estacas
const CLAREIRA = [[110, 390], [230, 340], [300, 305], [470, 300], [560, 255], [660, 215], [730, 220], [750, 255], [930, 265], [1090, 325],
  [1180, 385], [1190, 520], [1070, 570], [930, 610], [870, 650], [640, 660], [360, 650], [250, 585], [110, 500]];
const CLAREIRA_2 = [[60, 430], [200, 390], [360, 345], [430, 320], [700, 310], [720, 280], [780, 215], [900, 205], [970, 255], [1230, 265],
  [1250, 420], [1210, 660], [900, 690], [400, 690], [200, 620], [60, 540]];
const CLAREIRA_3 = [[40, 420], [200, 380], [420, 340], [440, 275], [700, 265], [760, 220], [890, 205], [920, 250], [1000, 320], [1060, 345],
  [1240, 370], [1250, 650], [900, 690], [350, 690], [150, 620], [40, 520]];
// As Ruínas e o templo: o chão da arte inteira, com os muretes e as colunas do meio de fora (e, no templo, as covas).
// Cada buraco entra por uma fenda que sai do primeiro ponto e volta a ele; os recortes usam o mesmo desenho, ampliado.
const furar = (fora, buracos) => [...fora, fora[0], ...buracos.flatMap((b) => [...b, b[0], fora[0]])];
const PRACA = [[250, 430], [320, 420], [380, 400], [420, 380], [380, 360], [460, 355], [520, 335], [580, 310], [640, 260], [700, 240], [720, 290], [760, 310], [880, 305],
  [960, 320], [1010, 345], [1000, 380], [1030, 400], [1120, 400], [1150, 430], [1120, 465], [1060, 480], [980, 510], [960, 545], [1030, 575], [1050, 600], [960, 620],
  [900, 600], [800, 590], [620, 590], [560, 575], [470, 590], [420, 600], [330, 570], [290, 545], [250, 490], [210, 460]];
const COVAS = [
  [[268, 366], [352, 366], [352, 414], [268, 414]], [[192, 452], [290, 448], [362, 510], [362, 548], [268, 548]],
  [[798, 270], [902, 278], [902, 330], [834, 330]], [[1058, 384], [1134, 384], [1192, 412], [1186, 452], [1100, 452]],
  [[996, 508], [1092, 508], [1092, 566], [996, 566]], [[766, 604], [868, 604], [868, 668], [766, 668]],
];
const CHAO_RUINAS = PRACA, CHAO_TEMPLO = furar(PRACA, COVAS);
// os recortes `-2` e `-3` (espelhado): 960x540 da arte, como em ferramentas/preparar_jogo.py
const ruina = (fundo, chao, tom, tomLuta) => ({ fundo, inicio: [560, 360], saida: [930, 330], chao, tom, tomLuta, zoomLuta: 1.25 });
const ruina2 = (fundo, chao, x0, tom, tomLuta) => ({ fundo, inicio: [560, 340], saida: [950, 270], chao: chao.map(recortar(x0, 150, false, 4 / 3)), tom, tomLuta, zoomLuta: 1.25 });
const ruina3 = (fundo, chao, tom, tomLuta) => ({ fundo, inicio: [530, 265], saida: [950, 255], chao: chao.map(recortar(320, 150, true, 4 / 3)), tom, tomLuta, zoomLuta: 1.25 });
export const LUGARES = [
  { ...vila, tom: 0x7d8cc4, tomLuta: 0xa9b2dc },
  { fundo: 'lugar-2', inicio: [200, 540], saida: [870, 270], chao: CHAO.map(recortar(480, 80, false)), tom: 0x929ad2, tomLuta: 0xb4b9e2 },
  { fundo: 'lugar-3', inicio: [190, 540], saida: [850, 400], chao: CHAO.map(recortar(60, 60, true)), tom: 0xb39ccc, tomLuta: 0xcdbde0 },
  { fundo: 'lugar-4', inicio: [230, 420], saida: [960, 400], chao: CHAO.map(recortar(230, 180, true)), tom: 0xc4a6b8, tomLuta: 0xc9b6cc },
  { fundo: 'floresta', inicio: [270, 540], saida: [930, 370], chao: CLAREIRA, tom: 0xfff2dc, tomLuta: 0xfff4e4, zoomLuta: 1.25 },
  { fundo: 'floresta-2', inicio: [220, 560], saida: [1040, 370], chao: CLAREIRA_2, tom: 0xffe4c2, tomLuta: 0xffead0, zoomLuta: 1.25 },
  { fundo: 'floresta-3', inicio: [220, 560], saida: [960, 430], chao: CLAREIRA_3, tom: 0xf4ceac, tomLuta: 0xf8dabe, zoomLuta: 1.25 },
  { fundo: 'floresta', inicio: [330, 610], saida: [920, 420], chao: CLAREIRA, tom: 0xdcb8aa, tomLuta: 0xe8c8ba, zoomLuta: 1.25 },
  // Ruínas (fase 3): a tarde cai até a porta do templo. Templo (fase 4): luz fria, cada vez mais fundo.
  ruina('ruinas', CHAO_RUINAS, 0xfff6e6, 0xfff8ec),
  ruina2('ruinas-2', CHAO_RUINAS, 0, 0xffe6c4, 0xffecd2),
  ruina3('ruinas-3', CHAO_RUINAS, 0xf2c8a8, 0xf6d6bc),
  ruina('ruinas', CHAO_RUINAS, 0xd0aab0, 0xdcbcc0),
  ruina('templo', CHAO_TEMPLO, 0xe0eaff, 0xeaf0ff),
  ruina2('templo-2', CHAO_TEMPLO, 160, 0xccd8fc, 0xdae4ff),
  ruina3('templo-3', CHAO_TEMPLO, 0xbcc6ee, 0xccd6f8),
  ruina('templo', CHAO_TEMPLO, 0xacb4e4, 0xc0c8f0),
];
export const AMANHECER = { ...vila, tom: 0xffe2c0, tomLuta: 0xffffff };
// Fundo das telas de fora da luta: o lugar onde a história está (no fim, o último).
export const lugarDaEtapa = (etapa) => LUGARES[Math.min(etapa, LUGARES.length - 1)];

// A vila de dia (cenas/cidade.js). Pontos medidos na arte em 1280x720; o mundo é essa arte vezes `escala`.
// `chao`: onde se anda; `buracos`: o que há no meio dele (poço, bancos, bancas, casa).
export const CIDADE = {
  escala: 1.5,
  chao: [[50, 376], [82, 380], [84, 381], [150, 382], [170, 357], [212, 342], [245, 346], [270, 340], [400, 334], [458, 312], [488, 314], [555, 300], [562, 284],
    [606, 282], [668, 282], [740, 284], [790, 316], [840, 290], [855, 275], [935, 275], [940, 305], [952, 325], [955, 358], [972, 374], [1012, 386],
    [1040, 404], [1072, 414], [1072, 545], [1054, 575], [1054, 605], [1090, 638], [1150, 670], [1190, 715], [1060, 715], [1015, 668], [1005, 630], [965, 644], [905, 678],
    [892, 640], [888, 600], [862, 562], [820, 540], [768, 488], [722, 540], [700, 585], [690, 622], [662, 620], [646, 545], [615, 503], [590, 478],
    [518, 525], [470, 562], [455, 598], [420, 592], [350, 584], [292, 590], [262, 578], [272, 540], [272, 505], [250, 480], [244, 462], [276, 448],
    [298, 428], [332, 450], [405, 456], [412, 440], [406, 362], [310, 362], [296, 354], [240, 372], [150, 392], [60, 390]],
  buracos: [
    [[590, 385], [600, 345], [648, 328], [694, 350], [702, 420], [672, 440], [620, 440], [590, 418]], // poço
    [[402, 324], [462, 322], [468, 342], [440, 358], [404, 350]], [[488, 280], [548, 278], [550, 310], [490, 312]], // bancos da taverna
    [[842, 292], [878, 292], [880, 338], [842, 336]], [[892, 322], [948, 320], [950, 356], [894, 358]], // bigorna e canos
    [[295, 488], [374, 446], [424, 476], [424, 552], [346, 562], [295, 540]], // banca de potes
    [[874, 505], [878, 448], [918, 383], [1000, 392], [1060, 470], [1052, 530], [978, 556], [920, 522]], // casa
    [[82, 312], [146, 312], [146, 376], [82, 376]], // mesa da tenda
  ],
  inicio: [915, 535], // perto do portão
  moradores: {
    maga: [225, 350], taverneira: [470, 318], anciao: [650, 300], aprendiz: [912, 305],
    mercadora: [300, 448], guarda: [1042, 622], campones: [965, 378], menina: [1065, 430],
  },
  forja: [1350, 330], // canto do recorte da forja apagada, já no tamanho do mundo
};
