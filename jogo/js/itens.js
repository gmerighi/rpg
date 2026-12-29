// Itens, raridades, poções e baús: o que existe, quanto vale e como se sorteia. Balanceamento de itens se mexe só aqui.
// Um item guardado é { id, r }: `id` aponta para ITENS e `r` é a raridade sorteada quando ele caiu.
// `duas`: ocupa as duas mãos. `perto`: o ataque vale só no golpe de perto (a adaga do Ladino). `deFrente`: a arte não é na diagonal.
import { CHEGAM_DEPOIS } from './dados.js';
import { sorte } from './sorte.js';
const arma = (de, n, nome, v, extra) => ({ nome, de, n, v, img: `arma-${de}-${n}`, tipo: 'Armas', lugar: 'arma', dado: 'Ataque', ...extra });
const mao = (de, lugar, nome, v, img, extra) => ({ nome, de, v, img: `arma-${img}`, tipo: 'Armas', lugar, dado: 'Ataque', ...extra });
// Arma de loja: `cidade` é a única que a vende, por `preco` (a versão rara, três vezes).
const daLoja = (cidade, preco) => ({ deLoja: true, cidade, preco });
export const ITENS = {
  'espada-gasta': arma('warrior', 1, 'Espada gasta', 0), 'espada-aco': arma('warrior', 5, 'Espada de aço', 5),
  'cajado-galho': arma('mage', 1, 'Cajado de galho', 0, { duas: true }), 'cajado-cristal': arma('mage', 5, 'Cajado de cristal', 6, { duas: true }),
  'arco-simples': arma('rogue', 1, 'Arco simples', 0), 'arco-reforcado': arma('rogue', 5, 'Arco reforçado', 4),
  'martelo-pedra': arma('dwarf', 1, 'Martelo de pedra', 0), 'martelo-ferro': arma('dwarf', 5, 'Martelo de ferro', 4),
  'cetro-ferro': arma('priestess', 1, 'Cetro de ferro', 0, { duas: true }), 'cetro-bronze': arma('priestess', 5, 'Cetro de bronze', 5, { duas: true }),
  'lanterna-mina': arma('necromancer', 1, 'Lanterna de mina', 0, { duas: true, deFrente: true }),
  'lanterna-bronze': arma('necromancer', 5, 'Lanterna de bronze', 5, { duas: true, deFrente: true }),
  espadao: mao('warrior', 'arma', 'Espadão de aço', 8, 'warrior-duas', { duas: true }),
  'martelo-guerra': mao('dwarf', 'arma', 'Martelo de guerra', 6, 'dwarf-duas', { duas: true }),
  // `deLoja`: só na loja da cidade dela; não cai de monstro, não sai de baú nem entra na banca
  'espada-ruinas': arma('warrior', 10, 'Espada das ruínas', 8, daLoja('ruinas', 150)), 'cajado-jade': arma('mage', 10, 'Cajado de jade', 9, { duas: true, ...daLoja('ruinas', 150) }),
  'arco-negro': arma('rogue', 10, 'Arco de ferro negro', 7, daLoja('ruinas', 150)), 'martelo-entalhado': arma('dwarf', 10, 'Martelo entalhado', 7, daLoja('ruinas', 150)),
  'cetro-sol': arma('priestess', 10, 'Cetro do sol', 8, { duas: true, ...daLoja('ruinas', 150) }),
  'lanterna-prata': arma('necromancer', 10, 'Lanterna de prata', 8, { duas: true, deFrente: true, ...daLoja('mina', 150) }),
  'varinha-galho': mao('mage', 'arma', 'Varinha de galho', 0, 'varinha-1'), 'varinha-cristal': mao('mage', 'arma', 'Varinha de cristal', 4, 'varinha-5'),
  orbe: mao('mage', 'apoio', 'Orbe', 3, 'orbe', { deFrente: true }),
  'livro-magia': mao('mage', 'apoio', 'Livro de magia', 10, 'livro', { dado: 'MP', deFrente: true }),
  'adaga-gasta': mao('rogue', 'apoio', 'Adaga gasta', 0, 'adaga-1', { perto: true }), 'adaga-aco': mao('rogue', 'apoio', 'Adaga de aço', 4, 'adaga-5', { perto: true }),
};
// As armas dos níveis 15 a 30, na ordem destas lojas: [nível, cidade, preço]. As do 30 ainda não têm loja (o Vulcão vem depois).
const LOJAS_DE_ARMA = [[15, 'mina', 300], [20, 'montanha', 600], [25, 'arcana', 1000], [30, 'vulcao', 1500]];
const ALTAS = {
  warrior: [{}, ['espada-geada', 'Espada da geada', 11], ['espada-sol', 'Espada do sol', 14], ['lamina-osso', 'Lâmina de osso', 17], ['espada-celeste', 'Espada celeste', 20]],
  mage: [{ duas: true }, ['cajado-runico', 'Cajado rúnico', 12], ['cajado-fogo-vivo', 'Cajado de fogo vivo', 15], ['cajado-estrelas', 'Cajado das estrelas', 18], ['cajado-aurora', 'Cajado da aurora', 21]],
  rogue: [{}, ['arco-vento', 'Arco do vento', 10], ['arco-noite', 'Arco da noite', 12], ['arco-penas', 'Arco de penas', 15], ['arco-vazio', 'Arco do vazio', 18]],
  dwarf: [{}, ['martelo-trovao', 'Martelo do trovão', 10], ['martelo-magma', 'Martelo de magma', 13], ['martelo-colosso', 'Martelo do colosso', 16], ['martelo-primeira-forja', 'Martelo da primeira forja', 19]],
  priestess: [{ duas: true }, ['cetro-prata', 'Cetro de prata', 11], ['cetro-lua', 'Cetro da lua', 14], ['cetro-marfim', 'Cetro de marfim', 17], ['cetro-alvorada', 'Cetro da alvorada', 20]],
  necromancer: [{ duas: true, deFrente: true }, ['lanterna-cristal', 'Lanterna de cristal', 11], ['lanterna-ouro', 'Lanterna de ouro', 14], ['lanterna-osso', 'Lanterna de osso', 17], ['lanterna-eterna', 'Lanterna eterna', 20]],
};
for (const [de, [extra, ...armas]] of Object.entries(ALTAS)) {
  armas.forEach(([id, nome, v], k) => { const [n, cidade, preco] = LOJAS_DE_ARMA[k]; ITENS[id] = arma(de, n, nome, v, { ...extra, ...daLoja(cidade, preco) }); });
}
export const precoDaArma = (id, r = 'comum') => ITENS[id].preco * (r === 'raro' ? 3 : 1);
for (const de of ['warrior', 'mage', 'dwarf']) {
  for (const [n, nome, v] of [[5, 'Escudo de aço', 8], [10, 'Escudo ornado', 13], [15, 'Escudo da geada', 15], [20, 'Escudo do sol', 17], [25, 'Escudo de osso', 19], [30, 'Escudo celeste', 21]]) ITENS[`${de}-escudo-${n}`] = mao(de, 'apoio', nome, v, `escudo-${n}`, { n, dado: 'Armadura', deFrente: true });
}
// Quem pode levar uma segunda arma de uma mão na outra mão.
export const DUAS_ARMAS = ['warrior', 'dwarf', 'paladin'];
// Quem usa: o dono da peça ou, sem dono, qualquer um. O Paladino usa também as espadas e os escudos do Guerreiro.
export const serveEm = (id, cls) => {
  const it = ITENS[id];
  return it.de === null ? !!cls : it.de === cls || (cls === 'paladin' && it.de === 'warrior' && (it.lugar === 'arma' || it.lugar === 'apoio'));
};
// Para quem vai a peça pedida para `cls`: ele mesmo, se lhe serve; senão o dono dela (null: sem dono e sem herói).
export const quemUsa = (id, cls) => (cls && serveEm(id, cls) ? cls : ITENS[id].de);
export const cabeEm = (id, cls, lugar) => {
  const it = ITENS[id];
  return serveEm(id, cls) && (it.lugar === lugar || (lugar === 'apoio' && it.lugar === 'arma' && !it.duas && DUAS_ARMAS.includes(cls)));
};
// Roupas: `n` é o conjunto da arte (5, 10, 15 ou 25); o id é herói-lugar-conjunto.
const conjunto = (de, n, pecas) => {
  for (const [lugar, [nome, v]] of Object.entries(pecas)) ITENS[`${de}-${lugar}-${n}`] = { nome, de, n, v, img: `icone-${de}-${lugar}-${n}`, tipo: 'Roupas', lugar, dado: 'Armadura' };
};
conjunto('warrior', 5, { cabeca: ['Elmo de aço', 3], corpo: ['Peitoral de aço', 6], maos: ['Manoplas de aço', 2], pernas: ['Joelheiras de aço', 2], pes: ['Grevas de aço', 2] });
conjunto('warrior', 10, { corpo: ['Peitoral do capitão', 9], maos: ['Manoplas do capitão', 3], pernas: ['Joelheiras do capitão', 3], pes: ['Grevas do capitão', 3] });
conjunto('mage', 5, { cabeca: ['Capuz azul', 1], corpo: ['Manto azul', 3] });
conjunto('mage', 10, { cabeca: ['Capuz do bosque', 2], corpo: ['Manto do bosque', 5] });
conjunto('rogue', 5, { cabeca: ['Capuz de caça', 1], corpo: ['Couro de caça', 4], maos: ['Braceletes de caça', 1], pernas: ['Calça de caça', 1], pes: ['Botas de caça', 1] });
conjunto('rogue', 10, { cabeca: ['Capuz sombrio', 2], corpo: ['Couro reforçado', 6], maos: ['Braceletes reforçados', 2], pernas: ['Joelheiras reforçadas', 2], pes: ['Botas reforçadas', 2] });
conjunto('dwarf', 5, { corpo: ['Cota de malha', 5], maos: ['Luvas de couro', 2], pernas: ['Calça escura', 1], pes: ['Botas de couro', 1] });
conjunto('dwarf', 10, { corpo: ['Placas do clã', 8], maos: ['Manoplas do clã', 3], pernas: ['Joelheiras do clã', 3], pes: ['Grevas do clã', 3] });
conjunto('priestess', 5, { corpo: ['Sobreveste do templo', 3], maos: ['Luvas do templo', 1], pes: ['Botas de viagem', 1] });
conjunto('priestess', 10, { cabeca: ['Tiara de ouro', 1], corpo: ['Vestes do sol', 5], maos: ['Manoplas douradas', 2], pes: ['Botas douradas', 2] });
conjunto('necromancer', 5, { corpo: ['Casaco dos sinos', 3], pes: ['Botas de sineiro', 1] });
conjunto('necromancer', 10, { corpo: ['Sobretudo de prata', 5], maos: ['Braçadeiras de prata', 2], pes: ['Grevas de prata', 2] });
conjunto('warrior', 15, { cabeca: ['Elmo da geada', 4], corpo: ['Peitoral da geada', 11], maos: ['Manoplas da geada', 4], pernas: ['Joelheiras da geada', 4], pes: ['Grevas da geada', 4] });
conjunto('warrior', 25, { cabeca: ['Elmo de osso', 5], corpo: ['Peitoral de osso', 14], maos: ['Manoplas de osso', 5], pernas: ['Joelheiras de osso', 5], pes: ['Grevas de osso', 5] });
conjunto('dwarf', 15, { cabeca: ['Elmo do trovão', 4], corpo: ['Placas do trovão', 10], maos: ['Manoplas do trovão', 3], pernas: ['Joelheiras do trovão', 4], pes: ['Grevas do trovão', 3] });
conjunto('dwarf', 25, { cabeca: ['Elmo do colosso', 5], corpo: ['Placas do colosso', 13], maos: ['Manoplas do colosso', 4], pernas: ['Joelheiras do colosso', 5], pes: ['Grevas do colosso', 4] });
conjunto('rogue', 15, { cabeca: ['Capuz do vento', 2], corpo: ['Couro do vento', 8], maos: ['Braceletes do vento', 2], pernas: ['Joelheiras do vento', 3], pes: ['Botas do vento', 2] });
conjunto('rogue', 25, { cabeca: ['Capuz da fênix', 3], corpo: ['Casaco da fênix', 11], maos: ['Braceletes da fênix', 3], pernas: ['Calça da fênix', 4], pes: ['Botas da fênix', 3] });
conjunto('mage', 15, { cabeca: ['Capuz rúnico', 3], corpo: ['Manto rúnico', 7] });
conjunto('mage', 25, { cabeca: ['Capuz das estrelas', 4], corpo: ['Manto das estrelas', 10] });
conjunto('priestess', 15, { corpo: ['Vestes de prata', 9], maos: ['Manoplas de prata', 2], pes: ['Botas de prata', 2] });
conjunto('priestess', 25, { cabeca: ['Tiara da alvorada', 3], corpo: ['Vestes da alvorada', 9], maos: ['Manoplas da alvorada', 3], pes: ['Botas da alvorada', 3] });
conjunto('necromancer', 15, { corpo: ['Casaco de cristal', 6], maos: ['Braçadeiras de cristal', 2], pes: ['Grevas de cristal', 2] });
conjunto('necromancer', 25, { corpo: ['Casaco da meia-noite', 8], maos: ['Braçadeiras da meia-noite', 3], pes: ['Grevas da meia-noite', 3] });
// O Paladino não tem peça de cabeça; os valores são os do Guerreiro.
conjunto('paladin', 5, { corpo: ['Peitoral de guarda', 6], maos: ['Manoplas de guarda', 2], pernas: ['Joelheiras de guarda', 2], pes: ['Grevas de guarda', 2] });
conjunto('paladin', 10, { corpo: ['Peitoral do posto', 9], maos: ['Manoplas do posto', 3], pernas: ['Joelheiras do posto', 3], pes: ['Grevas do posto', 3] });
conjunto('paladin', 15, { corpo: ['Peitoral do turno', 11], maos: ['Manoplas do turno', 4], pernas: ['Joelheiras do turno', 4], pes: ['Grevas do turno', 4] });
conjunto('paladin', 25, { corpo: ['Peitoral da vigília', 14], maos: ['Manoplas da vigília', 5], pernas: ['Joelheiras da vigília', 5], pes: ['Grevas da vigília', 5] });
// Amuleto e fivela: sem dono (`de: null`), servem em qualquer herói e não aparecem no corpo. Não vão à forja.
const acessorio = (lugar, dado, pecas) => {
  for (const [n, nome, v] of pecas) ITENS[`${lugar}-${n}`] = { nome, de: null, n, v, img: `${lugar}-${n}`, tipo: 'Acessórios', lugar, dado };
};
acessorio('amuleto', 'MP', [[5, 'Amuleto de osso', 6], [10, 'Amuleto de prata', 10], [20, 'Amuleto de cristal', 16]]);
acessorio('fivela', 'Vida', [[5, 'Fivela de ferro', 10], [10, 'Fivela de bronze', 20], [20, 'Fivela de ouro', 40]]);
export const ROUPAS = Object.values(ITENS).filter((i) => i.tipo === 'Roupas');

