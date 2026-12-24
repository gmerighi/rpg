// Itens, raridades, poções e baús: o que existe, quanto vale e como se sorteia. Balanceamento de itens se mexe só aqui.
// Um item guardado é { id, r }: `id` aponta para ITENS e `r` é a raridade sorteada quando ele caiu.
const arma = (de, n, nome, v) => ({ nome, de, v, img: `arma-${de}-${n}`, tipo: 'Armas', lugar: 'arma', dado: 'Ataque' });
export const ITENS = {
  'espada-gasta': arma('warrior', 1, 'Espada gasta', 0), 'espada-aco': arma('warrior', 5, 'Espada de aço', 5),
  'cajado-galho': arma('mage', 1, 'Cajado de galho', 0), 'cajado-cristal': arma('mage', 5, 'Cajado de cristal', 4),
  'arco-simples': arma('rogue', 1, 'Arco simples', 0), 'arco-reforcado': arma('rogue', 5, 'Arco reforçado', 4),
  'martelo-pedra': arma('dwarf', 1, 'Martelo de pedra', 0), 'martelo-ferro': arma('dwarf', 5, 'Martelo de ferro', 4),
};
// Roupas: `n` é o conjunto da arte (5 ou 10); o id é herói-lugar-conjunto.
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
export const ROUPAS = Object.values(ITENS).filter((i) => i.tipo === 'Roupas');

export const ARMA_INICIAL = { warrior: 'espada-gasta', mage: 'cajado-galho', rogue: 'arco-simples', dwarf: 'martelo-pedra' };
// Lugares em que já existe item; os outros (segunda mão, amuleto e anel) esperam a arte e não aparecem na mochila.
export const LUGARES_EM_USO = ['cabeca', 'corpo', 'maos', 'pernas', 'pes', 'arma'];

// Da menor para a maior. `chance` em %, `forca` multiplica o valor do item. As cores ficam em RARIDADE (cores.js).
export const RARIDADES = [{ id: 'comum', chance: 80, forca: 1 }, { id: 'raro', chance: 16, forca: 1.25 }, { id: 'epico', chance: 3.5, forca: 1.5 }, { id: 'lendario', chance: 0.5, forca: 2 }];
export const itemValido = (i) => !!i && Object.hasOwn(ITENS, i.id) && RARIDADES.some((r) => r.id === i.r);
// `m`: melhorias do ferreiro, só em arma (+1 de ataque cada).
export const valorDe = (i) => (i ? Math.round(ITENS[i.id].v * RARIDADES.find((r) => r.id === i.r).forca) + (i.m ?? 0) : 0);
export const nomeDe = (i) => ITENS[i.id].nome + (i.m ? ` +${i.m}` : '');
// Soma do que está vestido, por dado: 'Ataque' ou 'Armadura'. `veste` é { lugar: item }.
export const somaDe = (veste, dado) => Object.values(veste ?? {}).reduce((n, i) => n + (i && ITENS[i.id].dado === dado ? valorDe(i) : 0), 0);
// Cada ponto de armadura corta 1% do dano, até o teto.
export const TETO_ARMADURA = 0.4;
export const corteDe = (armadura) => Math.min(TETO_ARMADURA, armadura / 100);

// Usar uma poção gasta a vez de quem usa e vale para ele mesmo. `turnos`: duração em vezes dele.
export const POCAO = {
  'pocao-vida': { nome: 'Poção de vida', dado: 'Vida', peso: 3, cura: 0.4 },
  'pocao-forca': { nome: 'Poção de força', dado: 'Ataque', peso: 1, atk: 1.3, turnos: 2 },
  'pocao-protecao': { nome: 'Poção de proteção', dado: 'Armadura', peso: 1, corte: 0.3, turnos: 2 },
  'pocao-rapidez': { nome: 'Poção de rapidez', dado: 'Velocidade', peso: 1, primeiro: true, turnos: 2 },
  'pocao-mana': { nome: 'Poção de mana', dado: 'MP', peso: 2, mp: 0.4 },
};
// Preços em moedas, nas lojas da vila.
export const PRECO = {
  descanso: 20, melhorar: 50,
  pocao: { 'pocao-vida': 15, 'pocao-mana': 15, 'pocao-forca': 20, 'pocao-protecao': 20, 'pocao-rapidez': 20 },
  peca: { comum: 40, raro: 120 }, venda: { comum: 10, raro: 30, epico: 100, lendario: 300 },
};
export const MAX_MELHORIA = 3;
// Banca do mercado: quantas peças de cada raridade e a cada quantas vitórias ela se renova.
export const BANCA = { comum: 4, raro: 2, vitorias: 5 };

// `peso`: chance de cada tipo quando um baú cai de um monstro. `minimo`: a menor raridade que sai dele.
export const BAU = { 'bau-madeira': { peso: 85, minimo: 'comum' }, 'bau-ferro': { peso: 13, minimo: 'raro' }, 'bau-forja': { peso: 2, minimo: 'epico' } };
export const DROP = { item: 0.15, pocao: 0.15, bau: 0.04 }; // chances na luta contra os slimes do mapa

// Sorteia uma chave de { chave: peso }.
function sortear(pesos) {
  const l = Object.entries(pesos);
  let n = Math.random() * l.reduce((a, [, p]) => a + p, 0);
  return (l.find(([, p]) => (n -= p) < 0) ?? l.at(-1))[0];
}
export const sortearRaridade = (minimo = 'comum') => sortear(Object.fromEntries(RARIDADES.slice(RARIDADES.findIndex((r) => r.id === minimo)).map((r) => [r.id, r.chance])));
// O conjunto 10 é o mais forte: cada peça dele cai 4 vezes menos que as do 5 e as armas.
const CAEM = Object.fromEntries(Object.keys(ITENS).filter((k) => ITENS[k].v > 0).map((k) => [k, ITENS[k].n === 10 ? 1 : 4]));
export const sortearItem = (minimo) => ({ id: sortear(CAEM), r: sortearRaridade(minimo) });
export const sortearPocao = () => sortear(Object.fromEntries(Object.entries(POCAO).map(([k, p]) => [k, p.peso])));
export const sortearBau = () => sortear(Object.fromEntries(Object.entries(BAU).map(([k, b]) => [k, b.peso])));
export const sortearBanca = () => ['comum', 'raro'].flatMap((r) => Array.from({ length: BANCA[r] }, () => ({ id: sortear(CAEM), r })));
