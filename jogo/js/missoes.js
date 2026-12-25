// Missões: as dos moradores, uma vez só, e as da Lista de Missões da taverna, que se repetem. Aqui só os dados e a conta; o que está em
// andamento fica no jogo salvo (progresso.js). Falas e recompensas se mexem só aqui.
// `alvos`: { contador: quanto }. `conta(v)`: o que uma vitória soma; `v` = { solta, n, inimigos, dePe, feitos }, com `n` o grupo do mapa e
// `feitos` o que se fez na luta (nucleo, aparos, saltos, pocoes). Contador em lista (`bandos`) só cresce com valor que ainda não está nela.
import { INIMIGOS, ETAPA_FLORESTA } from './dados.js';

const slime = (t) => !INIMIGOS[t].goblin && !INIMIGOS[t].osso;
const contra = (v, f) => v.solta && v.inimigos.length > 0 && v.inimigos.every(f);
const quantos = (v, tex) => v.inimigos.filter((t) => t === tex).length;

// `brasas`: a partir de quantas a pessoa pede. `passos`: com quem falar, na ordem, antes de voltar. `traz`: quem entra na história na entrega.
export const MISSOES = {
  horta: {
    quem: 'campones', nome: 'Horta de gosma', brasas: 0, xp: 30, moedas: 25, alvos: { lutas: 2 },
    conta: (v) => ({ lutas: contra(v, slime) ? 1 : 0 }),
    pede: [['campones', 'Tem slime dormindo na minha horta.'], ['campones', 'Espantem dois bandos. Se a couve cair, foi o slime.']],
    entrega: [['campones', 'Sobraram três couves e uma gosma.'], ['campones', 'A gosma eu deixo no portão. O guarda gosta de companhia.']],
  },
  aco: {
    quem: 'aprendiz', nome: 'Aço na barriga', brasas: 1, xp: 70, moedas: 50, alvos: { nucleo: 8 },
    conta: (v) => ({ nucleo: v.solta ? v.feitos.nucleo ?? 0 : 0 }),
    pede: [['aprendiz', 'Forja acesa e nenhum ferro. O que sobrou, os slimes comeram.'], ['aprendiz', 'Acerta no núcleo, que eles soltam. Por fora é só gosma.']],
    entrega: [['aprendiz', 'Aço de barriga de slime. Lavei três vezes.'], ['aprendiz', 'Ainda cheira. Mas tempera que é uma beleza.']],
  },
  carga: {
    quem: 'mercadora', nome: 'A carga da carroça', brasas: 1, xp: 100, moedas: 80, alvos: { lutas: 3 },
    conta: (v) => ({ lutas: v.dePe && contra(v, (t) => INIMIGOS[t].goblin) ? 1 : 0 }),
    pede: [['mercadora', 'Minha carga está espalhada entre os goblins.'], ['mercadora', 'Tragam. Mas voltem inteiros, que eu não vendo para defunto.']],
    entrega: [['mercadora', 'Faltam dois sacos e uma chaleira.'], ['mercadora', 'A chaleira era da minha mãe. Fico com a raiva, vocês com as moedas.']],
  },
  ronda: {
    quem: 'guarda', nome: 'Ronda do portão', brasas: 2, xp: 90, moedas: 60, alvos: { bandos: 4 },
    conta: (v) => ({ bandos: Number.isInteger(v.n) && contra(v, slime) ? [v.n] : [] }),
    pede: [['guarda', 'Vem gente da mina pedir abrigo, e a estrada está cheia de slime.'], ['guarda', 'Limpem quatro bandos. Eu fico no portão. Alguém tem que ficar.']],
    entrega: [['guarda', 'Passaram três famílias. Nenhuma pisou em gosma.'], ['guarda', 'Uma reclamou do portão. Do portão eu cuido.']],
  },
  pintinho: {
    quem: 'menina', nome: 'Cadê a Brasa?', brasas: 2, xp: 30, moedas: 20, alvos: { passo: 2 }, conta: () => ({}),
    pede: [['menina', 'A Pipoca chocou! O pintinho se chama Brasa.'], ['menina', 'O Brasa sumiu! Ele é pequeno e gosta de coisa quente.']],
    passos: [['campones', [['campones', 'Pintinho? Passou aqui. Foi na direção do calor.']]], ['aprendiz', [['aprendiz', 'Está dormindo no balde de carvão. Não tive coragem.']]]],
    entrega: [['menina', 'Ele está preto!'], ['menina', 'Agora ele é Carvão. Até tomar banho.']],
  },
  cova: {
    quem: 'priestess', nome: 'Uma cova para o mestre', brasas: 2, xp: 30, moedas: 20, traz: 'priestess', alvos: { passo: 2 }, conta: () => ({}),
    pede: [['priestess', 'Vocês que desceram ao templo? Deixaram a porta aberta.'], ['warrior', 'Tinha um sacerdote lá embaixo.'],
      ['priestess', 'Tinha. Me ensinou tudo. Menos a deixar alguém ir embora.'], ['priestess', 'Quero enterrá-lo direito. Falem com a Coveira. Comigo ela só fala de preço.']],
    // o que ela diz, em cada passo, a quem volta antes da hora
    repete: ['Quero enterrá-lo direito. Falem com a Coveira. Comigo ela só fala de preço.', 'Tinha. Me ensinou tudo. Menos a deixar alguém ir embora.'],
    passos: [['coveira', [['coveira', 'Cova de sacerdote eu faço. Uma vez. Se ele levantar, cobro dobrado.'], ['coveira', 'E lavem os ossos antes. Água, só a da fonte.']]],
      ['boticaria', [['boticaria', 'Água da fonte é de graça. O balde eu cobro. Hoje, não.']]]],
    entrega: [['priestess', 'Fechei eu mesma. É a primeira vez que ele fica onde eu deixo.'], ['rogue', 'Fez bem.'],
      ['priestess', 'Não sobrou templo para varrer. E vocês têm cara de quem apanha.'], ['dwarf', 'Todo dia. Pegue suas coisas.']],
  },
};

