// Números e configuração da fase 1. Balanceamento se mexe aqui; o dos itens, em itens.js.
import { ITENS, somaDe, corteDe, melhoriaDaArmadura, VIDA_POR_MELHORIA, serveEm } from './itens.js';
import { MAGIAS, DURAM, TETO_MAGIA, doHeroi } from './magias.js';
import { RONDA } from './postos.js';
export { MAGIAS, DURAM };

export const CLASSES = ['warrior', 'mage', 'rogue', 'dwarf', 'priestess', 'necromancer', 'paladin'];
// Quantos heróis lutam de cada vez, e o preço dos lugares a mais, em ordem, que só valem contra chefe.
export const NO_CAMPO = 4, LUGARES_EXTRAS = [600, 1500, 3000];
// A torre da ponte reconstruída pelo grupo: o que custa e o que rende por dia, juntando até `dias` (aprovado em 25/12/2026).
export const TORRE_NOSSA = { preco: 200, xp: 60, moedas: 30, dias: 3 };
// Quem chega depois dos quatro da vila: começa no nível 1 (o Paladino, no nível do grupo), e os itens dela só caem e só se vendem com ela no grupo.
export const CHEGAM_DEPOIS = ['priestess', 'necromancer', 'paladin'];
// Destes, quem entra já no nível do grupo, e não no 1.
export const CHEGA_NO_NIVEL = ['paladin'];
// Camadas que o herói não tem na arte: o manto cobre as mãos e as pernas do Mago; a Sacerdotisa usa túnica e o Necromante, casaco.
export const SEM_PECA = { mage: ['maos', 'pernas'], priestess: ['pernas'], necromancer: ['pernas'] };

// As magias ficam em magias.js. A cada `TURNO_NO_MAPA` ms andando no mapa passa um turno das que duram.
export const TURNO_NO_MAPA = 4000;

// vida/atk no nível 1; vel decide a ordem dos turnos; alc e mov valem no modo tático (em casas)
// `hab`: a habilidade de dano que vem com o herói; `apoio`: as de apoio que chegam com o nível, nas duas lutas (as duas saem de magias.js).
// `mp`: o MP no nível 1. Vida e MP passam de uma luta para a outra (progresso.js).
// `ataques`: só para quem tem mais de um; `icone`: o do botão, quando não é o do tipo de dano; `perto` vai até o alvo. No tático, o Ladino usa a adaga em alvo encostado e o arco de longe.
export const HEROIS = {
  warrior: {
    nome: 'Guerreiro', tipo: 'corte', vida: 60, mp: 16, atk: 12, vel: 8, alc: 1, mov: 4,
  },
  mage: {
    nome: 'Mago', tipo: 'fogo', vida: 38, mp: 30, atk: 9, vel: 10, alc: 3, mov: 3,
  },
  rogue: {
    nome: 'Ladino', tipo: 'perfuracao', vida: 45, mp: 20, atk: 10, vel: 12, alc: 3, mov: 4,
    ataques: [{ nome: 'Adaga', icone: 'adaga', mult: 0.8, golpes: 1, perto: true, critico: { chance: 0.35, mult: 2.5 } }, { nome: 'Arco', mult: 1, golpes: 1 }],
  },
  dwarf: { nome: 'Anão', tipo: 'impacto', vida: 70, mp: 16, atk: 11, vel: 6, alc: 1, mov: 3 },
  // não tem habilidade de dano: as magias dela são todas de apoio. `do`: o artigo, em "Exclusivo da ..."
  priestess: { nome: 'Sacerdotisa', do: 'da', tipo: 'impacto', vida: 42, mp: 28, atk: 8, vel: 10, alc: 3, mov: 3 },
  // `porte`: a altura da arte que vale como a do herói na tela (a lanterna passa da cabeça)
  necromancer: {
    nome: 'Necromante', tipo: 'fogo', vida: 40, mp: 30, atk: 9, vel: 10, alc: 3, mov: 3, porte: 202,
  },
  paladin: { nome: 'Paladino', tipo: 'corte', vida: 66, mp: 18, atk: 11, vel: 7, alc: 1, mov: 3 },
};
for (const [cls, h] of Object.entries(HEROIS)) {
  const vem = doHeroi(cls).filter((m) => !m.livro);
  h.hab = vem.find((m) => !m.em); // a Sacerdotisa não tem
  h.apoio = vem.filter((m) => m.em);
}
export const MP_POR_NIVEL = 4;
export const MP_DEFENDER = 3; // defender, na luta por turnos, devolve isto
// Ações por vez: `base`, mais uma a cada `niveis` níveis, até `max`. Os monstros têm `base`, ou o `cargas` deles em INIMIGOS.
// `reforco`: só na luta por turnos fora da história, com até `ate` monstros e a média de níveis de quem está em campo (arredondada para baixo)
// a partir de `nivel`, o monstro tem `cargas`.
export const CARGAS = { base: 2, niveis: 10, max: 5, reforco: { nivel: 8, cargas: 3, ate: 3 } };
// Quantas cargas uma habilidade ou magia gasta, e se ainda sobram para ela.
export const acoesDe = (m) => m.acoes ?? 1;
export const daTempo = (u, m) => u.cargas >= acoesDe(m);
export const cargasDe = (nivel) => Math.min(CARGAS.max, CARGAS.base + Math.floor(nivel / CARGAS.niveis));
// Fração da vida máxima com que volta quem caiu numa vitória, e com que o grupo acorda na vila depois de perder.
export const VIDA_CAIDO = 0.25, VIDA_DERROTA = 0.5;