export const ARMA_INICIAL = { warrior: 'espada-gasta', mage: 'cajado-galho', rogue: 'arco-simples', dwarf: 'martelo-pedra', priestess: 'cetro-ferro', necromancer: 'lanterna-mina', paladin: 'espada-gasta' };
// Lugares em que existe item. `apoio` é a segunda mão.
export const LUGARES_EM_USO = ['cabeca', 'corpo', 'maos', 'pernas', 'pes', 'arma', 'apoio', 'amuleto', 'fivela'];

// Da menor para a maior. `chance` em %, `forca` multiplica o valor do item. As cores ficam em RARIDADE (cores.js).
export const RARIDADES = [{ id: 'comum', chance: 80, forca: 1 }, { id: 'raro', chance: 16, forca: 1.25 }, { id: 'epico', chance: 3.5, forca: 1.5 }, { id: 'lendario', chance: 0.5, forca: 2 }];
export const itemValido = (i) => !!i && Object.hasOwn(ITENS, i.id) && RARIDADES.some((r) => r.id === i.r);
// `m`: melhorias do ferreiro. No ataque e no MP, +1 cada; na armadura não mexem no valor: dão vida (`melhoriaDaArmadura`).
export const valorDe = (i) => (i ? Math.round(ITENS[i.id].v * RARIDADES.find((r) => r.id === i.r).forca) + (ITENS[i.id].dado === 'Armadura' ? 0 : i.m ?? 0) : 0);
export const nomeDe = (i) => ITENS[i.id].nome + (i.m ? ` +${i.m}` : '');
// O que o item soma no lugar onde está: uma arma na segunda mão rende metade.
export const valorNaMao = (i, lugar) => (lugar === 'apoio' && ITENS[i.id].lugar === 'arma' ? Math.round(valorDe(i) / 2) : valorDe(i));
// Cada nível de melhoria numa peça de armadura vestida soma isto à vida do herói (dados.js).
export const VIDA_POR_MELHORIA = 0.01;
export const melhoriaDaArmadura = (veste) => Object.values(veste ?? {}).reduce((n, i) => n + (i && ITENS[i.id].dado === 'Armadura' ? i.m ?? 0 : 0), 0);
// Soma do que está vestido, por dado: 'Ataque', 'Armadura', 'MP' ou 'Vida'. `veste` é { lugar: item }. `perto`: só o que vale no golpe de perto.
export const somaDe = (veste, dado, perto = false) => Object.entries(veste ?? {}).reduce((n, [l, i]) => n + (i && ITENS[i.id].dado === dado && !!ITENS[i.id].perto === perto ? valorNaMao(i, l) : 0), 0);

