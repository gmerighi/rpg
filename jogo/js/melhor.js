// "Há coisa melhor na mochila": o que o ponto dourado marca e o que o botão "Equipar melhor" veste.
// No corpo vale a peça de maior valor. Nas mãos, o herói segue lutando do mesmo jeito: a troca é só por peça do mesmo tipo.
// A segunda mão vazia de quem usa arma de uma mão recebe escudo; sem escudo, ataque; por último, MP. Os números de um tipo não se comparam com os do outro.
import { jogo, equipar, podeEquipar } from './progresso.js';
import { ITENS, LUGARES_EM_USO, valorNaMao, cabeEm } from './itens.js';

const ORDEM = ['Armadura', 'Ataque', 'MP'], ordem = (i) => ORDEM.indexOf(ITENS[i.id].dado);
const tipo = (id) => { const i = ITENS[id]; return `${i.lugar} ${i.dado} ${!!i.duas} ${!!i.perto}`; };
// Quanto o item soma a mais do que está no lugar `l` de quem o usa; 0 se não é troca para ali.
function ganho(item, l) {
  const it = ITENS[item.id], { arma, [l]: atual } = jogo.veste[it.de], naMao = l === 'arma' || l === 'apoio';
  if (l === 'apoio' && !atual) return arma && !ITENS[arma.id].duas && cabeEm(item.id, it.de, l) ? valorNaMao(item, l) : 0;
  if (naMao ? !atual || tipo(atual.id) !== tipo(item.id) : it.lugar !== l) return 0;
  return Math.max(0, valorNaMao(item, l) - (atual ? valorNaMao(atual, l) : 0));
}
export const ehMelhor = (item) => LUGARES_EM_USO.some((l) => ganho(item, l) > 0);

// A próxima troca que melhora o herói, ou null. A mão principal vem antes da outra: é nela que a melhor arma rende inteira.
function proxima(cls) {
  const dele = jogo.bolsa.filter((i) => ITENS[i.id].de === cls);
  for (const l of LUGARES_EM_USO) {
    const mao = l === 'apoio' ? 'apoio' : undefined;
    const [item] = dele.filter((i) => ganho(i, l) > 0 && podeEquipar(i, mao)).sort((a, b) => ordem(a) - ordem(b) || ganho(b, l) - ganho(a, l));
    if (item) return { item, mao };
  }
  return null;
}
export const temMelhor = (cls) => !!proxima(cls);
// Cada troca só aumenta o valor de um lugar, então isto termina. Devolve quantas fez.
export function equiparMelhor(cls) {
  let n = 0;
  for (let t = proxima(cls); t && equipar(t.item, t.mao); t = proxima(cls)) n++;
  return n;
}