// `nivel`: aquele em que a vida e o ataque daqui valem (`fatorDoNivel`); chefes, torre e barricada não têm.
export const INIMIGOS = {
  'green-slime': { nome: 'Slime Verde', nivel: 1, xp: 8, moedas: 3, vida: 55, atk: 9, vel: 7, alt: 90, golpes: ['acido', 'chicote'], fracos: ['nucleo', 'fogo', 'perfuracao'], forte: 'impacto' },
  'blue-slime': { nome: 'Slime Azul', nivel: 2, xp: 14, moedas: 5, vida: 90, atk: 12, vel: 9, alt: 100, golpes: ['martelo', 'engolir'], fracos: ['cabeca', 'impacto', 'corte'], forte: 'fogo' },
  'red-slime': { nome: 'Slime Vermelho', moedas: 40, vida: 500, atk: 17, vel: 7, alt: 150, chefe: true, forte: 'fogo' },
  // `corpo` (goblins e esqueletos): cai em vez de achatar, tem peito e pernas no lugar do núcleo e da base, e não se funde nem engole
  'goblin-scout': { nome: 'Goblin Batedor', nivel: 4, xp: 18, moedas: 6, vida: 75, atk: 13, vel: 10, alt: 108, golpes: ['facada', 'roubo'], fracos: ['cabeca', 'impacto', 'corte'], forte: 'perfuracao', goblin: true, corpo: true },
  'hopper-goblin': { nome: 'Goblin Saltador', nivel: 5, xp: 22, moedas: 8, vida: 65, atk: 15, vel: 11, alt: 100, golpes: ['duplo', 'salto'], fracos: ['base', 'perfuracao', 'fogo'], forte: 'corte', goblin: true, corpo: true },
  'goblin-mage': { nome: 'Goblin Mago', moedas: 60, vida: 950, atk: 18, vel: 8, alt: 150, chefe: true, forte: 'fogo', goblin: true, corpo: true },
  // `osso`: cai em pedaços; tem peito e pernas como o goblin, e se levanta uma vez (GOLPES.levantar)
  'skeleton-warrior': { nome: 'Esqueleto Guerreiro', nivel: 6, xp: 30, moedas: 10, vida: 98, atk: 16, vel: 9, alt: 120, golpes: ['espadada', 'escudo'], fracos: ['base', 'impacto', 'fogo'], forte: 'perfuracao', osso: true, corpo: true },
  'temple-guard': { nome: 'Guarda do Templo', nivel: 8, xp: 38, moedas: 13, vida: 120, atk: 18, vel: 7, alt: 132, golpes: ['montante', 'varrida'], fracos: ['nucleo', 'impacto', 'corte'], forte: 'perfuracao', osso: true, corpo: true },
  'two-handed-skeleton': { nome: 'Esqueleto de Duas Mãos', moedas: 80, vida: 1138, atk: 26, vel: 7, alt: 185, chefe: true, forte: 'perfuracao', osso: true, corpo: true },
  'skeleton-mage': { nome: 'Esqueleto Mago', moedas: 100, vida: 1188, atk: 24, vel: 8, alt: 155, chefe: true, forte: 'fogo', osso: true, corpo: true },
  // os da Mina: só duas fraquezas e nenhum ponto forte. `furia`: com essa fração da vida ou menos, o ataque sobe
  'orc-warrior': { nome: 'Orc Guerreiro', nivel: 11, xp: 46, moedas: 16, vida: 150, atk: 21, vel: 9, alt: 136, golpes: ['machadada', 'grito'], fracos: ['cabeca', 'fogo'], corpo: true },
  'orc-berserker': { nome: 'Orc Berserker', nivel: 12, xp: 52, moedas: 18, vida: 130, atk: 24, vel: 11, alt: 132, golpes: ['machados'], fracos: ['base', 'perfuracao'], corpo: true, furia: { ferido: 0.5, atk: 1.3 } },
  'stone-golem': { nome: 'Golem de Pedra', nivel: 12, xp: 54, moedas: 19, vida: 210, atk: 20, vel: 6, alt: 140, golpes: ['soco', 'tremor'], fracos: ['nucleo', 'impacto'], corpo: true },
  'moss-golem': { nome: 'Golem de Musgo', nivel: 11, xp: 50, moedas: 18, vida: 180, atk: 19, vel: 6, alt: 138, golpes: ['cipo', 'musgo'], fracos: ['nucleo', 'fogo'], corpo: true },
  // os da Montanha, da Cidade Arcana e do Vulcão: um golpe leve e um especial cada
  'ghost-wraith': { nome: 'Espectro', nivel: 17, xp: 64, moedas: 23, vida: 640, atk: 15, vel: 10, alt: 140, golpes: ['espectral', 'sugar'], fracos: ['nucleo', 'fogo'], forte: 'corte', corpo: true },
  'ice-elemental': { nome: 'Elemental de Gelo', nivel: 17, xp: 68, moedas: 25, vida: 750, atk: 14, vel: 6, alt: 146, golpes: ['geada', 'congelar'], fracos: ['nucleo', 'impacto', 'fogo'], forte: 'perfuracao', corpo: true },
  'dark-knight': { nome: 'Cavaleiro Sombrio', nivel: 22, xp: 82, moedas: 31, vida: 1500, atk: 13, vel: 8, alt: 148, golpes: ['quebra', 'montante'], fracos: ['cabeca', 'impacto'], forte: 'corte', corpo: true },
  'shadow-stalker': { nome: 'Espreitador', nivel: 22, xp: 78, moedas: 29, vida: 1350, atk: 10, vel: 12, alt: 140, golpes: ['rasgo', 'sombra'], fracos: ['cabeca', 'fogo'], forte: 'impacto', corpo: true },
  'fire-elemental': { nome: 'Elemental de Fogo', nivel: 27, xp: 94, moedas: 37, vida: 1720, atk: 16, vel: 9, alt: 144, golpes: ['labareda', 'explosao'], fracos: ['nucleo', 'perfuracao'], forte: 'fogo', corpo: true },
  'blue-flame-elemental': { nome: 'Elemental Azul', nivel: 27, xp: 98, moedas: 39, vida: 1620, atk: 15, vel: 10, alt: 144, golpes: ['chama-azul', 'avivar'], fracos: ['base', 'impacto'], forte: 'fogo', corpo: true },
  // os chefes da Mina (vida e ataque medidos e aprovados em 26/12/2026)
  'iron-golem': { nome: 'Golem de Ferro', moedas: 140, vida: 3700, atk: 35, vel: 6, alt: 190, chefe: true, forte: 'corte', corpo: true, macico: true },
  'orc-shaman': { nome: 'Orc Xamã', moedas: 170, vida: 2700, atk: 44, vel: 8, alt: 165, chefe: true, forte: 'fogo', corpo: true },
  // o chefe da Montanha (vida e ataque propostos, à espera do ok). `macico`: pisa, soca e ergue os braços como o de Ferro (golpes.js e tatico.js)
  // `atkEm` (opcional): ataque próprio numa dificuldade, no lugar do `atk`, para o Fácil não travar quem não sai das áreas
  'glacial-golem': { nome: 'Golem Glacial', moedas: 200, vida: 6000, atk: 48, atkEm: { facil: 39.5 }, vel: 6, alt: 196, chefe: true, forte: 'corte', corpo: true, macico: true },
  // a torre da ponte e as barricadas dela (torre.js): não são bichos. `dobra`: o tipo de dano que rende o dobro nelas
  'torre-arco': { nome: 'Torre de arco', moedas: 100, vida: 1000, atk: 26, vel: 0, alt: 336, chefe: true, dobra: 'impacto' },
  barricada: { nome: 'Barricada', moedas: 0, vida: 60, atk: 0, vel: 0, alt: 66, dobra: 'impacto' },
};

