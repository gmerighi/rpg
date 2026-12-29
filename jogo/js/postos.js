// Os Postos (26/12/2026): obras, preços, soldados, ataque e defesa. Os números se mexem só aqui.
// Sem importar nada, como magias.js: o jogo e o servidor leem daqui. O que se faz com eles está em progresso.js.
// Uma entrada por região de mapa.json (`vila` é a dos Campos da Vila). O que cada obra faz é igual em todas (`OBRAS`); o que muda de uma região para
// outra está em `POSTOS`: os lugares, o recurso, os preços (`precos[tipo]` = [nível 1, nível 2]; a obra que não está ali não se ergue lá) e a defesa.
// Uma obra de cada tipo por região; `niveis[0]` é o nível 1, e o preço dele é também o da troca. `dias`: a obra que produz o recurso da região.
const producao = () => ({ dias: 3, niveis: [{ porDia: 10, porLuta: 2 }, { porDia: 15, porLuta: 3 }] });
export const OBRAS = {
  serraria: producao(),
  fazenda: producao(),
  pedreira: producao(),
  quartel: { niveis: [{ vagas: 2 }, { vagas: 4 }] },
  acampamento: { niveis: [{ lutas: 5 }, { lutas: 3 }] },
  mirante: { niveis: [{ emboscada: 0.5 }, { emboscada: 0 }] }, // `emboscada`: quanto sobra da chance
};
export const RECURSO_MAX = 999;
const custo = (recurso) => (moedas, n = 0) => ({ moedas, [recurso]: n });
const madeira = custo('madeira'), comida = custo('comida'), pedra = custo('pedra');
// Havendo pedra, ela paga o conserto de qualquer obra, no lugar do preço da região; onde a pedra é o recurso, vale o preço de lá.
export const CONSERTO = { pedra: 25 };
// O que a defesa tem de igual em todo lugar. `xp`: fração da XP dos monstros. `soldados`: de pé, cada tantos tiram um monstro das duas primeiras
// ondas (o prêmio continua o da lista inteira). `torres`: as casas marcadas [coluna, linha].
// `grande` (só onde há): a chance de o ataque vir grande, com `soldados` de pé ou mais e o Quartel valendo (todos numa onda só, até `vivos` no campo, com a `forca` dele, e os soldados caem no fim).
const defesa = (d) => ({ xp: 0.75, soldados: 2, torres: [[1, 0], [1, 6], [5, 1], [5, 5]], rodadas: [1, 3, 5], vivos: 5, ...d });
export const POSTOS = {
  // cada lugar fica livre depois de vencido na história, e não antes da etapa `etapa`
  floresta: {
    lugares: [4, 5, 6, 7], etapa: 4, recurso: 'madeira',
    precos: {
      serraria: [madeira(375), madeira(500, 75)],
      quartel: [madeira(375, 50), madeira(625, 150)],
      acampamento: [madeira(225, 40), madeira(400, 100)],
      mirante: [madeira(300, 40), madeira(500, 125)],
    },
    torre: { preco: madeira(150, 25), max: 2 },
    conserto: madeira(50, 25),
    soldados: { guerreiro: 200, arqueiro: 250, anao: 250, mago: 300 },
    // `elites`: um deles, sorteado com o ataque, entra na última onda. `lugar`: o de LUGARES (dados.js) que é o fundo da luta.
    // `forca`: vida e ataque dos monstros da defesa, além da dificuldade; o prêmio não muda. `obra` e `torre`: a vida da obra e o ataque
    // da torre no piso; sobem com a média do grupo.
    defesa: defesa({
      ondas: [['goblin-scout', 'goblin-scout'], ['hopper-goblin', 'hopper-goblin', 'goblin-scout'], ['goblin-scout', 'hopper-goblin']],
      elites: ['goblin-tormenta', 'saltador-trovao'],
      piso: 6, moedas: 20, lugar: 7, forca: { padrao: 1.3 }, obra: 300, torre: 14,
    }),
  },
  vila: {
    lugares: [1, 2, 3], etapa: 4, recurso: 'comida',
    precos: {
      fazenda: [comida(190), comida(250, 40)],
      quartel: [comida(190, 25), comida(315, 75)],
      acampamento: [comida(115, 20), comida(200, 50)],
      mirante: [comida(150, 20), comida(250, 65)],
    },
    torre: { preco: comida(75, 15), max: 2 },
    conserto: comida(25, 15),
    soldados: { guerreiro: 100, arqueiro: 125, anao: 125, mago: 150 },
    defesa: defesa({
      ondas: [['green-slime', 'green-slime'], ['blue-slime', 'blue-slime', 'green-slime'], ['green-slime', 'blue-slime']],
      elites: ['slime-geada', 'slime-glacial'],
      piso: 3, moedas: 10, lugar: 3, grande: { chance: 0.25, vivos: 8, soldados: 2, forca: { padrao: 0.8, dificil: 0.7 } }, forca: { padrao: 0.91, dificil: 0.8 }, obra: 300, torre: 10, // medidos (medir.mjs, casos "Campos" e "Grande")
    }),
  },
  // as Ruínas e o templo enterrado são a mesma terra no mapa; o lugar 10 é a Coveira
  ruinas: {
    lugares: [8, 9, 11, 12, 13, 14, 15], etapa: 12, recurso: 'pedra',
    precos: {
      pedreira: [pedra(560), pedra(750, 75)],
      quartel: [pedra(560, 50), pedra(940, 150)],
      acampamento: [pedra(340, 40), pedra(600, 100)],
      mirante: [pedra(450, 40), pedra(750, 125)],
    },
    torre: { preco: pedra(225, 25), max: 2 },
    conserto: pedra(75, 25),
    soldados: { guerreiro: 300, arqueiro: 375, anao: 375, mago: 450 },
    defesa: defesa({
      ondas: [['skeleton-warrior', 'skeleton-warrior'], ['temple-guard', 'skeleton-warrior', 'skeleton-warrior'], ['skeleton-warrior', 'temple-guard']],
      elites: ['esqueleto-rubro', 'guarda-sangrento'],
      piso: 8, moedas: 30, lugar: 11, forca: { padrao: 1.14, dificil: 0.99 }, obra: 300, torre: 14, // medidos (medir.mjs, casos "Ruinas t")
    }),
  },
};
export const LUGARES_DOS_POSTOS = Object.fromEntries(Object.entries(POSTOS).map(([r, p]) => [r, p.lugares]));
export const DEFESA = POSTOS.floresta.defesa; // as casas das torres, as rodadas e o teto de vivos são os mesmos em todas
export const regiaoDoPosto = (lugar) => Object.keys(POSTOS).find((r) => POSTOS[r].lugares.includes(lugar)) ?? null;
export const SOLDADOS = { guerreiro: { golpe: 'corte' }, arqueiro: { golpe: 'perfuracao' }, anao: { golpe: 'impacto' }, mago: { golpe: 'fogo' } };
// O soldado caído volta pagando (com `comida`, havendo; senão `moedas`), ou sozinho depois de tantas lutas vencidas.
export const CHAMAR = { moedas: 25, comida: 10, lutas: 5 };
export const ATAQUE = { lutas: 8 };
// A ronda dos soldados no mapa: a chance com forças iguais, o que cada ponto de diferença vale e os limites; o soldado cujo golpe é fraqueza de
// alguém do grupo vale `fraqueza` (os outros e cada monstro, 1); o vencido some por `volta` ms; `feridos`: a vida que sobra a quem o jogador
// pega no meio da briga.
export const RONDA = { igual: 0.8, porPonto: 0.25, min: 0.1, max: 0.95, fraqueza: 1.5, volta: 180000, briga: [5000, 7000], feridos: 0.7 };
// `soldados`: os tipos; `monstros`: a lista de fraquezas de cada um do grupo.
export function chanceDaRonda(soldados, monstros) {
  const forca = soldados.reduce((a, t) => a + (monstros.some((fracos) => fracos?.includes(SOLDADOS[t].golpe)) ? RONDA.fraqueza : 1), 0);
  return Math.min(RONDA.max, Math.max(RONDA.min, RONDA.igual + RONDA.porPonto * (forca - monstros.length)));
}
export const brigaDaRonda = (soldados, monstros, acaso) => acaso() < chanceDaRonda(soldados, monstros);
// Quantos grupos os soldados podem deixar fora ao mesmo tempo: metade dos soltos da região.
export const limiteDaRonda = (grupos) => Math.floor(grupos / 2);
