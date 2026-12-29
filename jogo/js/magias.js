// As magias dos heróis: as que vêm com o nível e as que se aprendem nos livros das cidades. Balanceamento de magia se mexe só aqui.
// Sem importar nada: dados.js, progresso.js e o servidor leem daqui.
// `livro`: só entra comprando. `nivel`: quando chega, ou o mínimo para ler o livro. `custo`: MP. `acoes`: cargas de ação (sem o campo, 1).
// De dano: `mult` por golpe, `golpes`, `todos` (na luta em fila), `tatico` { mult, area: 'mira' escolhe a casa | 'si' em volta de quem lança, raio },
//   `outro` (do segundo golpe em diante, outro monstro), `respinga` (fração do dano que pega nos outros), `dreno` (fração do dano que vira vida),
//   `perto` (usa o ataque da adaga), `certo` (crítico já contado no `mult`), `derruba` (o escudo do monstro), `atrasa` (joga a vez para o fim),
//   `osso` (multiplica em esqueleto), `veneno` { mult, vezes } (dano no começo das vezes seguintes do monstro).
// De apoio (`em`): 'si', 'amigo' (um, à escolha), 'amigos', 'caido', 'inimigo' (um) ou 'inimigos'. `turnos`: vezes de quem tem o efeito (no chefe, a rodada).
//   `cura` e `mp`: fração do máximo por turno, o primeiro na hora. `corte`: fração do dano que deixa de entrar. `atk` e `sofre`: multiplicam o dano feito
//   e o sofrido. `erro`: chance de o golpe do monstro errar. `outro`: não vale em quem usa. `icone`: nome em icones.js.
const LISTA = [
  { cls: 'warrior', id: 'golpe-forte', nome: 'Golpe forte', nivel: 1, acoes: 2, custo: 6, mult: 3, golpes: 1, icone: 'corte' },
  { cls: 'warrior', id: 'muralha', nome: 'Muralha', nivel: 2, acoes: 2, custo: 8, em: 'amigos', turnos: 2, corte: 0.4 },
  { cls: 'warrior', id: 'provocar', nome: 'Provocar', nivel: 3, acoes: 2, custo: 4, em: 'inimigos', turnos: 1 }, // vão atrás de quem provocou
  { cls: 'warrior', id: 'quebra-guarda', nome: 'Quebra-guarda', livro: true, nivel: 6, acoes: 2, custo: 8, mult: 2.4, golpes: 1, derruba: true, icone: 'escudo' },
  { cls: 'warrior', id: 'redemoinho', nome: 'Redemoinho', livro: true, nivel: 9, acoes: 2, custo: 10, mult: 1.5, golpes: 1, todos: true, tatico: { mult: 1.5, area: 'si', raio: 1 }, icone: 'varrida' },

  { cls: 'mage', id: 'chama', nome: 'Chama', nivel: 1, acoes: 2, custo: 10, mult: 1.7, golpes: 1, todos: true, tatico: { mult: 2.8, area: 'mira', raio: 1 }, icone: 'fogo' },
  { cls: 'mage', id: 'lanca', nome: 'Lança de fogo', livro: true, nivel: 3, acoes: 2, custo: 9, mult: 3.6, golpes: 1, icone: 'perfuracao' },
  { cls: 'mage', id: 'manto', nome: 'Manto de brasa', nivel: 5, custo: 10, em: 'amigos', turnos: 3, corte: 0.25, icone: 'barreira' },
  { cls: 'mage', id: 'furia', nome: 'Fúria da brasa', nivel: 7, custo: 12, em: 'amigos', turnos: 3, atk: 1.25, icone: 'fogo' },
  { cls: 'mage', id: 'fumaca', nome: 'Fumaça', livro: true, nivel: 7, custo: 10, em: 'inimigos', turnos: 1, erro: 0.3, icone: 'atordoado' },
  { cls: 'mage', id: 'meteoro', nome: 'Meteoro', livro: true, nivel: 10, acoes: 3, custo: 16, mult: 2.7, golpes: 1, todos: true, tatico: { mult: 4.4, area: 'mira', raio: 1 }, icone: 'martelo' },

  { cls: 'rogue', id: 'flecha-dupla', nome: 'Flecha dupla', nivel: 1, acoes: 2, custo: 6, mult: 1.5, golpes: 2, outro: true, icone: 'perfuracao' },
  { cls: 'rogue', id: 'veneno', nome: 'Flecha envenenada', livro: true, nivel: 3, acoes: 2, custo: 7, mult: 1.5, golpes: 1, veneno: { mult: 0.6, vezes: 3 }, icone: 'acido' },
  { cls: 'rogue', id: 'sombras', nome: 'Golpe das sombras', livro: true, nivel: 5, acoes: 2, custo: 7, mult: 3.2, golpes: 1, perto: true, certo: true, icone: 'adaga' },
  { cls: 'rogue', id: 'marcar', nome: 'Marcar alvo', livro: true, nivel: 7, custo: 6, em: 'inimigo', turnos: 2, sofre: 1.15, icone: 'alvo' },
  { cls: 'rogue', id: 'chuva', nome: 'Chuva de flechas', livro: true, nivel: 9, acoes: 2, custo: 12, mult: 1.5, golpes: 1, todos: true, tatico: { mult: 1.5, area: 'mira', raio: 1 }, icone: 'perfuracao' },

  { cls: 'dwarf', id: 'martelada', nome: 'Martelada', nivel: 1, acoes: 2, custo: 6, mult: 2.9, golpes: 1, respinga: 0.15, icone: 'impacto' },
  { cls: 'dwarf', id: 'casca', nome: 'Casca de pedra', livro: true, nivel: 3, custo: 5, em: 'si', turnos: 2, corte: 0.5, icone: 'defender' },
  { cls: 'dwarf', id: 'abalo', nome: 'Abalo', livro: true, nivel: 5, acoes: 2, custo: 8, mult: 1.5, golpes: 1, atrasa: true, icone: 'tremor' },
  { cls: 'dwarf', id: 'reforjar', nome: 'Reforjar', livro: true, nivel: 7, custo: 8, em: 'amigo', turnos: 2, atk: 1.3, outro: true, icone: 'martelo' },
  { cls: 'dwarf', id: 'terremoto', nome: 'Terremoto', livro: true, nivel: 9, acoes: 2, custo: 12, mult: 1.6, golpes: 1, todos: true, tatico: { mult: 1.6, area: 'si', raio: 2 }, icone: 'tremor' },

  { cls: 'priestess', id: 'cura', nome: 'Cura', nivel: 1, custo: 8, em: 'amigo', turnos: 3, cura: 0.25, icone: 'pocao-vida' },
  { cls: 'priestess', id: 'fonte', nome: 'Fonte', nivel: 3, custo: 10, em: 'amigo', turnos: 3, mp: 0.25, outro: true, icone: 'pocao-mana' },
  { cls: 'priestess', id: 'levantar', nome: 'Levantar', nivel: 5, custo: 14, em: 'caido', volta: 0.25, icone: 'levantar' }, // uma vez por luta
  { cls: 'priestess', id: 'bencao', nome: 'Bênção', nivel: 7, custo: 14, em: 'amigos', turnos: 3, cura: 0.1, icone: 'pocao-vida' },
  { cls: 'priestess', id: 'purificar', nome: 'Purificar', nivel: 9, custo: 6, em: 'amigo', turnos: 3, icone: 'defender' }, // tira ácido e atordoamento e impede
  { cls: 'priestess', id: 'luz', nome: 'Luz', livro: true, nivel: 9, acoes: 2, custo: 12, mult: 3, golpes: 1, osso: 1.3, icone: 'runa-luz' },

  // Último favor: o esqueleto dá `vezes` golpes de corte com `mult` do ataque dele, o primeiro na hora e os outros ao fim das vezes seguintes
  { cls: 'necromancer', id: 'dreno', nome: 'Dreno', nivel: 1, acoes: 2, custo: 8, mult: 2.6, golpes: 1, dreno: 0.5, icone: 'fogo' },
  { cls: 'necromancer', id: 'favor', nome: 'Último favor', nivel: 3, custo: 12, em: 'si', vezes: 3, mult: 1, icone: 'levantar' },

  // Guardar: os golpes mirados no amigo vão para o Paladino, com `corte` a menos; no tabuleiro, com os dois a até `casas`
  { cls: 'paladin', id: 'golpe-de-luz', nome: 'Golpe de luz', nivel: 1, acoes: 2, custo: 7, mult: 2.8, golpes: 1, osso: 1.3, icone: 'golpe-de-luz', fx: 'golpe-de-luz' },
  { cls: 'paladin', id: 'guardar', nome: 'Guardar', nivel: 3, custo: 6, em: 'amigo', turnos: 2, corte: 0.5, casas: 3, outro: true, icone: 'guardar' },
  { cls: 'paladin', id: 'escudada', nome: 'Escudada', livro: true, nivel: 5, acoes: 2, custo: 8, mult: 2.2, golpes: 1, atrasa: true, icone: 'escudada', fx: 'escudada' },
  { cls: 'paladin', id: 'clarao', nome: 'Clarão', livro: true, nivel: 9, acoes: 2, custo: 12, mult: 1.5, golpes: 1, todos: true, osso: 1.3, tatico: { mult: 1.5, area: 'si', raio: 2 }, icone: 'clarao', fx: 'clarao' },
];
export const MAGIAS = Object.fromEntries(LISTA.map((m) => [m.id, m]));
export const doHeroi = (cls) => LISTA.filter((m) => m.cls === cls);
// As que seguem valendo depois da luta, andando no mapa (progresso.js).
export const DURAM = ['cura', 'fonte', 'bencao', 'manto', 'furia'];