// Golpes dos monstros na luta por turnos. Todo golpe é anunciado uma vez antes de sair.
export const GOLPES = {
  acido: { nome: 'Cuspe ácido', mult: 0.8, turnos: 2, queima: 0.35, abre: 1.2 }, // `queima`: fração do ataque por vez do herói; `abre`: dano a mais que ele sofre
  chicote: { nome: 'Chicote de gosma', mult: 1.1, quebraDefesa: true }, // derruba a defesa antes de bater
  martelo: { nome: 'Martelo de gosma', mult: 2.1, atordoa: true }, // uma vez erguendo, outra batendo; atordoa quem não se defendeu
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
  machadada: { nome: 'Machadada', mult: 1.3 },
  grito: { nome: 'Grito', atk: 1.25, vezes: 2, chance: 0.35 }, // os outros monstros de pé batem mais forte pelas `vezes` seguintes de cada um; não acumula
  machados: { nome: 'Dois machados', mult: 0.7, golpes: 2 }, // um aparo anula os dois
  soco: { nome: 'Soco pesado', mult: 2.1 }, // como o montante
  tremor: { nome: 'Tremor', mult: 0.75, alvos: 2 }, // como a varrida
  cipo: { nome: 'Cipó', mult: 0.9 }, // joga a vez do herói para o fim da rodada, uma vez por rodada; aparar ou defender anula
  musgo: { nome: 'Musgo', cura: 0.08, vezes: 3, ferido: 0.7, chance: 0.5 }, // com `ferido` da vida ou menos: recupera `cura` da máxima no começo das `vezes` seguintes dele
  espectral: { nome: 'Garra espectral', mult: 1.2 },
  sugar: { nome: 'Sugar alma', mult: 0.7, mp: 8, chance: 0.4 }, // tira `mp` do alvo; aparar ou defender anula
  geada: { nome: 'Garras de gelo', mult: 1.2 },
  congelar: { nome: 'Congelar', mult: 1.9, atordoa: true }, // como o martelo; golpe no peito cancela
  quebra: { nome: 'Quebra-escudo', mult: 1.2, quebraDefesa: true, chance: 0.6 }, // `chance` de procurar quem está defendendo
  rasgo: { nome: 'Rasgo duplo', mult: 0.7, golpes: 2 }, // um aparo anula os dois
  sombra: { nome: 'Sumir na sombra', corte: 0.5, chance: 0.35 }, // até a próxima vez dele, corta o dano no peito e na base; golpe na cabeça, ou de fogo, desfaz
  labareda: { nome: 'Labareda', mult: 0.75, alvos: 2 }, // como a varrida
  explosao: { nome: 'Explosão', mult: 1.3, todos: true }, // uma vez erguendo, outra batendo em todos os livres; o aparo cancela para todos, o golpe no peito também
  'chama-azul': { nome: 'Chama azul', mult: 0.9, furaArmadura: true }, // a armadura do herói não corta
  avivar: { nome: 'Avivar', atk: 1.25, vezes: 2, chance: 0.35 }, // o Grito
};
// O ataque do monstro agora: com o Grito de outro e, no Berserker ferido, a fúria.
export function ataqueDe(e) {
  const f = INIMIGOS[e.tex]?.furia;
  return e.atk * (e.grito ? GOLPES.grito.atk : 1) * (f && e.vida <= e.max * f.ferido ? f.atk : 1);
}
// Aparar anula o dano e o efeito, e quem aparou revida com `contra` vezes o ataque. O tempo para tocar está em DIFICULDADES.
export const APARAR = { contra: 1 };
// Onde mirar. `mult`: dano; o efeito de cada parte está em turnos.js. A parte atingida fica fechada até a próxima vez do monstro.
export const PARTES = {
  cabeca: { nome: 'Cabeça', mult: 0.9, erro: 0.45 }, // chance de o próximo golpe dele errar
  nucleo: { nome: 'Núcleo', goblin: 'Peito', mult: 1 }, // interrompe martelo erguido (não dois seguidos do mesmo slime) e fusão, solta quem foi engolido e devolve moedas
  base: { nome: 'Base', goblin: 'Pernas', mult: 0.9 }, // joga a vez dele para o fim e cancela o salto
};
// Cada monstro tem o seu ícone para cada parte (icones.js).
export const iconeDaParte = (tex, p) => (PARTES[p] ? `${p}-${INIMIGOS[tex].base ?? tex}` : p); // o elite usa o do monstro base
export const FECHADA = 0.5; // com as três fechadas ainda dá para bater, com metade do dano e sem efeito

