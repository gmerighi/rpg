// Regras das runas e dos elites (runas.js e elites.js), sem tela. Uso: node jogo/testes/runas.mjs
import assert from 'node:assert/strict';
import { INIMIGOS, LUTAS, CHEFES, lutaSolta } from '../js/dados.js';
import { RUNAS, forcaDe, encaixesDe, precoDoEncaixe, runasValidas, golpeComRunas, golpeRunico, carregarRunico, runicoPronto, usarRunico } from '../js/runas.js';
import { ELITES, chanceDeElite, conferirContagem, sortearElite, contarVitoria, trocarPorElite, lutaComElite, quedaDaPedra, runaDoGolpe, baseDe } from '../js/elites.js';

const sempre = () => 0, nunca = () => 0.999999;
const semente = (s) => () => { s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t ^= t + Math.imul(t ^ (t >>> 7), 61 | t); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
let n = 0;
const caso = (nome, f) => { f(); n++; console.log(`ok ${nome}`); };
const m = (tex) => ({ tex, vivo: true });

caso('cinco runas e a força por quantidade', () => {
  assert.deepEqual(Object.keys(RUNAS), ['fogo', 'raio', 'gelo', 'sangue', 'luz']);
  assert.deepEqual([0, 1, 2, 3, 4].map(forcaDe), [0, 1, 1.6, 2.4, 2.4]);
});
caso('encaixes pela raridade, abertos no ferreiro e preços', () => {
  const e = (r, abertos) => encaixesDe({ id: 'espada-aco', r, abertos });
  assert.deepEqual(['comum', 'raro', 'epico', 'lendario'].map((r) => e(r)), [1, 2, 3, 3]);
  assert.deepEqual([e('comum', 1), e('comum', 2), e('comum', 9), e('raro', 1), e('comum', -1), e('comum', 'x')], [2, 3, 3, 3, 1, 1]);
  const p = (r, abertos) => precoDoEncaixe({ id: 'espada-aco', r, abertos });
  assert.deepEqual([p('comum'), p('comum', 1), p('comum', 2), p('raro'), p('epico')], [400, 800, null, 800, null]);
  for (const id of ['adaga-aco', 'orbe', 'warrior-escudo-5', 'warrior-corpo-5']) assert.equal(encaixesDe({ id, r: 'epico' }), 0);
  assert.equal(precoDoEncaixe({ id: 'orbe', r: 'comum' }), null);
});
caso('runas de um item salvo', () => {
  const v = (x) => runasValidas({ id: 'espada-aco', r: 'comum', ...x });
  assert.deepEqual(v({}), { runas: [], abertos: 0, sobram: [] });
  assert.deepEqual(v({ runas: ['agua', 'toString', '__proto__', 7, null, 'gelo'] }), { runas: ['gelo'], abertos: 0, sobram: [] });
  assert.deepEqual(v({ runas: 'fogo' }).runas, []);
  assert.deepEqual(v({ runas: ['fogo', 'raio', 'gelo', 'luz'] }), { runas: ['fogo'], abertos: 0, sobram: ['raio', 'gelo', 'luz'] });
  assert.deepEqual(v({ runas: ['fogo', 'raio'], abertos: 99 }), { runas: ['fogo', 'raio'], abertos: 2, sobram: [] });
  assert.equal(v({ r: 'epico', abertos: 2 }).abertos, 0);
  for (const i of [null, {}, { id: 'nada', r: 'comum', runas: ['fogo'] }, { id: 'espada-aco', r: 'x', runas: ['fogo'] }]) assert.deepEqual(runasValidas(i).runas, []);
});
caso('efeitos no ataque comum', () => {
  const alvo = m('green-slime'), a = m('blue-slime'), b = m('green-slime'), morto = { ...m('green-slime'), vivo: false }, heroi = { heroi: true, vivo: true };
  const todos = [alvo, a, morto, heroi, b];
  const fogo = (k) => golpeComRunas(Array(k).fill('fogo'), 100, alvo, todos, sempre).espalha;
  assert.deepEqual(fogo(1).map((x) => [x.alvo, x.dano, x.tipo]), [[a, 25, 'fogo'], [b, 25, 'fogo']]);
  assert.deepEqual([fogo(2)[0].dano, fogo(3)[0].dano], [40, 60]);
  const raio = golpeComRunas(['raio'], 100, alvo, todos, nunca).salto;
  assert.deepEqual([raio.alvo, raio.dano], [b, 40]);
  assert.equal(golpeComRunas(['raio', 'raio', 'raio'], 100, alvo, todos, sempre).salto.dano, 96);
  assert.equal(golpeComRunas(['gelo'], 100, alvo, [], () => 0.19).atrasa, true);
  assert.equal(golpeComRunas(['gelo'], 100, alvo, [], () => 0.2).atrasa, false);
  assert.equal(golpeComRunas(['gelo', 'gelo', 'gelo'], 100, alvo, [], () => 0.47).atrasa, true);
  assert.equal(golpeComRunas(['sangue', 'sangue'], 100, alvo).cura, 24);
  assert.equal(golpeComRunas(['luz'], 100, m('temple-guard')).bonus, 30);
  assert.equal(golpeComRunas(['luz'], 100, { tex: 'x', osso: true }).bonus, 30);
  assert.equal(golpeComRunas(['luz'], 100, alvo).bonus, 0);
  const mista = golpeComRunas(['fogo', 'sangue', 'raio'], 100, alvo, todos, sempre); // diferentes: cada uma cheia
  assert.deepEqual([mista.espalha[0].dano, mista.salto.dano, mista.cura], [25, 40, 15]);
});
caso('sem vizinho, alvo único, alvo herói e sem runa', () => {
  const alvo = m('green-slime'), nada = { espalha: [], salto: null, atrasa: false, cura: 0, bonus: 0 };
  for (const outros of [undefined, [], [alvo], [{ ...m('blue-slime'), vivo: false }], [{ heroi: true }]]) {
    assert.deepEqual(golpeComRunas(['fogo', 'raio'], 50, alvo, outros, sempre), nada);
  }
  assert.deepEqual(golpeComRunas(['fogo', 'sangue'], 50, { heroi: true }, [alvo], sempre), nada);
  assert.deepEqual(golpeComRunas([], 50, alvo, [m('blue-slime')], sempre), nada);
  assert.deepEqual(golpeComRunas(undefined, 50, alvo), nada);
  assert.deepEqual(golpeComRunas(['sangue'], 0, alvo), nada);
  assert.equal(golpeComRunas(['sangue'], 1, alvo).cura, 1);
});
caso('golpe rúnico e carga', () => {
  for (const [r, nome] of [['fogo', 'Explosão'], ['raio', 'Tempestade'], ['gelo', 'Nevasca'], ['sangue', 'Lua de sangue'], ['luz', 'Aurora']]) assert.equal(golpeRunico([r, r, r]).nome, nome);
  assert.equal(golpeRunico(['fogo', 'raio', 'luz']).nome, 'Prisma');
  assert.equal(golpeRunico(['luz', 'luz', 'luz']).forca, 1);
  assert.equal(golpeRunico(['fogo', 'raio', 'luz']).forca, 1);
  for (const r of [['gelo', 'gelo', 'raio'], ['gelo', 'raio', 'gelo'], ['raio', 'gelo', 'gelo']]) assert.deepEqual([golpeRunico(r).nome, golpeRunico(r).forca.toFixed(2)], ['Nevasca', '0.67']);
  for (const r of [['fogo', 'fogo'], [], undefined, ['fogo', 'fogo', 'agua']]) assert.equal(golpeRunico(r), null);
  let c = 0;
  for (const pronto of [false, false, true, true]) { c = carregarRunico(c); assert.equal(runicoPronto(c), pronto); }
  assert.equal(c, 3);
  assert.equal(usarRunico(c), 0);
});
caso('os dez elites', () => {
  assert.deepEqual(Object.values(ELITES).map((e) => [e.nome, e.base, e.pedra]), [['Slime de Geada', 'green-slime', 'gelo'], ['Slime Glacial', 'blue-slime', 'gelo'],
    ['Goblin da Tormenta', 'goblin-scout', 'raio'], ['Saltador do Trovão', 'hopper-goblin', 'raio'], ['Esqueleto Rubro', 'skeleton-warrior', 'sangue'], ['Guarda Sangrento', 'temple-guard', 'sangue'],
    ['Orc da Fornalha', 'orc-warrior', 'fogo'], ['Berserker de Fogo', 'orc-berserker', 'fogo'], ['Golem Incandescente', 'stone-golem', 'fogo'], ['Golem de Cinzas', 'moss-golem', 'fogo']]);
  for (const e of Object.values(ELITES)) {
    const b = INIMIGOS[e.base];
    assert.deepEqual([e.vida, e.atk, e.xp, e.moedas], [Math.round(b.vida * 2.5), b.atk * 1.5, b.xp * 2, b.moedas * 3]);
    assert.deepEqual([e.golpes, e.fracos, e.forte], [b.golpes, b.fracos, b.forte]);
  }
  assert.equal(baseDe('slime-geada'), 'green-slime');
  assert.equal(baseDe('green-slime'), 'green-slime');
});
caso('chance e contagem por região', () => {
  assert.deepEqual([0, 1, 2, 3, 4, 5, 9].map(chanceDeElite), [0.05, 0.05, 0.05, 0.6, 0.8, 1, 1]);
  assert.deepEqual(conferirContagem({ 0: -1, 1: 2.5, 2: 99, 7: 3 }), { 0: 0, 1: 0, 2: 5, 3: 0 });
  assert.deepEqual(conferirContagem('x'), { 0: 0, 1: 0, 2: 0, 3: 0 });
  let c = contarVitoria(contarVitoria({}, 1), 1);
  assert.deepEqual(c, { 0: 0, 1: 2, 2: 0, 3: 0 });
  assert.equal(sortearElite(c, 1, nunca).surge, false);
  assert.deepEqual(sortearElite(c, 1, sempre), { surge: true, contagem: { 0: 0, 1: 0, 2: 0, 3: 0 } });
  assert.equal(sortearElite({ 2: 5 }, 2, nunca).surge, true);
  assert.equal(sortearElite(c, 9, sempre).surge, false);
  assert.deepEqual(contarVitoria({ 1: 0 }, 1, true), { 0: 0, 1: 0, 2: 0, 3: 0 });
});
caso('troca no grupo, XP e chefe', () => {
  assert.deepEqual(trocarPorElite(['green-slime', 'blue-slime'], nunca), { inimigos: ['green-slime', 'slime-glacial'], elite: 'slime-glacial', posicao: 1 });
  for (const chefe of Object.keys(CHEFES)) assert.equal(trocarPorElite([chefe], sempre).elite, null);
  const l = lutaComElite(LUTAS[0], sempre), s = lutaComElite(lutaSolta(['goblin-scout']), sempre);
  assert.deepEqual([l.xp, l.inimigos], [38, ['slime-geada', 'green-slime']]);
  assert.deepEqual([s.xp, s.solta, s.inimigos], [36, true, ['goblin-tormenta']]);
  assert.deepEqual(LUTAS[0].inimigos, ['green-slime', 'green-slime']);
});
caso('queda da pedra', () => {
  assert.equal(quedaDaPedra('slime-geada', () => 0.249), 'gelo');
  assert.equal(quedaDaPedra('slime-geada', () => 0.25), null);
  assert.equal(quedaDaPedra('green-slime', sempre), null);
});
caso('golpe do elite', () => {
  const a = { vivo: true }, b = { vivo: true }, caido = { vivo: false };
  assert.deepEqual(runaDoGolpe('goblin-tormenta', 20, a, [a, caido, b], sempre).salto, { alvo: b, dano: 8 });
  assert.equal(runaDoGolpe('goblin-tormenta', 20, a, [a], sempre).salto, null);
  assert.equal(runaDoGolpe('slime-geada', 20, a, [a, b], sempre).atrasa, true);
  assert.equal(runaDoGolpe('esqueleto-rubro', 20, a, [a, b], sempre).cura, 3);
  assert.deepEqual(runaDoGolpe('golem-cinzas', 20, a, [a, caido, b], sempre).espalha, [{ alvo: b, dano: 5 }]); // o Fogo pega nos outros de pé
  assert.deepEqual(runaDoGolpe('green-slime', 20, a, [a, b], sempre), { espalha: [], salto: null, atrasa: false, cura: 0 });
  assert.deepEqual(runaDoGolpe('slime-geada', 0, a, [a, b], sempre), { espalha: [], salto: null, atrasa: false, cura: 0 });
});
caso('frequência em simulação: um elite a cada 4,1 lutas, uma pedra a cada 16 ou 17', () => {
  const acaso = semente(11), lutas = 400000;
  let c = {}, elites = 0, pedras = 0;
  for (let i = 0; i < lutas; i++) {
    const s = sortearElite(c, 0, acaso);
    c = contarVitoria(s.contagem, 0, s.surge);
    if (s.surge) { elites++; if (quedaDaPedra('slime-geada', acaso)) pedras++; }
  }
  console.log(`   elite a cada ${(lutas / elites).toFixed(2)} lutas, pedra a cada ${(lutas / pedras).toFixed(2)}`);
  assert.ok(Math.abs(lutas / elites - 4.12) < 0.03);
  assert.ok(Math.abs(lutas / pedras - 16.5) < 0.3);
});
console.log(`${n} casos passaram`);
