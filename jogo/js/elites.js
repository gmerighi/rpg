// Inimigos elite: quando surgem, quem são e o que soltam. Só regra; o sorteio recebe o acaso de fora, para o teste repetir.
import { INIMIGOS, REGIOES, xpDoMonstro } from './dados.js';
import { RUNAS } from './runas.js';
import { sorte } from './sorte.js';

// Chance de surgir pelas vitórias na região desde o último elite.
export const chanceDeElite = (vitorias) => (vitorias >= 5 ? 1 : vitorias === 4 ? 0.8 : vitorias === 3 ? 0.6 : 0.05);
export const QUEDA_PEDRA = 0.25;
export const PEDRA_DA_REGIAO = ['gelo', 'raio', 'sangue', 'fogo']; // na ordem de REGIOES: campos da vila, floresta, Ruínas e templo, Mina
const FATOR = { vida: 2.5, atk: 1.5, xp: 2, moedas: 3 };

// `alto`: o quanto o desenho dele passa do alto do monstro base (cristais de gelo), para o corpo ficar do mesmo tamanho.
const elite = (base, nome, alto = 1) => {
  const m = INIMIGOS[base], regiao = REGIOES.findIndex((r) => r.monstros.includes(base));
  return { ...m, nome, base, alt: Math.round(m.alt * alto), elite: true, regiao, pedra: PEDRA_DA_REGIAO[regiao], ...Object.fromEntries(Object.entries(FATOR).map(([k, f]) => [k, k === 'vida' ? Math.round(m[k] * f) : m[k] * f])) };
};
// Mesmo formato de INIMIGOS, e entram nele: a tela, o salvo e as lutas tratam o elite como qualquer monstro.
export const ELITES = {
  'slime-geada': elite('green-slime', 'Slime de Geada', 1.15), 'slime-glacial': elite('blue-slime', 'Slime Glacial', 1.3),
  'goblin-tormenta': elite('goblin-scout', 'Goblin da Tormenta'), 'saltador-trovao': elite('hopper-goblin', 'Saltador do Trovão'),
  'esqueleto-rubro': elite('skeleton-warrior', 'Esqueleto Rubro'), 'guarda-sangrento': elite('temple-guard', 'Guarda Sangrento'),
  'orc-fornalha': elite('orc-warrior', 'Orc da Fornalha'), 'berserker-fogo': elite('orc-berserker', 'Berserker de Fogo', 1.07),
  'golem-incandescente': elite('stone-golem', 'Golem Incandescente'), 'golem-cinzas': elite('moss-golem', 'Golem de Cinzas'),
};
Object.assign(INIMIGOS, ELITES);
const DE = Object.fromEntries(Object.entries(ELITES).map(([id, e]) => [e.base, id]));
export const eliteDe = (tex) => (Object.hasOwn(DE, tex) ? DE[tex] : null);
export const baseDe = (tex) => (Object.hasOwn(ELITES, tex) ? ELITES[tex].base : tex); // para abates e missões

// A região de um grupo de monstros, elite ou não; -1 nos chefes.
export const regiaoDe = (inimigos) => REGIOES.findIndex((r) => r.monstros.includes(baseDe(inimigos?.[0])));

// ---- a contagem, por região: { 0: n, 1: n, 2: n, 3: n }, no jogo salvo ----
export function conferirContagem(d) {
  return Object.fromEntries(PEDRA_DA_REGIAO.map((_, r) => [r, Number.isInteger(d?.[r]) && d[r] > 0 ? Math.min(5, d[r]) : 0]));
}
// Ao começar uma luta na região: diz se surge um elite; surgindo, a contagem zera.
export function sortearElite(contagem, regiao, acaso = sorte) {
  const c = conferirContagem(contagem), surge = Object.hasOwn(c, regiao) && acaso() < chanceDeElite(c[regiao]);
  if (surge) c[regiao] = 0;
  return { surge, contagem: c };
}
// Ao vencer. A vitória contra o elite não conta: a contagem recomeça na luta seguinte.
export function contarVitoria(contagem, regiao, teveElite = false) {
  const c = conferirContagem(contagem);
  if (!teveElite && Object.hasOwn(c, regiao)) c[regiao] = Math.min(5, c[regiao] + 1);
  return c;
}

// Um monstro do grupo, ao acaso, vira o elite dele. Sem monstro que tenha elite (chefes), nada muda e `elite` é null.
export function trocarPorElite(inimigos, acaso = sorte) {
  const podem = inimigos.map((t, i) => (eliteDe(t) ? i : -1)).filter((i) => i >= 0);
  if (!podem.length) return { inimigos: [...inimigos], elite: null, posicao: -1 };
  const posicao = podem[Math.min(podem.length - 1, Math.floor(acaso() * podem.length))], id = eliteDe(inimigos[posicao]);
  return { inimigos: inimigos.map((t, i) => (i === posicao ? id : t)), elite: id, posicao };
}
// A luta (da história ou solta) com o elite: a XP dele entra em dobro, ou seja, soma mais uma vez a do monstro.
export function lutaComElite(luta, acaso = sorte) {
  const { inimigos, elite: id } = trocarPorElite(luta.inimigos, acaso);
  return id ? { ...luta, inimigos, elite: id, xp: luta.xp + xpDoMonstro(ELITES[id].base, luta.regiao, luta.mais) } : luta;
}
export const quedaDaPedra = (tex, acaso = sorte) => (Object.hasOwn(ELITES, tex) && acaso() < QUEDA_PEDRA ? ELITES[tex].pedra : null);

// O golpe do elite usa a runa dele, com a força de uma pedra. `dano`: o que entrou no herói `alvo`. Não aplica nada.
export function runaDoGolpe(tex, dano, alvo, herois = [], acaso = sorte) {
  const efeito = { espalha: [], salto: null, atrasa: false, cura: 0 };
  const runa = Object.hasOwn(ELITES, tex) ? RUNAS[ELITES[tex].pedra] : null;
  if (!runa || !(dano > 0)) return efeito;
  const parte = (f) => Math.max(1, Math.round(dano * f));
  const outros = herois.filter((h) => h && h !== alvo && h.vivo !== false);
  if (runa.espalha) efeito.espalha = outros.map((h) => ({ alvo: h, dano: parte(runa.espalha) })); // o Fogo pega em todos os outros
  if (runa.salto && outros.length) efeito.salto = { alvo: outros[Math.min(outros.length - 1, Math.floor(acaso() * outros.length))], dano: parte(runa.salto) };
  if (runa.atrasa) efeito.atrasa = acaso() < runa.atrasa;
  if (runa.cura) efeito.cura = parte(runa.cura);
  return efeito;
}