// Fraquezas: a cada `ABATES` derrotados de um tipo, a próxima da lista `fracos` é revelada.
export const ABATES = 10, POR_FRAQUEZA = 0.1, CORTE_FORTE = 0.7, DANO_MESTRE = 0.05;
// Região do mapa: com todas as fraquezas dos seus monstros reveladas, o grupo ganha o Dano Mestre dela, que soma com os das outras.
export const REGIOES = [{ monstros: ['green-slime', 'blue-slime'] }, { monstros: ['goblin-scout', 'hopper-goblin'] }, { monstros: ['skeleton-warrior', 'temple-guard'] },
  { monstros: ['orc-warrior', 'orc-berserker', 'stone-golem', 'moss-golem'] }, // a Mina
  { monstros: ['ghost-wraith', 'ice-elemental'] }, { monstros: ['dark-knight', 'shadow-stalker'] }, { monstros: ['fire-elemental', 'blue-flame-elemental'] }]; // Montanha, Cidade Arcana e Vulcão
// O visitante da Infestação sai só destas primeiras regiões.
export const REGIOES_DA_INFESTACAO = 4;
export const reveladas = (abates, tex) => (INIMIGOS[tex].fracos ?? []).slice(0, Math.floor((abates[INIMIGOS[tex].base ?? tex] ?? 0) / ABATES)); // o elite conta como o base
export const mestres = (abates) => REGIOES.filter((r) => r.monstros.every((m) => reveladas(abates, m).length === INIMIGOS[m].fracos.length)).length;
export const textoMestre = (regioes) => `+${Math.round(regioes * DANO_MESTRE * 100)}%`; // arredonda: 3 x 0,05 dá 0,15000000000000002
// Quanto o golpe rende: o ponto forte corta; a fraqueza já revelada soma, se o golpe acertar nela; o Dano Mestre vale contra chefe.
export function rendimento(abates, tex, tipo, parte) {
  const m = INIMIGOS[tex], fracos = reveladas(abates, tex);
  return (m.forte === tipo ? CORTE_FORTE : 1) * (m.dobra === tipo ? 2 : 1) * (fracos.some((f) => f === tipo || f === parte) ? 1 + POR_FRAQUEZA * fracos.length : 1) * (m.chefe ? 1 + DANO_MESTRE * mestres(abates) : 1);
}

// Lutas em turnos, na ordem. `item` cai na vitória; `vida` e `atk` multiplicam os números dos monstros nesta luta.
export const LUTAS = [
  { inimigos: ['green-slime', 'green-slime'], xp: 30 },
  { inimigos: ['green-slime', 'blue-slime', 'green-slime'], xp: 40, vida: 1.15, atk: 1.25 },
  { inimigos: ['blue-slime', 'green-slime', 'blue-slime'], xp: 60, item: 'espada-aco', vida: 1.5, atk: 1.8 },
  { inimigos: ['goblin-scout', 'goblin-scout'], xp: 100, vida: 2.385, atk: 2.72 },
  { inimigos: ['goblin-scout', 'hopper-goblin', 'goblin-scout'], xp: 120, vida: 1.44, atk: 1.998 },
  { inimigos: ['hopper-goblin', 'goblin-scout', 'hopper-goblin'], xp: 150, vida: 1.44, atk: 1.912 },
  { inimigos: ['skeleton-warrior', 'skeleton-warrior'], xp: 180, vida: 2.16, atk: 3.23 },
  { inimigos: ['skeleton-warrior', 'skeleton-warrior', 'skeleton-warrior'], xp: 200, vida: 1.35, atk: 2.465 },
  { inimigos: ['skeleton-warrior', 'temple-guard', 'skeleton-warrior'], xp: 230, vida: 1.26, atk: 2.72 },
  { inimigos: ['temple-guard', 'temple-guard'], xp: 280, vida: 3.06, atk: 2.89 },
  { inimigos: ['temple-guard', 'skeleton-warrior', 'temple-guard'], xp: 310, vida: 2.34, atk: 2.55 },
  { inimigos: ['temple-guard', 'temple-guard', 'temple-guard'], xp: 350, vida: 1.89, atk: 2.72 },
  // Mina: fase 5, os golens, e fase 6, os orcs (números medidos e aprovados em 26/12/2026)
  { inimigos: ['stone-golem', 'moss-golem'], xp: 400, vida: 3.45, atk: 4.05 },
  { inimigos: ['moss-golem', 'stone-golem', 'moss-golem'], xp: 440, vida: 2.45, atk: 2.75 },
  { inimigos: ['stone-golem', 'moss-golem', 'stone-golem'], xp: 480, vida: 2.65, atk: 3.05 },
  { inimigos: ['orc-warrior', 'orc-berserker'], xp: 540, vida: 2.9, atk: 3.35 },
  { inimigos: ['orc-warrior', 'orc-berserker', 'orc-warrior'], xp: 590, vida: 2.15, atk: 2.3 },
  { inimigos: ['orc-berserker', 'orc-warrior', 'orc-berserker'], xp: 640, vida: 1.95, atk: 2.15 },
  // Montanha: fase 7, os mortos da neve (números propostos, à espera do ok)
  { inimigos: ['ghost-wraith', 'ghost-wraith'], xp: 700, vida: 0.9, atk: 8 },
  { inimigos: ['ghost-wraith', 'ice-elemental', 'ghost-wraith'], xp: 760, vida: 0.5, atk: 8.5 },
  { inimigos: ['ice-elemental', 'ghost-wraith', 'ice-elemental'], xp: 820, vida: 0.5, atk: 12 },
];