// Quantas magias o herói leva para a luta, pelo nível dele: [a partir do nível, quantas].
const ESPACOS = [[15, 5], [10, 4], [5, 3], [1, 2]];
export const MAX_ESPACOS = 5;
export const espacosDe = (nivel) => ESPACOS.find(([n]) => nivel >= n)[1];

// O livro de cada cidade vale 20% da Vila a mais que o da anterior, na força e no preço. O degrau é a posição da cidade nesta lista.
export const CIDADES_DO_LIVRO = ['vila', 'ruinas', 'mina', 'montanha', 'arcana', 'vulcao'];
export const POR_CIDADE = 0.2, MAX_DEGRAU = CIDADES_DO_LIVRO.length - 1;
const forcaDoDegrau = (degrau) => 1 + POR_CIDADE * degrau;
const PRECO_LIVRO = [[9, 500], [5, 250], [1, 120]];
export const precoDoLivro = (id, degrau) => Math.round(PRECO_LIVRO.find(([n]) => MAGIAS[id].nivel >= n)[1] * forcaDoDegrau(degrau));
// Nenhuma proteção de magia passa disto, por mais longe que o livro venha; vale também para o erro dos monstros.
export const TETO_MAGIA = 0.6;

// A magia com a força do livro: dano, cura e proteção sobem; MP, ações e duração, não.
export function comDegrau(m, degrau = 0) {
  if (!degrau) return m;
  const k = forcaDoDegrau(degrau), v = { ...m }, certo = (n) => Math.round(n * 1000) / 1000; // 0,1 x 1,2 daria 0,12000000000000001
  for (const c of ['mult', 'cura', 'mp']) if (m[c]) v[c] = certo(m[c] * k);
  for (const c of ['corte', 'erro']) if (m[c]) v[c] = certo(Math.min(TETO_MAGIA, m[c] * k));
  for (const c of ['atk', 'sofre']) if (m[c]) v[c] = certo(1 + (m[c] - 1) * k);
  if (m.volta) v.volta = certo(Math.min(1, m.volta * k));
  if (m.tatico) v.tatico = { ...m.tatico, mult: certo(m.tatico.mult * k) };
  if (m.veneno) v.veneno = { ...m.veneno, mult: certo(m.veneno.mult * k) };
  return v;
}
// O que a magia faz, em uma linha, com os textos aprovados e os números da linha recebida (já com o degrau do livro).
// `tatico`: a versão do tabuleiro, em que o golpe em todos vira golpe na área e a força é a de lá.
export function descricaoDe(m, { tatico = false } = {}) {
  const num = (n) => String(Math.round(n * 100) / 100).replace('.', ','), pct = (n) => `${Math.round(n * 100)}%`;
  const turnos = (n) => `${n} ${n === 1 ? 'turno' : 'turnos'}`, por = `por ${turnos(m.turnos)}`;
  const golpe = `${num(tatico && m.tatico ? m.tatico.mult : m.mult)}x o ataque`;
  const osso = m.osso ? `; ${pct(m.osso - 1)} a mais em esqueleto` : '';
  if (m.todos) return `${golpe} ${tatico ? 'na área, aliados também' : 'em todos os monstros'}${osso}`;
  const um = `${golpe} em um monstro`;
  return {
    'golpe-forte': () => um, lanca: () => um,
    muralha: () => `O grupo recebe ${pct(m.corte)} menos dano ${por}`,
    manto: () => `O grupo recebe ${pct(m.corte)} menos dano ${por}`,
    provocar: () => `Os monstros atacam o Guerreiro ${por}`,
    'quebra-guarda': () => `${um} e derruba o escudo dele`,
    furia: () => `O grupo causa ${pct(m.atk - 1)} mais dano ${por}`,
    fumaca: () => `Os monstros erram ${pct(m.erro)} dos golpes ${por}`,
    'flecha-dupla': () => `Duas flechas de ${golpe}`,
    veneno: () => `${um} e ${num(m.veneno.mult)}x por turno, ${turnos(m.veneno.vezes)}`,
    sombras: () => `${golpe} da adaga em um monstro`,
    marcar: () => `Um monstro sofre ${pct(m.sofre - 1)} mais dano ${por}`,
    martelada: () => `${um}; ${pct(m.respinga)} pega nos outros`,
    casca: () => `O Anão recebe ${pct(m.corte)} menos dano ${por}`,
    abalo: () => `${um}, que passa a agir por último`,
    reforjar: () => `Outro herói causa ${pct(m.atk - 1)} mais dano ${por}`,
    cura: () => `Um herói recupera ${pct(m.cura)} da vida por turno, ${turnos(m.turnos)}`,
    fonte: () => `Outro herói recupera ${pct(m.mp)} do MP por turno, ${turnos(m.turnos)}`,
    levantar: () => `Um herói caído volta com ${pct(m.volta)} da vida, uma vez por luta`,
    bencao: () => `O grupo recupera ${pct(m.cura)} da vida por turno, ${turnos(m.turnos)}`,
    purificar: () => `Tira ácido e atordoamento de um herói e impede por ${turnos(m.turnos)}`,
    luz: () => um + osso, 'golpe-de-luz': () => um + osso,
    guardar: () => `Recebe os golpes de outro herói${tatico ? `, a até ${m.casas} casas,` : ''} com ${pct(m.corte)} menos dano ${por}`,
    escudada: () => `${um}, que passa a agir por último`,
    dreno: () => `${um}; ${m.dreno === 0.5 ? 'metade' : pct(m.dreno)} vira vida`,
    favor: () => `Um esqueleto dá ${m.vezes} golpes por você`,
  }[m.id]();
}
// Provocar e Purificar não têm número que suba: o livro de outra cidade não mudaria nada, e não se vende.
export const melhora = (m) => comDegrau(m, 1) !== m && JSON.stringify(comDegrau(m, 1)) !== JSON.stringify(m);