// Como fica a roupa de um herói ao vestir `item`, sem mudar nada: { veste, saem }, ou null se não der.
// `mao`: 'apoio' põe na segunda mão a arma de uma mão do Guerreiro e do Anão. Usada para equipar, comparar e ligar os botões.
// `cls`: quem veste o item sem dono; nos outros vale o dono.
export function aoVestir(veste, bolsa, item, mao, cls) {
  const it = ITENS[item.id], lugar = mao ?? it.lugar;
  if (!cabeEm(item.id, quemUsa(item.id, cls), lugar)) return null;
  const nova = { ...veste, [lugar]: item }, saem = veste[lugar] ? [veste[lugar]] : [];
  if (lugar === 'arma' && it.duas && veste.apoio) { delete nova.apoio; saem.push(veste.apoio); }
  if (lugar === 'apoio' && veste.arma && ITENS[veste.arma.id].duas) {
    if (it.lugar === 'arma') return null; // segunda arma não entra com arma de duas mãos na principal
    const [melhor] = bolsa.filter((i) => ITENS[i.id].de === it.de && ITENS[i.id].lugar === 'arma' && !ITENS[i.id].duas).sort((a, b) => valorDe(b) - valorDe(a));
    if (!melhor) return null;
    nova.arma = melhor;
    saem.unshift(veste.arma);
  }
  return { veste: nova, saem };
}
// A arma da mão principal e a adaga do Ladino só se trocam: ninguém luta de mãos vazias.
export const fixo = (item, lugar) => lugar === 'arma' || !!ITENS[item.id].perto;
// Cada ponto de armadura corta 1% do dano, até o teto.
export const TETO_ARMADURA = 0.6;
export const corteDe = (armadura) => Math.min(TETO_ARMADURA, armadura / 100);