// O campo das lutas táticas, em casas [coluna, linha], e onde cada herói começa.
export const CAMPO = { cols: 12, linhas: 7, casa: 64, ox: 240, oy: 176, herois: { warrior: [2, 2], dwarf: [2, 4], mage: [0, 3], rogue: [1, 5] },
  sobra: [[1, 1], [0, 5], [1, 3], [0, 1], [2, 0], [2, 6], [0, 0]] }; // onde começa quem não tem lugar próprio em `herois`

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
  // Persegue quem leva as brasas (`portador`: o quanto esse herói bate a mais); quem provoca vence.
  'iron-golem': {
    tex: 'iron-golem', modo: 'chefe-5', xp: 700, tam: 2, mov: 3, em: [8, 2], obst: [], nivelBase: 13, vidaPorNivel: 0.15, portador: 1.25,
    marcas: ['punho', 'giro', 'chuva'],
    golpes: {
      punho: { nome: 'Punho de ferro', mult: 1.6 }, // faixa de duas casas, do chefe até a borda
      giro: { nome: 'Pisão', mult: 1.5, raio: 2 },
      chuva: { nome: 'Queda de pedras', mult: 0.9, soltas: 6 },
    },
  },
  // Atira de longe e se afasta. `cura`: fração da vida máxima que cada orc parado na fogueira recupera por turno.
  'orc-shaman': {
    tex: 'orc-shaman', modo: 'chefe-6', xp: 900, brasa: 3, tam: 1, mov: 2, alc: 4, foge: true, em: [8, 3], obst: [], nivelBase: 14, vidaPorNivel: 0.15,
    basico: { mult: 1.2 },
    marcas: ['bola', 'chamar', 'fogueira'],
    golpes: {
      bola: { nome: 'Fogo verde', mult: 1.6, raio: 1 },
      chamar: { nome: 'Chamar o clã', tex: 'orc-warrior', vivos: 2, em: [[11, 0], [11, 6], [6, 0], [6, 6]] },
      fogueira: { nome: 'Fogueira do clã', mult: 1.2, raio: 1, turnos: 2, resto: 0.6, cura: 0.06 },
    },
  },
  // A torre de arco na ponte entre a floresta e as Ruínas (torre.js). Não anda; luta-se do mapa, fora das etapas.
  // `agua`: linhas do campo que são rio e ninguém pisa. `pecas`: as barricadas, de uma casa cada.
  'torre-arco': {
    tex: 'torre-arco', modo: 'chefe-torre', xp: 220, torre: true, tam: 3, mov: 0, em: [9, 2], fundo: 'ponte', agua: [0, 6], obst: [], nivelBase: 6, vidaPorNivel: 0.2,
    pecas: { tex: 'barricada', em: [[4, 2], [4, 3], [4, 4], [7, 1], [7, 2], [7, 4], [7, 5]] },
    basico: { mult: 1 },
    fogo: { turnos: 2, dano: 0.05 }, // em chamas pelo Mago: `dano` é a fração da vida da torre perdida por turno
    queda: { protegido: 2 }, // depois de o arqueiro voltar, por quantos turnos ele não cai de novo
    marcas: ['rajada', 'chuva', 'chamar'],
    golpes: {
      rajada: { nome: 'Rajada de flechas', mult: 1.4, linhas: 2, barricada: 0.5 }, // `barricada`: fração do dano que ela leva
      chuva: { nome: 'Chuva de flechas', mult: 0.8, herois: 3, soltas: 4 },
      chamar: { nome: 'Chamar defensores', tex: 'goblin-scout', vivos: 2, em: [[8, 1], [8, 5]] },
    },
  },
};

