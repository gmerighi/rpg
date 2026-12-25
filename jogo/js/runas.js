// Runas: as pedras que vão na arma, os encaixes e o golpe rúnico. Só regra: diz o que acontece, quem aplica é a luta.
import { INIMIGOS } from './dados.js';
import { ITENS } from './itens.js';

// Cada valor é o de uma pedra. `espalha`, `salto`, `cura` e `bonus`: fração do dano do ataque comum; `atrasa`: chance.
export const RUNAS = {
  fogo: { nome: 'Fogo', espalha: 0.25, tipo: 'fogo' }, // pega nos outros monstros, como fogo (vale a fraqueza)
  raio: { nome: 'Raio', salto: 0.4 }, // salta para mais um monstro
  gelo: { nome: 'Gelo', atrasa: 0.2 }, // joga a vez do monstro para o fim
  sangue: { nome: 'Sangue', cura: 0.15 }, // devolve como vida
  luz: { nome: 'Luz', bonus: 0.3 }, // a mais em esqueleto
};
// Pedras iguais somam menos a cada uma: 1, 2 e 3.
export const FORCA = [1, 1.6, 2.4];
export const forcaDe = (n) => (n > 0 ? FORCA[Math.min(n, FORCA.length) - 1] : 0);

export const ENCAIXES = { comum: 1, raro: 2, epico: 3, lendario: 3 };
export const MAX_ENCAIXES = 3;
export const PRECO_ENCAIXE = { 2: 400, 3: 800 }; // o que o ferreiro cobra para abrir o 2º e o 3º
export const PRECO_TIRAR = 100; // a pedra volta para a mochila
export const COR_RUNA = { fogo: 0xff7a2a, raio: 0xffe14a, gelo: 0x7fd4ff, sangue: 0xe0283c, luz: 0xfff2c0 };

// O que `n` pedras iguais fazem, numa linha. Sai dos números, como `efeitoDe` das poções.
export function efeitoDaRuna(id, n = 1) {
  const r = RUNAS[id], pct = (campo) => `${Math.round(r[campo] * forcaDe(n) * 100)}%`;
  if (r.espalha) return `${pct('espalha')} do dano nos outros monstros`;
  if (r.salto) return `Salta para outro monstro com ${pct('salto')} do dano`;
  if (r.atrasa) return `${pct('atrasa')} de chance de atrasar o monstro`;
  if (r.cura) return `Devolve ${pct('cura')} do dano como vida`;
  return `${pct('bonus')} a mais de dano em esqueleto`;
}

// Só o que é arma leva runa (lugar 'arma'): escudo, orbe, livro e a adaga do Ladino não.
const levaRuna = (item) => !!item && Object.hasOwn(ITENS, item.id) && ITENS[item.id].lugar === 'arma' && Object.hasOwn(ENCAIXES, item.r);
const inteiro = (n) => (Number.isInteger(n) && n > 0 ? n : 0);
// `item.abertos`: quantos encaixes o ferreiro abriu além dos da raridade.
export const encaixesDe = (item) => (levaRuna(item) ? Math.min(MAX_ENCAIXES, ENCAIXES[item.r] + inteiro(item.abertos)) : 0);
export function precoDoEncaixe(item) {
  const n = encaixesDe(item);
  return n && n < MAX_ENCAIXES ? PRECO_ENCAIXE[n + 1] : null;
}
const conhecidas = (runas) => (Array.isArray(runas) ? runas.filter((r) => typeof r === 'string' && Object.hasOwn(RUNAS, r)) : []);
// Confere as runas de um item salvo (dado de fora): devolve { runas, abertos } limpos e, em `sobram`, as pedras boas que não couberam.
export function runasValidas(item) {
  if (!levaRuna(item)) return { runas: [], abertos: 0, sobram: [] };
  const abertos = Math.min(inteiro(item.abertos), MAX_ENCAIXES - ENCAIXES[item.r]), cabem = ENCAIXES[item.r] + abertos, boas = conhecidas(item.runas);
  return { runas: boas.slice(0, cabem), abertos, sobram: boas.slice(cabem) };
}