// Usar uma poção gasta a vez de quem usa e vale para ele mesmo. `turnos`: duração em vezes dele.
export const POCAO = {
  'pocao-vida': { nome: 'Poção de vida', dado: 'Vida', peso: 3, cura: 0.4 },
  'pocao-forca': { nome: 'Poção de força', dado: 'Ataque', peso: 1, atk: 1.3, turnos: 2 },
  'pocao-protecao': { nome: 'Poção de proteção', dado: 'Armadura', peso: 1, corte: 0.3, turnos: 2 },
  'pocao-rapidez': { nome: 'Poção de rapidez', dado: 'Velocidade', peso: 1, primeiro: true, turnos: 2 },
  'pocao-mana': { nome: 'Poção de mana', dado: 'MP', peso: 2, mp: 0.4 },
  // Só à venda nas tendas (`peso: 0`: não caem de monstro). `max`: quantos se carregam. `grupo`: cura todos os de pé; `volta`: ergue um caído, só em luta.
  'elixir-grupo': { nome: 'Elixir do grupo', dado: 'Vida', peso: 0, grupo: 0.35, max: 3 },
  'brasa-vida': { nome: 'Brasa da vida', dado: 'Vida', peso: 0, volta: 0.5, max: 3 },
};
export const maxDe = (id) => POCAO[id].max ?? 99;
// O que a poção faz, numa linha, na loja e na mochila. Sai dos números, para não dizer uma coisa e fazer outra.
export function efeitoDe(id) {
  const p = POCAO[id], pct = (v) => `${Math.round(v * 100)}%`, dura = `por ${p.turnos} turnos`;
  if (p.grupo) return `Cura ${pct(p.grupo)} da vida do grupo`;
  if (p.volta) return `Ergue um herói caído com ${pct(p.volta)} da vida`;
  if (p.cura) return `Cura ${pct(p.cura)} da vida`;
  if (p.mp) return `Recupera ${pct(p.mp)} do MP`;
  if (p.atk) return `Ataque ${pct(p.atk - 1)} maior ${dura}`;
  if (p.corte) return `Sofre ${pct(p.corte)} menos dano ${dura}`;
  return `Age primeiro ${dura}`;
}
// Preços em moedas, nas lojas das cidades.
export const PRECO = {
  descanso: 20, vela: 30,
  pocao: { 'pocao-vida': 15, 'pocao-mana': 15, 'pocao-forca': 20, 'pocao-protecao': 20, 'pocao-rapidez': 20, 'elixir-grupo': 120, 'brasa-vida': 250 },
  peca: { comum: 40, raro: 120 }, venda: { comum: 10, raro: 30, epico: 100, lendario: 300 },
};
// Melhoria do ferreiro, até +9: o teto é o menor entre o da raridade e o da forja da cidade. O preço do próximo nível sobe de três em três.
const TETO_DA_RARIDADE = { comum: 3, raro: 5, epico: 7, lendario: 9 };
const TETO_DO_FERREIRO = { vila: 3, ruinas: 6, mina: 9, montanha: 9, arcana: 9 };
const PRECO_DE_MELHORAR = { Ataque: [50, 100, 200], MP: [50, 100, 200], Armadura: [30, 60, 120] };
export const tetoDaRaridade = (r) => (Object.hasOwn(TETO_DA_RARIDADE, r) ? TETO_DA_RARIDADE[r] : 0);
export const tetoDoFerreiro = (cidade) => (Object.hasOwn(TETO_DO_FERREIRO, cidade) ? TETO_DO_FERREIRO[cidade] : 0);
export const melhoravel = (id) => ITENS[id].tipo !== 'Acessórios';
// Quanto custa o próximo nível deste item; null se ele não sobe mais (ou não vai à forja).
export const precoDeMelhorar = (item) => (melhoravel(item.id) && (item.m ?? 0) < tetoDaRaridade(item.r) ? PRECO_DE_MELHORAR[ITENS[item.id].dado][Math.floor((item.m ?? 0) / 3)] : null);
// Banca do mercado: quantas peças de cada raridade e a cada quantas vitórias ela se renova.
export const BANCA = { comum: 4, raro: 2, vitorias: 5 };