// `guarda`: sem herói a até tantas casas, o chefe volta para onde começou em vez de perseguir. `peito`: onde a brasa brilha nele, em fração da figura.
// O Golem Glacial guarda a estrada do sino. `requer` da etapa dele está em ETAPAS.
CHEFES['glacial-golem'] = {
  tex: 'glacial-golem', modo: 'chefe-7', xp: 1100, brasa: 4, tam: 2, mov: 3, guarda: 5, em: [8, 2], obst: [], nivelBase: 18, vidaPorNivel: 0.15, peito: [0.5, 0.56],
  reforco: { com: 0.5, tex: 'ghost-wraith', quantos: 1, em: [[11, 1], [11, 5], [11, 3]] }, // um só, na primeira casa livre
  marcas: ['punho', 'cruz', 'giro', 'chuva'],
  golpes: {
    punho: { nome: 'Punho de gelo', mult: 1.1 },
    cruz: { nome: 'Fenda de gelo', mult: 1.2, turnos: 2, resto: 0.5 },
    giro: { nome: 'Pisão glacial', mult: 1.5, raio: 2 },
    chuva: { nome: 'Queda de gelo', mult: 0.6, soltas: 6 },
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
  { luta: LUTAS[12], lugar: 16, conversa: 'f5-luta1' },
  { luta: LUTAS[13], lugar: 17, conversa: 'f5-luta2' },
  { luta: LUTAS[14], lugar: 18, conversa: 'f5-luta3' },
  { chefe: CHEFES['iron-golem'], lugar: 19, conversa: 'f5-chefe' },
  { luta: LUTAS[15], lugar: 20, conversa: 'f6-luta1' },
  { luta: LUTAS[16], lugar: 21, conversa: 'f6-luta2' },
  { luta: LUTAS[17], lugar: 22, conversa: 'f6-luta3' },
  { chefe: CHEFES['orc-shaman'], lugar: 23, conversa: 'f6-chefe', requer: 'mapa2' }, // `requer`: a missão sem a qual não se chega (missoes.js)
  { luta: LUTAS[18], lugar: 24, conversa: 'f7-luta1' },
  { luta: LUTAS[19], lugar: 25, conversa: 'f7-luta2' },
  { luta: LUTAS[20], lugar: 26, conversa: 'f7-luta3' },
  { chefe: CHEFES['glacial-golem'], lugar: 27, conversa: 'f7-chefe', requer: 'mapa5' },
];
export const ETAPA_FLORESTA = 4; // a primeira da floresta: antes dela, a fase 1 acabou
export const ETAPA_RUINAS = 8, ETAPA_TEMPLO = 12; // a primeira das Ruínas (fase 3) e a do templo enterrado (fase 4)
export const ETAPA_MINA = 16, ETAPA_ORCS = 20; // a primeira contra os golens (fase 5) e contra os orcs (fase 6)
export const ETAPA_POS_MINA = ETAPAS.findIndex((e) => e.chefe === CHEFES['orc-shaman']) + 1; // com o segundo chefe da Mina caído
export const ETAPA_MONTANHA = 24, ETAPA_POS_MONTANHA = 28; // a primeira da Montanha (fase 7) e a de depois do Golem Glacial
export const ETAPA_FIM = ETAPAS.length;

// Dificuldade escolhida no título: multiplica a vida e o ataque de todo monstro; `aparar`: até quantos ms antes do golpe o toque vale. XP, moedas e itens não mudam (só o chefe da Mina na Infestação, que no Difícil não sobe de nível, paga a XP sem o aumento).
export const DIFICULDADES = { facil: { nome: 'Fácil', vida: 1, atk: 1, aparar: 240 }, padrao: { nome: 'Padrão', vida: 1.3, atk: 1.3, aparar: 180 }, dificil: { nome: 'Difícil', vida: 1.5, atk: 1.5, aparar: 130 } };

// Luta contra os slimes soltos no mapa: XP de cada um; o que cai está em DROP (itens.js).
// `regiao`: id da região em mapa.json, onde a luta acontece; só fica na luta quando o lugar tem nível.
// `mais`: níveis da Infestação; `visita`: { i, era }, o monstro de outra região e o que ele tomou o lugar, de quem herda o nível.
// `piso`: o nível de quem acompanha o grupo (ACOMPANHA), fixado ao começar a luta.
export function lutaSolta(inimigos, regiao, { mais, visita, piso, capitao, feridos } = {}) {
  const luta = { inimigos, solta: true, ...(nivelDoLugar(regiao) && { regiao }), ...(piso && { piso }), ...(mais && { mais }), ...(visita && { visita }), ...(capitao && { capitao }),
    ...(feridos === true && { feridos, vida: RONDA.feridos }) }; // o grupo que os soldados já vinham enfrentando; o prêmio é o mesmo
  return { ...luta, xp: inimigos.reduce((a, _, i) => a + xpNaLuta(luta, i), 0) };
}

// Infestação (aprovada em 26/12/2026): começa ao entrar na cidade da Montanha com a média do grupo em `nivel` ou mais, e acaba quando o
// segundo chefe da Mina cai. Enquanto dura, as lutas soltas sobem `resto` níveis; as da Mina, `mina`; os `chefes` dela e quem eles chamam, `chefe`,
// que depende da dificuldade: no Difícil eles já são duros sem nível a mais.
export const INFESTACAO = { nivel: 14, resto: 10, mina: 5, chefe: { facil: 1, padrao: 1, dificil: 0 }, chefes: ['iron-golem', 'orc-shaman'] };
export const maisDaInfestacao = (regiao) => (regiao === 'mina' ? INFESTACAO.mina : INFESTACAO.resto);

// Cada nível a mais soma isto à vida e ao ataque: dos heróis (`atributos`) e dos monstros.
export const POR_NIVEL = 0.18;
const forcaDoNivel = (nivel) => 1 + POR_NIVEL * (nivel - 1);
// Regiões em que os monstros soltos sobem até o nível do lugar; nas outras, cada um fica no `nivel` dele.
export const NIVEL_DA_REGIAO = { montanha: 17, arcana: 22, vulcao: 27 };
export const nivelDoLugar = (regiao) => (Object.hasOwn(NIVEL_DA_REGIAO, regiao) ? NIVEL_DA_REGIAO[regiao] : 0);
// Regiões em que os monstros soltos acompanham a média do grupo, de `de` a `ate` (aprovado em 26/12/2026); abaixo de `de`, cada um no nível dele.
export const ACOMPANHA = { mina: { de: 12, ate: 18 } };
export function pisoDaRegiao(regiao, media) {
  const a = Object.hasOwn(ACOMPANHA, regiao) ? ACOMPANHA[regiao] : null;
  return a && media >= a.de ? Math.min(a.ate, media) : 0;
}
// Quanto o monstro cresce nessa região: o lugar só sobe, nunca desce. `mais`: níveis a somar por cima. Sem `nivel`, 1.
export function fatorDoNivel(tex, regiao, mais = 0) {
  const { nivel } = INIMIGOS[tex];
  return nivel ? forcaDoNivel(Math.max(nivel, nivelDoLugar(regiao)) + mais) / forcaDoNivel(nivel) : 1;
}
// A XP cresce junto, arredondada por monstro; o elite vale a do monstro base, as vezes que ele já valia.
const xpCom = (tex, fator) => {
  const m = INIMIGOS[tex], base = INIMIGOS[m.base ?? tex];
  return Math.round(base.xp * fator) * (m.xp / base.xp);
};
export const xpDoMonstro = (tex, regiao, mais = 0) => xpCom(tex, fatorDoNivel(tex, regiao, mais));
// O nível do monstro `i` de uma luta: o do lugar ou o do grupo (ou o dele, se maior), mais o da Infestação.
export const nivelNaLuta = ({ inimigos, regiao, piso = 0, mais = 0, visita }, i) => Math.max(INIMIGOS[visita?.i === i ? visita.era : inimigos[i]].nivel ?? 0, nivelDoLugar(regiao), piso) + mais;
export function fatorNaLuta(luta, i) {
  const { nivel } = INIMIGOS[luta.inimigos[i]];
  return doNivel(luta, i, nivel) * Math.sqrt(forcaDoCapitao(luta)); // a da vida e a do ataque: as duas juntas dão a força do capitão
}
const doNivel = (luta, i, nivel) => (nivel ? forcaDoNivel(nivelNaLuta(luta, i)) / forcaDoNivel(nivel) : 1);
// Capitães (26/12/2026): o grupo do mapa ou da emboscada que vence o time espera a revanche. `capitao`, na luta: { v: vitórias dele, n } (grupo do
// mapa) ou { v, id } (o que veio de emboscada). Cada vitória soma `soma` à força, até `vitorias`: a XP e as moedas levam a força cheia, e a vida e o
// ataque, a raiz dela cada um (1,22, 1,41 e 1,58). Os de emboscada
// esperam num ponto a mais de `longe` px de entrada, lugar, baú e grupo, no máximo `emboscadas` de cada vez.
export const IDS_DAS_REGIOES = ['vila', 'floresta', 'ruinas', 'mina', 'montanha', 'arcana', 'vulcao']; // as de mapa.json, para conferir o salvo
export const CAPITAO = { soma: 0.5, vitorias: 3, emboscadas: 5, longe: 120 };
export const forcaDoCapitao = ({ capitao } = {}) => 1 + CAPITAO.soma * (capitao?.v ?? 0);
export const MAPA = { largura: 3712, altura: 1440 }; // o tamanho do mapa-múndi, para conferir o salvo antes de dados/mapa.json chegar
export const TORRE_NO_MAPA = [680, 548]; // a torre, na ponte entre a floresta e as Ruínas
export const xpNaLuta = (luta, i) => xpCom(luta.inimigos[i], doNivel(luta, i, INIMIGOS[luta.inimigos[i]].nivel) * forcaDoCapitao(luta)); // a XP leva a força cheia
// O chefe não tem `nivel`: os níveis a mais contam a partir de `nivelBase`.
export const fatorDoChefe = (tex, mais) => forcaDoNivel(CHEFES[tex].nivelBase + mais) / forcaDoNivel(CHEFES[tex].nivelBase);

// Emboscada no mapa: depois de `folga` ms andando sem luta, a chance é constante, com `media` ms até pegar. De `min` a `max` monstros (o último só
// com a média de níveis de quem está em campo a partir de `cheio`),
// sorteados entre os da região de REGIOES onde o grupo está (`regiao`: id da região em mapa.json -> posição em REGIOES).
export const EMBOSCADA = { folga: 30000, media: 10000, min: 2, max: 4, cheio: 8, regiao: { vila: 0, floresta: 1, ruinas: 2, mina: 3, montanha: 4, arcana: 5, vulcao: 6 } };

// XP acumulada para chegar a cada nível (posição 0 = nível 1). A história leva ao 3; a floresta, ao 5; o resto, até o 10, vem de farmar no mapa.
export const XP_NIVEL = [0, 60, 130, 330, 600, 950, 1400, 1950, 2600, 3400, 4350, 5450, 6750, 8250, 9950, 11900, 14100, 16550, 19250, 22250,
  25600, 29300, 33350, 37750, 42550, 47750, 53350, 59350, 65850, 72850]; // até o nível 30; o que passar do último fica guardado
export const nivelDe = (xp) => XP_NIVEL.filter((x) => xp >= x).length;
// `veste`: o que o herói usa, { lugar: item }. `protecao` é a fração do dano que a armadura corta.
export function atributos(cls, nivel, veste) {
  const h = HEROIS[cls], k = forcaDoNivel(nivel), base = Math.round(h.atk * k), armadura = somaDe(veste, 'Armadura');
  // a melhoria da armadura multiplica a vida do nível; a fivela soma por fora
  const vida = Math.round(h.vida * k * (1 + VIDA_POR_MELHORIA * melhoriaDaArmadura(veste))) + somaDe(veste, 'Vida');
  const at = { vida, mp: h.mp + MP_POR_NIVEL * (nivel - 1) + somaDe(veste, 'MP'), atk: base + somaDe(veste, 'Ataque'), vel: h.vel, armadura, protecao: corteDe(armadura) };
  if (h.ataques) at.atkPerto = base + somaDe(veste, 'Ataque', true); // o golpe de perto usa a adaga, e não o arco
  return at;
}
export const vidaDoChefe = (nivel, tex = 'red-slime') => Math.round(INIMIGOS[tex].vida * (1 + CHEFES[tex].vidaPorNivel * Math.max(0, nivel - CHEFES[tex].nivelBase)));
// Item com o mesmo nome em mais de um herói (os escudos): a descrição diz de quem é. Nos outros, null.
// `liberados`: com o Paladino no grupo, a espada e o escudo do Guerreiro deixam de ser só dele.
export const exclusivoDe = (id, liberados = []) => (ITENS[id].de && !(ITENS[id].de !== 'paladin' && liberados.includes('paladin') && serveEm(id, 'paladin')) && Object.values(ITENS).filter((i) => i.nome === ITENS[id].nome).length > 1 ? `Exclusivo ${HEROIS[ITENS[id].de].do ?? 'do'} ${HEROIS[ITENS[id].de].nome}` : null);
export const apoiosDe = (cls, nivel) => (HEROIS[cls].apoio ?? []).filter((a) => nivel >= a.nivel);
// Dano que de fato entra: a armadura vestida corta `protecao`, a defesa corta pela metade (turnos), a Muralha corta a sua fração (tático)
// e a poção de proteção, a dela. Os cortes se multiplicam; entre as magias (Muralha, Manto de brasa e Casca de pedra) vale só o maior, até TETO_MAGIA.
// `u.forca[id]`: a magia com a força do livro de quem a lançou (comDegrau); sem isso, vale a da tabela.
export const magiaEm = (u, id) => (u.efeitos?.[id] ? u.forca?.[id] ?? MAGIAS[id] : null);
const corteDeMagia = (u) => Math.min(TETO_MAGIA, Math.max(u.armadura?.corte ?? 0, magiaEm(u, 'manto')?.corte ?? 0, magiaEm(u, 'casca')?.corte ?? 0));
// `furaArmadura`: a Chama azul passa pela armadura; a defesa, a magia e a poção continuam valendo.
export function danoEm(u, dano, { furaArmadura } = {}) {
  if (u.protecao && !furaArmadura) dano *= 1 - u.protecao;
  if (u.defendendo) dano /= 2;
  if (u.acido) dano *= GOLPES.acido.abre;
  dano *= 1 - corteDeMagia(u);
  if (u.pocao?.['pocao-protecao']) dano *= 1 - u.pocao['pocao-protecao'].corte;
  return Math.max(1, Math.round(dano));
}
// Guardar (Paladino): quem leva o golpe mirado em `h`, e a fração que entra. No tabuleiro (`c`), só com o guardião a até `casas`
// dele; caído ou engolido, o guardião não guarda. As marcas de chefe no chão não passam por aqui.
export function quemLeva(h) {
  const g = h.guarda;
  if (!g?.por.vivo || g.por.preso || (g.por.c !== undefined && Math.abs(g.por.c - h.c) + Math.abs(g.por.r - h.r) > g.casas)) return [h, 1];
  return [g.por, 1 - g.corte];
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
// A Mina: o túnel (fase 5) e a forja do clã (fase 6). O chão é medido na arte inteira (1280x720), sem trilhos, carros, tendas, bigornas, buracos e neve.
const CHAO_TUNEL = [[328, 318], [378, 303], [547, 293], [616, 271], [720, 271], [775, 313], [855, 348], [944, 348], [979, 378], [974, 417], [1014, 442],
  [1014, 455], [974, 467], [974, 547], [994, 564], [919, 561], [845, 571], [795, 591], [730, 621], [586, 614], [447, 626], [388, 641],
  [348, 646], [383, 601], [393, 566], [378, 522], [328, 484], [268, 472], [278, 442], [308, 412], [333, 373], [333, 343]];
const CHAO_FORJA = [[338, 358], [412, 345], [517, 330], [586, 298], [711, 298], [758, 348], [825, 345], [894, 338], [969, 353], [966, 388], [944, 422],
  [974, 442], [959, 477], [944, 527], [989, 552], [989, 566], [919, 561], [845, 576], [795, 596], [730, 629], [596, 621], [447, 621],
  [388, 631], [363, 641], [385, 586], [378, 547], [348, 517], [298, 492], [271, 467], [278, 437], [308, 407], [330, 373]];
// Todo lugar da Mina é um recorte da arte: [esquerda, topo, largura], os mesmos de ferramentas/preparar_jogo.py. Escolhidos para os
// lugares fixos da luta (cenas/turnos.js) e o tabuleiro do chefe (CAMPO) caírem em chão limpo. O grupo entra pela esquerda.
const mina = (fundo, chao, [x0, y0, larg], espelhar, inicio, saida, tom, tomLuta) =>
  ({ fundo, inicio, saida, chao: chao.map(recortar(x0, y0, espelhar, 1280 / larg)), tom, tomLuta, zoomLuta: 1.25 });
// A Montanha (fase 7): o pátio debaixo do portão, três recortes da mesma arte (mina() recorta qualquer arte de 1280x720), cada vez mais frio.
const CHAO_MONTANHA = [[258, 378], [348, 328], [447, 298], [596, 293], [770, 288], [870, 278], [944, 348], [1044, 393], [1083, 427], [994, 477],
  [944, 522], [845, 532], [795, 571], [646, 586], [547, 537], [447, 522], [348, 457], [278, 412]];
const serra = (fundo, corte, espelhar, inicio, saida, tom, tomLuta) => mina(fundo, CHAO_MONTANHA, corte, espelhar, inicio, saida, tom, tomLuta);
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
  // Mina: os golens (fase 5), à luz das lanternas, e os orcs (fase 6), mais quente e mais fundo. O túnel dos carros e a forja do clã.
  mina('mina', CHAO_TUNEL, [190, 110, 900], false, [370, 512], [939, 441], 0xfff4e6, 0xfff6ea),
  mina('mina-2', CHAO_TUNEL, [140, 40, 1000], false, [397, 550], [909, 486], 0xf2e6d8, 0xf6eade),
  mina('mina-3', CHAO_TUNEL, [210, 90, 1000], true, [474, 486], [922, 422], 0xe0e4f8, 0xe8ecfa),
  mina('mina', CHAO_TUNEL, [190, 110, 900], false, [370, 512], [939, 441], 0xccd0ec, 0xdadef2),
  mina('mina-orcs', CHAO_FORJA, [180, 120, 900], false, [384, 498], [953, 427], 0xf4d8c4, 0xf8e2d0),
  mina('mina-orcs-2', CHAO_FORJA, [140, 50, 1020], false, [389, 527], [891, 464], 0xecc8b4, 0xf0d4c2),
  mina('mina-orcs-3', CHAO_FORJA, [200, 80, 980], true, [444, 509], [901, 444], 0xe4b8a8, 0xeac8ba),
  mina('mina-orcs', CHAO_FORJA, [180, 120, 900], false, [384, 498], [953, 427], 0xd8a8a0, 0xe0bab2),
  serra('montanha', [183, 40, 960], false, [380, 490], [920, 420], 0xeef4ff, 0xf4f8ff),
  serra('montanha-2', [100, 80, 940], false, [600, 500], [920, 430], 0xdce6fc, 0xe4ecfc),
  serra('montanha-3', [230, 80, 880], true, [400, 500], [930, 430], 0xc8d6f8, 0xd4def8),
  serra('montanha', [183, 40, 960], false, [380, 490], [920, 420], 0xb4c4ee, 0xc4d2f4),
];
// A luta na Montanha, na Cidade Arcana e no Vulcão tem o fundo da região (fora de LUGARES, que são os da história e têm miniatura no mapa).
export const CENARIOS_DE_REGIAO = {
  montanha: { fundo: 'regiao-montanha', tomLuta: 0xffffff, zoomLuta: 1.25 },
  arcana: { fundo: 'regiao-arcana', tomLuta: 0xffffff, zoomLuta: 1.25 },
  vulcao: { fundo: 'regiao-vulcao', tomLuta: 0xffffff, zoomLuta: 1.25 },
};
// Os de sempre: a história só abre o mapa depois que todos eles entram.
export const TURMA = ['warrior', ...Object.keys(vila.pessoas)];
export const AMANHECER = { ...vila, tom: 0xffe2c0, tomLuta: 0xffffff };
// Fundo das telas de fora da luta: o lugar onde a história está (no fim, o último).
export const lugarDaEtapa = (etapa) => LUGARES[Math.min(etapa, LUGARES.length - 1)];