// O que as runas fazem num ataque comum, sem aplicar nada. `dano`: o rolado, antes de fraqueza e defesa. `alvo`: o monstro golpeado;
// `outros`: os que o golpe secundário alcança (no chefe, quem chama escolhe os encostados). Herói nunca é atingido.
export function golpeComRunas(runas, dano, alvo, outros = [], acaso = Math.random) {
  const efeito = { espalha: [], salto: null, atrasa: false, cura: 0, bonus: 0 };
  if (!alvo || alvo.heroi || !(dano > 0)) return efeito;
  const conta = {};
  for (const r of conhecidas(runas).slice(0, MAX_ENCAIXES)) conta[r] = (conta[r] ?? 0) + 1;
  const de = (runa, campo) => RUNAS[runa][campo] * forcaDe(conta[runa] ?? 0);
  const parte = (f) => Math.max(1, Math.round(dano * f));
  const vizinhos = outros.filter((o) => o && o !== alvo && !o.heroi && o.vivo !== false);
  if (conta.fogo) efeito.espalha = vizinhos.map((o) => ({ alvo: o, dano: parte(de('fogo', 'espalha')), tipo: RUNAS.fogo.tipo }));
  if (conta.raio && vizinhos.length) efeito.salto = { alvo: vizinhos[Math.min(vizinhos.length - 1, Math.floor(acaso() * vizinhos.length))], dano: parte(de('raio', 'salto')) };
  if (conta.gelo) efeito.atrasa = acaso() < de('gelo', 'atrasa');
  if (conta.sangue) efeito.cura = parte(de('sangue', 'cura'));
  if (conta.luz && (alvo.osso ?? INIMIGOS[alvo.tex]?.osso)) efeito.bonus = parte(de('luz', 'bonus')); // a mais, só no alvo
  return efeito;
}

// ---- golpe rúnico: com três pedras na arma ----
export const GOLPES_RUNICOS = { fogo: 'Explosão', raio: 'Tempestade', gelo: 'Nevasca', sangue: 'Lua de sangue', luz: 'Aurora', prisma: 'Prisma' };
export const RUNICO = { carga: 3, acoes: 1, mp: 0 }; // `carga`: ataques comuns até acender
// Três iguais, três diferentes (Prisma), ou duas iguais e uma diferente: o golpe da repetida, mais fraco. Com menos de três, null.
// `forca` multiplica o golpe: 1, ou a força de duas pedras sobre a de três.
export function golpeRunico(runas) {
  const boas = conhecidas(runas);
  if (boas.length !== 3) return null;
  const repetida = boas.find((r, i) => boas.indexOf(r) !== i), id = repetida ?? 'prisma';
  const forca = repetida && new Set(boas).size === 2 ? forcaDe(2) / forcaDe(3) : 1;
  return { id, nome: GOLPES_RUNICOS[id], forca, runas: [...boas] };
}
export const carregarRunico = (carga = 0) => Math.min(RUNICO.carga, inteiro(carga) + 1);
export const runicoPronto = (carga) => carga >= RUNICO.carga;
export const usarRunico = () => 0; // a carga depois de soltar

// `mult`: vezes o ataque comum. `em`: 'um' se escolhe o alvo; 'todos'; 'sorte' são `vezes` golpes em alvos ao acaso.
export const DANO_RUNICO = {
  fogo: { em: 'todos', mult: 1.6, tipo: 'fogo' },
  raio: { em: 'sorte', mult: 1.1, vezes: 3 },
  gelo: { em: 'todos', mult: 1, atrasa: true }, // joga a vez dos atingidos para o fim
  sangue: { em: 'um', mult: 2.2, vampiro: 0.5 }, // fração do dano que vira vida, dividida pelo grupo
  luz: { em: 'todos', mult: 1.4, osso: 2 }, // o dobro em esqueleto
  prisma: { em: 'um', mult: 2.4 },
};