// `peso`: chance de cada tipo quando um baú cai de um monstro. `minimo`: a menor raridade que sai dele.
export const BAU = { 'bau-madeira': { peso: 85, minimo: 'comum' }, 'bau-ferro': { peso: 13, minimo: 'raro' }, 'bau-forja': { peso: 2, minimo: 'epico' } };
export const DROP = { item: 0.15, pocao: 0.15, bau: 0.04 }; // chances na luta contra os slimes do mapa

// Sorteia uma chave de { chave: peso }.
function sortear(pesos) {
  const l = Object.entries(pesos);
  let n = sorte() * l.reduce((a, [, p]) => a + p, 0);
  return (l.find(([, p]) => (n -= p) < 0) ?? l.at(-1))[0];
}
export const sortearRaridade = (minimo = 'comum') => sortear(Object.fromEntries(RARIDADES.slice(RARIDADES.findIndex((r) => r.id === minimo)).map((r) => [r.id, r.chance])));
// Do conjunto 10 em diante, cada peça cai 4 vezes menos que as do 5 e as sem nível.
const CAEM = Object.fromEntries(Object.keys(ITENS).filter((k) => ITENS[k].v > 0 && !ITENS[k].deLoja).map((k) => [k, ITENS[k].n >= 10 ? 1 : 4]));
// Peça de nível alto só cai na região dela em diante. Nas outras, na torre e nos baús do mapa, até o 10.
const NIVEL_DA_QUEDA = { mina: 15, montanha: 20, arcana: 25, vulcao: 30 };
// Só os itens de nível `de` a `ate` (sem nível conta como 0).
const doNivel = (lista, de, ate) => Object.fromEntries(Object.entries(lista).filter(([k]) => (ITENS[k].n ?? 0) >= de && (ITENS[k].n ?? 0) <= ate));
// Os itens de quem chega depois (dados.js) só entram no sorteio com o herói no `grupo`.
const daqui = (grupo, lista) => Object.fromEntries(Object.entries(lista).filter(([k]) => !CHEGAM_DEPOIS.includes(ITENS[k].de) || grupo.includes(ITENS[k].de)));
export const sortearItem = (minimo, grupo = [], regiao) => ({ id: sortear(daqui(grupo, doNivel(CAEM, 0, Object.hasOwn(NIVEL_DA_QUEDA, regiao) ? NIVEL_DA_QUEDA[regiao] : 10))), r: sortearRaridade(minimo) });
export const sortearPocao = () => sortear(Object.fromEntries(Object.entries(POCAO).filter(([, p]) => p.peso > 0).map(([k, p]) => [k, p.peso])));
export const sortearBau = () => sortear(Object.fromEntries(Object.entries(BAU).map(([k, b]) => [k, b.peso])));
// Os níveis que cada banca vende. A da vila tem de tudo até o 10.
const NIVEIS_DA_BANCA = { vila: [0, 10], ruinas: [10, 10], mina: [10, 15], montanha: [10, 20], arcana: [10, 25] };
export function sortearBanca(cidade = 'vila', grupo = []) {
  const vende = daqui(grupo, doNivel(CAEM, ...NIVEIS_DA_BANCA[cidade]));
  return ['comum', 'raro'].flatMap((r) => Array.from({ length: BANCA[r] }, () => ({ id: sortear(vende), r })));
}
export const ARMAS_DE_LOJA = Object.keys(ITENS).filter((k) => ITENS[k].deLoja);