export const NO_QUADRO = 3; // quantas aparecem por vez; aceita, só uma
export const LISTA = {
  baldes: { nome: 'Baldes atrás da forja', texto: '4 Slimes Verdes e 3 Azuis', xp: 25, moedas: 20, alvos: { verdes: 4, azuis: 3 }, conta: (v) => ({ verdes: quantos(v, 'green-slime'), azuis: quantos(v, 'blue-slime') }) },
  chao: { nome: 'Ninguém no chão', texto: '2 lutas contra 3 monstros com os quatro de pé', xp: 30, moedas: 25, alvos: { lutas: 2 }, conta: (v) => ({ lutas: v.inimigos.length === 3 && v.dePe ? 1 : 0 }) },
  golpe: { nome: 'Olho no golpe', texto: '6 aparos', xp: 30, moedas: 25, alvos: { aparos: 6 }, conta: (v) => ({ aparos: v.feitos.aparos ?? 0 }) },
  frasco: { nome: 'Sem gastar frasco', texto: '2 lutas contra 3 monstros sem poção', xp: 25, moedas: 20, alvos: { lutas: 2 }, conta: (v) => ({ lutas: v.inimigos.length === 3 && !v.feitos.pocoes ? 1 : 0 }) },
  ladroes: { nome: 'Ladrões da colheita', texto: '4 Batedores e 3 Saltadores', etapa: ETAPA_FLORESTA, xp: 45, moedas: 30, alvos: { batedores: 4, saltadores: 3 }, conta: (v) => ({ batedores: quantos(v, 'goblin-scout'), saltadores: quantos(v, 'hopper-goblin') }) },
  salto: { nome: 'No ar, não', texto: 'Cancelar 3 saltos acertando as Pernas', etapa: ETAPA_FLORESTA, xp: 35, moedas: 30, alvos: { saltos: 3 }, conta: (v) => ({ saltos: v.feitos.saltos ?? 0 }) },
};

const n = (x) => (Array.isArray(x) ? x.length : x ?? 0);
export const totalDe = (m) => Object.values(m.alvos).reduce((a, b) => a + b, 0);
export const feitoDe = (m, p) => Object.entries(m.alvos).reduce((a, [k, alvo]) => a + Math.min(alvo, n(p[k])), 0);
export const cumprida = (m, p) => feitoDe(m, p) >= totalDe(m);
// O progresso `p` depois de somar `ganho`, sem passar do alvo.
export function somar(m, p, ganho) {
  const q = { ...p };
  for (const [k, alvo] of Object.entries(m.alvos)) {
    if (Array.isArray(ganho[k])) q[k] = [...new Set([...(q[k] ?? []), ...ganho[k]])].slice(0, alvo);
    else if (ganho[k]) q[k] = Math.min(alvo, (q[k] ?? 0) + ganho[k]);
  }
  return q;
}
// O progresso lido do jogo salvo: só contador que existe, dentro do alvo.
export function progressoValido(m, p) {
  const q = {}, inteiro = (x) => Number.isInteger(x) && x >= 0;
  for (const [k, alvo] of Object.entries(m.alvos)) {
    const x = p?.[k];
    if (k === 'bandos') { if (Array.isArray(x)) q[k] = [...new Set(x.filter((i) => inteiro(i) && i < 100))].slice(0, alvo); }
    else if (inteiro(x) && x > 0) q[k] = Math.min(alvo, x);
  }
  return q;
}
