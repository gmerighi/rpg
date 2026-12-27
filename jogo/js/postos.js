// Os Postos (26/12/2026): obras, preços, soldados, ataque e defesa. Os números se mexem só aqui.
// Sem importar nada, como magias.js: o jogo e o servidor leem daqui. O que se faz com eles está em progresso.js.
// Cada região lista os seus lugares de mapa.json; cada um fica livre depois de vencido na história.
export const LUGARES_DOS_POSTOS = { floresta: [4, 5, 6, 7] };
const preco = (moedas, madeira = 0) => ({ moedas, madeira });
// Uma obra de cada tipo por região; `niveis[0]` é o nível 1, e o preço dele é também o da troca.
export const OBRAS = {
  serraria: { dias: 3, niveis: [{ preco: preco(375), porDia: 10, porLuta: 2 }, { preco: preco(500, 75), porDia: 15, porLuta: 3 }] },
  quartel: { niveis: [{ preco: preco(375, 50), vagas: 2 }, { preco: preco(625, 150), vagas: 4 }] },
  acampamento: { niveis: [{ preco: preco(225, 40), lutas: 5 }, { preco: preco(400, 100), lutas: 3 }] },
  mirante: { niveis: [{ preco: preco(300, 40), emboscada: 0.5 }, { preco: preco(500, 125), emboscada: 0 }] }, // `emboscada`: quanto sobra da chance
};
export const TORRE_DO_POSTO = { preco: preco(150, 25), max: 2 };
export const CONSERTO = preco(50, 25);
export const MADEIRA_MAX = 999;
export const SOLDADOS = {
  guerreiro: { golpe: 'corte', moedas: 200 }, arqueiro: { golpe: 'perfuracao', moedas: 250 },
  anao: { golpe: 'impacto', moedas: 250 }, mago: { golpe: 'fogo', moedas: 300 },
};
export const CHAMAR = { moedas: 25, lutas: 5 }; // o soldado caído volta pagando, ou sozinho depois de tantas lutas vencidas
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
// `elites`: um deles, sorteado com o ataque, entra na última onda. `xp`: fração da XP dos monstros. `soldados`: de pé, cada tantos tiram um monstro
// das duas primeiras ondas (o prêmio continua o da lista inteira).
export const DEFESA = {
  ondas: [['goblin-scout', 'goblin-scout'], ['hopper-goblin', 'hopper-goblin', 'goblin-scout'], ['goblin-scout', 'hopper-goblin']],
  elites: ['goblin-tormenta', 'saltador-trovao'],
  piso: 6, xp: 0.75, moedas: 20, soldados: 2,
  forca: { padrao: 1.3 }, // vida e ataque dos monstros da defesa, além da dificuldade; o prêmio não muda
  // no tabuleiro: a vida da obra e o ataque da torre valem no piso e sobem com a média do grupo; `torres`: as casas marcadas [coluna, linha]
  obra: 300, torre: 14, torres: [[3, 0], [3, 6], [1, 0], [1, 5]], rodadas: [1, 3, 5], vivos: 5,
};
