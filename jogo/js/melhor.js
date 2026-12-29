// "Há coisa melhor na mochila": o que o ponto dourado marca e o que o botão "Equipar melhor" veste.
// No corpo vale a peça de maior valor. Nas mãos, o herói segue lutando do mesmo jeito: a troca é só por peça do mesmo tipo.
// A segunda mão vazia de quem usa arma de uma mão recebe escudo; sem escudo, ataque; por último, MP. Os números de um tipo não se comparam com os do outro.
import { jogo, equipar, podeEquipar } from './progresso.js';
import { ITENS, LUGARES_EM_USO, valorNaMao, cabeEm, quemUsa } from './itens.js';

const ORDEM = ['Armadura', 'Ataque', 'MP', 'Vida'], ordem = (i) => ORDEM.indexOf(ITENS[i.id].dado);
const tipo = (id) => { const i = ITENS[id]; return `${i.lugar} ${i.dado} ${!!i.duas} ${!!i.perto}`; };
// Quanto o item soma a mais do que está no lugar `l` de quem o usa; 0 se não é troca para ali. `cls`: quem usa o item sem dono.
function ganho(item, l, cls) {
  const it = ITENS[item.id], quem = quemUsa(item.id, cls);
  if (!quem) return 0;
  const { arma, [l]: atual } = jogo.veste[quem], naMao = l === 'arma' || l === 'apoio';
  if (l === 'apoio' && !atual) return arma && !ITENS[arma.id].duas && cabeEm(item.id, quem, l) ? valorNaMao(item, l) : 0;
  if (naMao ? !atual || tipo(atual.id) !== tipo(item.id) : it.lugar !== l) return 0;
  // a melhoria da armadura vale vida e não aparece no valor: a troca não pode perdê-la
  if (atual && it.dado === 'Armadura' && (item.m ?? 0) < (atual.m ?? 0)) return 0;
  return Math.max(0, valorNaMao(item, l) - (atual ? valorNaMao(atual, l) : 0));
}
export const ehMelhor = (item, cls) => LUGARES_EM_USO.some((l) => ganho(item, l, cls) > 0);

// A próxima troca que melhora o herói, ou null. A mão principal vem antes da outra: é nela que a melhor arma rende inteira.
function proxima(cls) {
  const dele = jogo.bolsa.filter((i) => (quemUsa(i.id, cls) ?? cls) === cls);
  for (const l of LUGARES_EM_USO) {
    const mao = l === 'apoio' ? 'apoio' : undefined;
    const [item] = dele.filter((i) => ganho(i, l, cls) > 0 && podeEquipar(i, mao, cls)).sort((a, b) => ordem(a) - ordem(b) || ganho(b, l, cls) - ganho(a, l, cls));
    if (item) return { item, mao };
  }
  return null;
}
export const temMelhor = (cls) => !!proxima(cls);
// Cada troca só aumenta o valor de um lugar, então isto termina. Devolve quantas fez.
export function equiparMelhor(cls) {
  let n = 0;
  for (let t = proxima(cls); t && equipar(t.item, t.mao, cls); t = proxima(cls)) n++;
  return n;
}
