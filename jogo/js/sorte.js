// O acaso de tudo o que vai para o jogo salvo: elite, pedra, emboscada, item, poção, baú, banca e quadro de missões.
// Quem roda as regras fora do navegador (o servidor, um teste) troca a fonte com `trocarSorte`; a mesma sequência dá o mesmo resultado.
let fonte = () => Math.random();
export const sorte = () => fonte();
export function trocarSorte(f) { fonte = f; }
