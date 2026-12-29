// Apoio de testar_atos.py.
// `servidor <semente>`: as regras do servidor, com um acaso que se repete.
// `regras <caso>`: confere itens, forja, livros e jogo salvo.
// `direto <semente> <quantos> <agora>`: joga direto no progresso.js, como as cenas fazem, e devolve os atos e o jogo salvo do fim.
const [modo, semente, quantos, inicio] = process.argv.slice(2);
let agora = +inicio;
const acaso = (s) => () => { // mulberry32
  s = (s + 0x6d2b79f5) | 0;
  let t = Math.imul(s ^ (s >>> 15), 1 | s);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

if (modo === 'servidor') (await import('./regras.mjs')).servir(acaso(+semente));
else if (modo === 'medir') {
  // Roda, um a um, os atos que chegam pela entrada, e diz quais chamaram o sorteio (o do jogo ou o Math.random).
  const { readFileSync } = await import('node:fs');
  const { responder } = await import('./regras.mjs');
  const { trocarSorte } = await import('../jogo/js/sorte.js');
  let chamadas = 0;
  const fonte = acaso(+semente), contando = () => { chamadas += 1; return fonte(); };
  trocarSorte(contando);
  Math.random = contando;
  let salvo = null, aux = null, agora = +quantos;
  const sorteiam = new Set(), aceitos = new Set();
  for (const o of JSON.parse(readFileSync(0, 'utf8'))) {
    if (o.ato === '_dia') { agora += 86400; continue; }
    agora += 10;
    chamadas = 0;
    const r = responder({ agora, salvo, aux, ops: [o] });
    if (chamadas) sorteiam.add(o.ato);
    if (!r.resultados) continue;
    aceitos.add(o.ato);
    ({ salvo, aux } = JSON.parse(JSON.stringify(r)));
  }
  process.stdout.write(JSON.stringify({ sorteiam: [...sorteiam], aceitos: [...aceitos] }));
} else if (modo === 'regras') {
  // As regras de itens, forja, livros e jogo salvo, direto no jogo.
  const { strict: assert } = await import('node:assert');
  const guardado = new Map();
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: { getItem: (k) => guardado.get(k) ?? null, setItem: (k, v) => guardado.set(k, v) } });
  const seis = ['warrior', 'mage', 'rogue', 'dwarf', 'priestess', 'necromancer'];
  const sete = [...seis, 'paladin'];
  // um jogo salvo da versão 5, no nível 9, com a chave antiga gravada antes de o jogo abrir
  const cinco = JSON.stringify({ versao: 5, liberados: seis, grupo: seis.slice(0, 4), etapa: 24, brasas: 6, moedas: 4321, xp: Object.fromEntries(seis.map((c) => [c, 2600])),
    veste: { warrior: { arma: { id: 'espada-aco', r: 'raro', m: 3 } } }, bolsa: [{ id: 'escudo-que-nao-ha', r: 'comum' }, { id: 'espadao', r: 'epico' }], vida: { warrior: 7 }, pocoes: { 'pocao-vida': 4 }, abates: { 'green-slime': 12 } });
  guardado.set('a-ultima-forja-5', cinco);
  const P = await import('../jogo/js/progresso.js'), I = await import('../jogo/js/itens.js'), D = await import('../jogo/js/dados.js');
  const { MAGIAS } = await import('../jogo/js/magias.js'), { trocarSorte } = await import('../jogo/js/sorte.js'), M = await import('../jogo/js/melhor.js');
  const J = () => P.jogo;
  const abrir = (d) => P.trazer(P.lerArquivo(JSON.stringify({ versao: 6, liberados: sete, grupo: seis.slice(0, 4), etapa: 24, brasas: 6, ...d })));
  const xp = (nivel) => Object.fromEntries(sete.map((c) => [c, D.XP_NIVEL[nivel - 1]]));
  const i = (id, r = 'comum', m) => ({ id, r, ...(m && { m }) });
  const usa = (cls) => P.magiasEmUso(cls).map((m) => m.id);
  const casos = {
    async postos() { // o que só o jogo faz: Mirante, níveis e soldados na defesa, retomada da luta e conferência do salvo
      const obra = (tipo, x) => ({ tipo, nivel: 1, ...x });
      const floresta = (x) => ({ floresta: { madeira: 0, torres: 0, obras: { 4: obra('mirante') }, time: [], lutas: 0, ataque: null, ...x } });
      const ataque = { lugar: 4, elite: 'goblin-tormenta' };
      abrir({});
      assert.equal('postos' in J(), false, 'sem obra, o salvo de antes não muda');
      // a chance exata sem Mirante é 1 - e^-1: um acaso logo abaixo da metade dela passa com o nível 1, e nenhum passa com o 2
      const pega = (d, acaso, regiao = 'floresta') => {
        abrir({ abates: { 'green-slime': 1 }, ...d });
        P.sorteio.emboscada = () => acaso;
        P.reporMemoria({ semLuta: 10 ** 6 });
        return !!P.emboscar(10000, regiao);
      };
      const cheia = 1 - Math.exp(-1), meio = cheia * 0.5 + 0.01;
      assert.ok(pega({}, meio));
      assert.ok(!pega({ postos: floresta() }, meio));
      assert.ok(pega({ postos: floresta() }, cheia * 0.5 - 0.01));
      assert.ok(!pega({ postos: floresta({ obras: { 4: obra('mirante', { nivel: 2 }) } }) }, 0));
      assert.ok(pega({ postos: floresta() }, meio, 'vila'), 'só na Floresta');
      for (const parado of [{ ataque }, { obras: { 4: obra('mirante', { danificada: true }) } }]) assert.ok(pega({ postos: floresta(parado) }, meio));

      // a defesa: piso no nível 6, média do grupo acima disso, sem Infestação
      const com = (nivel, x = {}) => abrir({ etapa: 19, infesta: 'ligada', xp: xp(nivel), postos: floresta({ ataque }), ...x });
      com(2);
      assert.equal(P.lutaDaDefesa('floresta').piso, 6);
      com(9);
      let luta = P.lutaDaDefesa('floresta');
      assert.deepEqual([luta.piso, luta.mais, luta.regiao, luta.xp, luta.ondas.map((o) => o.length)], [9, undefined, undefined, 200, [2, 3, 3]]);
      assert.equal(luta.ondas[2][2], 'goblin-tormenta');
      // cada dois soldados de pé tiram um monstro das duas primeiras ondas; o prêmio não muda
      for (const [dePe, ondas] of [[1, [2, 3, 3]], [2, [1, 3, 3]], [3, [1, 3, 3]], [4, [1, 2, 3]]]) {
        const time = [0, 1, 2, 3].map((k) => ({ tipo: 'mago', dePe: k < dePe }));
        com(9, { postos: floresta({ ataque, obras: { 4: obra('quartel', { nivel: 2 }) }, time }) });
        luta = P.lutaDaDefesa('floresta');
        assert.deepEqual([luta.ondas.map((o) => o.length), luta.inimigos.length, luta.premiados.length, luta.xp], [ondas, ondas[0] + ondas[1] + ondas[2], 8, 200], `${dePe}`);
      }
      assert.equal(P.lutaDaDefesa('__proto__'), null);

      // a luta guardada: volta igual depois de fechar o jogo, sem ganhar os níveis do chefe, e some sem o ataque
      com(9);
      P.fotografarLuta(null, false, 'floresta');
      P.mudarDificuldade('facil');
      assert.deepEqual([J().luta.defesa, J().luta.mais], ['floresta', undefined]);
      P.trazer(P.lerArquivo(JSON.stringify(J())));
      assert.equal(J().luta.defesa, 'floresta');
      for (const ruim of [{ defesa: '__proto__' }, { defesa: 'ruinas' }]) assert.equal(P.lerArquivo(JSON.stringify({ ...J(), luta: { ...J().luta, ...ruim } })).luta, undefined);
      assert.equal(P.lerArquivo(JSON.stringify({ ...J(), postos: floresta() })).luta, undefined);
      // a vitória ignora o que vier junto da luta: o prêmio é o da tabela, e a história fica onde está
      const antes = J().moedas;
      const ganho = P.vencer({ defesa: 'floresta', xp: 10 ** 6, item: 'espadao', brasa: 6, inimigos: [] }, { herois: [], derrotados: Array(50).fill('red-slime') });
      assert.deepEqual([ganho.xp, ganho.moedas, J().moedas - antes, J().etapa, J().brasas, J().infesta], [200, 86, 86, 19, 6, 'ligada']);
      assert.equal(P.vencer({ defesa: 'floresta' }, { herois: [] }).moedas, 0, 'sem ataque não há prêmio');
    },
    salvo() { // a 5 vira 6 sem perder nada, e a chave dela fica como estava
      assert.equal(J().versao, 6);
      assert.deepEqual([J().moedas, J().etapa, J().brasas, J().vida.warrior, J().pocoes['pocao-vida'], J().abates['green-slime']], [4321, 24, 6, 7, 4, 12]);
      assert.deepEqual(J().veste.warrior.arma, i('espada-aco', 'raro', 3));
      assert.deepEqual(J().bolsa, [i('espadao', 'epico')]);
      assert.equal(P.nivelDoHeroi('priestess'), 9);
      assert.deepEqual(usa('priestess'), ['cura', 'fonte', 'levantar', 'bencao', 'purificar']);
      assert.deepEqual([P.espacosDoHeroi('priestess'), P.espacosDoHeroi('warrior'), P.espacosDoHeroi('mage')], [5, 3, 3]);
      assert.equal(J().magias.mage, undefined); // quem cabe nos espaços do nível não ganha `minimo`
      P.salvar();
      assert.equal(guardado.get('a-ultima-forja-5'), cinco);
      assert.equal(JSON.parse(guardado.get('a-ultima-forja-7')).versao, 6);
      P.comecarNovo(); P.mudarDificuldade('facil'); P.continuar();
      assert.equal(guardado.get('a-ultima-forja-5'), cinco);
      // jogo que já é da 6 não ganha `minimo`: no nível 9 a Sacerdotisa leva três
      abrir({ xp: xp(9) });
      assert.deepEqual(usa('priestess'), ['cura', 'fonte', 'levantar']);
      // registro mexido: só o que o herói pode ter
      abrir({ xp: xp(5), magias: { warrior: { livros: { 'quebra-guarda': 1, chama: 2, provocar: 3, muralha: 9, 'golpe-forte': 1.5 }, uso: ['chama', 'muralha', 'muralha', 'redemoinho'], minimo: 99 },
        mage: { livros: { lanca: -1, fumaca: 1, chama: 2 }, uso: 'chama', minimo: 2 }, deus: { livros: { chama: 1 } } } });
      assert.deepEqual(J().magias, { warrior: { livros: {}, uso: ['muralha'] }, mage: { livros: { chama: 2 }, uso: [] } });
    },
    teto() {
      abrir({ xp: xp(15), veste: { warrior: { arma: i('espada-aco'), apoio: i('warrior-escudo-30', 'lendario'), corpo: i('warrior-corpo-25', 'lendario'), cabeca: i('warrior-cabeca-25', 'lendario') } } });
      const at = D.atributos('warrior', 15, J().veste.warrior);
      assert.ok(at.armadura > 60);
      assert.equal(at.protecao, 0.6);
      assert.equal(I.corteDe(59), 0.59);
    },
    sorteio() {
      const maior = (regiao) => {
        const vistos = new Map();
        for (let k = 0; k < 4000; k++) { trocarSorte(() => k / 4000); const { id } = I.sortearItem(undefined, sete, regiao); vistos.set(id, (vistos.get(id) ?? 0) + 1); }
        assert.ok([...vistos.keys()].every((id) => !I.ITENS[id].deLoja), 'arma de loja no sorteio');
        return [Math.max(...[...vistos.keys()].map((id) => I.ITENS[id].n ?? 0)), vistos];
      };
      for (const [regiao, n] of [[undefined, 10], [null, 10], ['ruinas', 10], ['constructor', 10], ['mina', 15], ['montanha', 20], ['arcana', 25], ['vulcao', 30]]) assert.equal(maior(regiao)[0], n, String(regiao));
      assert.ok(maior('vulcao')[1].has('warrior-escudo-30'));
      const [, v] = maior(); // peso 4 sem nível ou no 5; 1 do 10 em diante
      for (const [quatro, um] of [['amuleto-5', 'amuleto-10'], ['orbe', 'fivela-10'], ['warrior-corpo-5', 'warrior-corpo-10']]) assert.ok(Math.abs(v.get(quatro) / v.get(um) - 4) < 0.5, quatro);
      // a região sai da própria luta
      const caiu = (luta) => {
        let max = 0;
        trocarSorte(acaso(7));
        for (let k = 0; k < 1500; k++) {
          abrir({});
          const g = P.vencer({ xp: 1, solta: true, ...luta }, {});
          for (const it of [g.item, g.bau?.item]) if (it) max = Math.max(max, I.ITENS[it.id].n ?? 0);
        }
        return max;
      };
      assert.equal(caiu({ inimigos: ['green-slime'] }), 10);
      assert.equal(caiu({ inimigos: ['orc-warrior', 'stone-golem'] }), 15);
      assert.equal(caiu({ inimigos: ['skeleton-warrior'], regiao: 'montanha' }), 20);
      assert.equal(caiu({ inimigos: ['orc-warrior', 'goblin-scout'], visita: { i: 1, era: 'orc-berserker' } }), 15);
      assert.equal(caiu({ inimigos: ['orc-warrior', 'temple-guard'], visita: { i: 0, era: 'skeleton-warrior' } }), 10); // o da Mina é o visitante
      trocarSorte(acaso(3));
      for (let n = 0; n < 99; n++) { abrir({}); assert.ok((I.ITENS[P.abrirBau(n, 'bau-madeira').id].n ?? 0) <= 10); }
    },
    banca() {
      for (const [cidade, niveis] of [['vila', [0, 5, 10]], ['ruinas', [10]], ['mina', [10, 15]], ['montanha', [10, 15, 20]], ['arcana', [10, 15, 20, 25]]]) {
        const vistos = new Set();
        trocarSorte(acaso(11));
        for (let k = 0; k < 800; k++) for (const { id } of I.sortearBanca(cidade, sete)) { assert.ok(!I.ITENS[id].deLoja); vistos.add(I.ITENS[id].n ?? 0); }
        assert.deepEqual([...vistos].sort((a, b) => a - b), niveis, cidade);
      }
    },
    acessorio() {
      for (const cls of sete) {
        abrir({ liberados: sete, xp: xp(5), bolsa: [i('amuleto-5'), i('fivela-20', 'raro')] });
        const antes = D.atributos(cls, 5, J().veste[cls]), [a, f] = J().bolsa;
        assert.equal(P.equipar(a), false);
        assert.equal(P.podeEquipar(a, undefined, 'deus'), false);
        assert.equal(P.equipar(a, 'apoio', cls), false);
        assert.deepEqual([P.diferenca(a, undefined, cls), P.diferenca(f, undefined, cls)], [6, 50]); // fivela de ouro rara: 40 x 1,25
        assert.ok(P.equipar(a, undefined, cls) && P.equipar(f, undefined, cls), cls);
        const depois = D.atributos(cls, 5, J().veste[cls]);
        assert.deepEqual([depois.mp - antes.mp, depois.vida - antes.vida, J().bolsa.length], [6, 50, 0]);
        assert.equal(D.exclusivoDe('amuleto-5'), null);
        P.salvar(); P.continuar();
        assert.deepEqual([J().veste[cls].amuleto.id, J().veste[cls].fivela.id], ['amuleto-5', 'fivela-20'], 'o salvo guarda');
        P.perder([cls]);
        assert.equal(J().vida[cls], Math.round(depois.vida / 2), 'quem perde acorda com a metade, contando a roupa');
        assert.ok(P.desequipar(cls, 'fivela') && P.desequipar(cls, 'amuleto'));
        assert.ok(M.ehMelhor(J().bolsa[0], cls) && M.temMelhor(cls));
        M.equiparMelhor(cls);
        assert.ok(J().veste[cls].amuleto && J().veste[cls].fivela, 'equipar melhor');
      }
      abrir({ liberados: ['warrior'], bolsa: [i('amuleto-5')] });
      assert.equal(P.equipar(J().bolsa[0], undefined, 'mage'), false, 'herói que não entrou');
    },
    melhor() { // armadura só troca se não perder melhoria
      abrir({ veste: { warrior: { arma: i('espada-aco'), corpo: i('warrior-corpo-5', 'comum', 2) } }, bolsa: [i('warrior-corpo-10'), i('warrior-corpo-15', 'comum', 1)] });
      assert.equal(M.ehMelhor(J().bolsa[0]), false);
      assert.equal(M.ehMelhor(J().bolsa[1]), false);
      J().bolsa.push(i('warrior-corpo-25', 'comum', 2));
      assert.ok(M.ehMelhor(J().bolsa[2]));
      M.equiparMelhor('warrior');
      assert.equal(J().veste.warrior.corpo.id, 'warrior-corpo-25');
    },
    forja() {
      assert.deepEqual(['comum', 'raro', 'epico', 'lendario', 'x'].map(I.tetoDaRaridade), [3, 5, 7, 9, 0]);
      assert.deepEqual(['vila', 'ruinas', 'mina', 'montanha', 'arcana', 'vulcao', 'x'].map(I.tetoDoFerreiro), [3, 6, 9, 9, 9, 0, 0]);
      for (const [lugar, id, total] of [['arma', 'espada-aco', 1050], ['corpo', 'warrior-corpo-5', 630]]) {
        abrir({ moedas: 5000, veste: { warrior: { arma: i('espada-aco', 'lendario'), corpo: i('warrior-corpo-5', 'lendario') } } });
        for (const [cidade, teto] of [['vila', 3], ['ruinas', 6], ['mina', 9]]) {
          while (P.melhorar('warrior', lugar, cidade));
          assert.equal(J().veste.warrior[lugar].m, teto, `${id} ${cidade}`);
        }
        assert.deepEqual([5000 - J().moedas, I.precoDeMelhorar(J().veste.warrior[lugar])], [total, null]);
      }
      // o ataque sobe 1 por nível; a armadura não muda e a vida sobe 1% por nível, antes da fivela
      assert.equal(I.valorDe(i('espada-aco', 'comum', 3)), 8);
      assert.equal(I.valorDe(i('livro-magia', 'comum', 3)), 13);
      assert.equal(I.valorDe(i('warrior-corpo-5', 'comum', 3)), 6);
      assert.equal(I.valorNaMao(i('espada-aco', 'comum', 3), 'apoio'), 4);
      const veste = { corpo: i('warrior-corpo-5', 'lendario', 9), cabeca: i('warrior-cabeca-5', 'raro', 5), fivela: i('fivela-10') };
      assert.equal(D.atributos('warrior', 15, veste).vida, Math.round(60 * (1 + 0.18 * 14) * 1.14) + 20);
      abrir({ moedas: 5000, veste: { warrior: { arma: i('espada-aco'), amuleto: i('amuleto-5', 'lendario'), fivela: i('fivela-5') } } });
      while (P.melhorar('warrior', 'arma', 'mina'));
      assert.equal(J().veste.warrior.arma.m, 3, 'comum para no +3');
      for (const lugar of ['amuleto', 'fivela', 'corpo', 'constructor']) assert.equal(P.melhorar('warrior', lugar, 'mina'), false, lugar);
      abrir({ veste: { warrior: { arma: i('espada-aco', 'comum', 4), amuleto: i('amuleto-5', 'comum', 1) } }, bolsa: [i('espadao', 'lendario', 9), i('warrior-corpo-5', 'epico', 7)] });
      assert.deepEqual([J().veste.warrior.arma.m, J().veste.warrior.amuleto.m, J().bolsa[0].m, J().bolsa[1].m], [undefined, undefined, 9, 7]);
      // arma rara na loja: três vezes o preço
      abrir({ moedas: 450 });
      assert.equal(P.comprarArma('espada-ruinas', 'epico'), false);
      assert.ok(P.comprarArma('espada-ruinas', 'raro'));
      assert.deepEqual([J().moedas, J().bolsa[0].r], [0, 'raro']);
      assert.deepEqual(Object.values(I.ITENS).filter((x) => x.deLoja).map((x) => `${x.n} ${x.cidade} ${x.preco}`).sort().filter((x, k, l) => l.indexOf(x) === k),
        ['10 mina 150', '10 ruinas 150', '15 mina 300', '20 montanha 600', '25 arcana 1000', '30 vulcao 1500']);
    },
    livros() {
      abrir({ xp: xp(2), moedas: 5000 });
      assert.equal(P.comprarLivro('lanca', 'vila'), false, 'nível');
      abrir({ xp: xp(3), moedas: 119 });
      assert.deepEqual(P.livrosA('mage', 'vila').find((l) => l.id === 'lanca'), { id: 'lanca', degrau: 0, preco: 120, nivelMinimo: 3, pode: false });
      assert.equal(P.comprarLivro('lanca', 'vila'), false, 'moedas');
      abrir({ xp: xp(3), moedas: 1000 });
      assert.ok(!P.livrosA('mage', 'vila').some((l) => l.id === 'chama'), 'a da vila já veio com o nível');
      assert.ok(P.comprarLivro('lanca', 'vila'));
      assert.equal(J().moedas, 880);
      assert.equal(P.comprarLivro('lanca', 'vila'), false, 'o mesmo livro de novo');
      assert.ok(P.comprarLivro('lanca', 'ruinas'));
      assert.deepEqual([J().moedas, P.degrauDe('lanca'), P.magiasEmUso('mage').find((m) => m.id === 'lanca').mult], [736, 1, 4.32]);
      assert.equal(P.comprarLivro('lanca', 'vila'), false, 'degrau menor');
      for (const [id, cidade] of [['provocar', 'ruinas'], ['lanca', 'x'], ['constructor', 'mina']]) assert.equal(P.comprarLivro(id, cidade), false, id);
      // espaços cheios: a comprada fica fora, e a troca põe
      abrir({ xp: xp(3), moedas: 1000 });
      assert.deepEqual(usa('warrior'), ['golpe-forte', 'muralha']); // o nível 3 tem três magias e dois espaços
      abrir({ xp: xp(6), moedas: 1000 });
      assert.ok(P.comprarLivro('quebra-guarda', 'vila'));
      assert.deepEqual(usa('warrior'), ['golpe-forte', 'muralha', 'provocar']);
      assert.ok(P.conhecidas('warrior').some((m) => m.id === 'quebra-guarda'));
      for (const [sai, entra] of [['quebra-guarda', 'provocar'], ['provocar', 'muralha'], ['provocar', 'redemoinho'], ['chama', 'quebra-guarda']]) assert.equal(P.trocarMagia('warrior', sai, entra), false, sai + entra);
      assert.ok(P.trocarMagia('warrior', 'provocar', 'quebra-guarda'));
      assert.deepEqual(usa('warrior'), ['golpe-forte', 'muralha', 'quebra-guarda']);
      J().xp.warrior = D.XP_NIVEL[9]; // um espaço a mais: o que se escolheu fica, e volta a que sobrou
      assert.deepEqual(usa('warrior'), ['golpe-forte', 'muralha', 'provocar', 'quebra-guarda']);
      // o que dura no mapa usa a força do livro, e quem perde conta a roupa
      abrir({ xp: xp(9), magias: { priestess: { livros: { cura: 5 }, uso: [] } }, vida: { warrior: 1 }, efeitos: { warrior: { cura: 3 } } });
      const max = D.atributos('warrior', 9, J().veste.warrior).vida;
      assert.ok(P.passarNoMapa(D.TURNO_NO_MAPA));
      assert.equal(J().vida.warrior, 1 + Math.round(max * 0.5)); // 25% x 2
      assert.equal(MAGIAS.cura.cura, 0.25, 'a tabela não muda');
    },
  };
  await casos[semente]();
} else {
  const guardado = new Map();
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: { getItem: (k) => guardado.get(k) ?? null, setItem: (k, v) => guardado.set(k, v) } });
  const DataReal = Date;
  globalThis.Date = class extends DataReal { constructor(...a) { if (a.length) super(...a); else super(agora * 1000); } };
  const modulo = (m) => import(`../jogo/js/${m}.js`);
  const P = await modulo('progresso');
  const E = await modulo('elites');
  let sorteios = {}; // como o servidor: um sorteio por região, até uma vitória solta nela
  const { OBRAS, SOLDADOS, LUGARES_DOS_POSTOS } = await modulo('postos');
  const D = await modulo('dados'), I = await modulo('itens'), C = await modulo('cidades'), M = await modulo('missoes'), F = await modulo('falas'), R = await modulo('runas');
  (await modulo('sorte')).trocarSorte(acaso(+semente));
  const rnd = acaso(+semente + 1); // o das escolhas, à parte do sorteio do jogo
  const n = (min, max) => min + Math.floor(rnd() * (max - min + 1));
  const um = (l) => l[Math.floor(rnd() * l.length)];
  const ops = [];
  // `_dia` não é ato: diz ao teste que o relógio andou um dia, aqui e no servidor (a torre rende por dia)
  const passarDia = () => { agora += 86400; ops.push({ ato: '_dia' }); };
  const J = () => P.jogo;
  const mapa = JSON.parse((await import('node:fs')).readFileSync(new URL('../jogo/dados/mapa.json', import.meta.url), 'utf8'));
  P.gancho.mapa = mapa;
  const regiaoEm = ([x, y]) => mapa.regioes.find((r) => r.terra.reduce((dentro, [a, b], i) => { const [c, d] = r.terra.at(i - 1);
    return (b > y) !== (d > y) && x < ((c - a) * (y - b)) / (d - b) + a ? !dentro : dentro; }, false))?.id;
  // Aplica; o que o jogo não deixou (false ou null) não vira ato, e o estado volta.
  function fazer(ato, dados, f) {
    const antes = JSON.stringify(J()), memoria = P.lerMemoria();
    const r = f();
    if (r === false || r === null) { P.trazer(JSON.parse(antes)); P.reporMemoria(memoria); return false; }
    ops.push({ ato, dados });
    return true;
  }
  const sempre = (ato, dados, f) => fazer(ato, dados, () => { f(); return true; });
  const tudoAberto = () => J().etapa >= D.ETAPA_MINA && J().torre !== 'de-pe';
  const aberta = (c) => P.turmaCompleta() && (c === 'vila' || (J().torre !== 'de-pe' && J().etapa >= (c === 'ruinas' ? D.ETAPA_RUINAS : D.ETAPA_MINA)));
  const loja = (tipos, cidade) => Object.entries(C.LOJAS).some(([q, l]) => tipos.includes(l.tipo) && (!cidade || l.cidade === cidade) && aberta(l.cidade)
    && C.lojaAberta(q, J().brasas) && (l.tipo === 'descanso' || !P.bandosEm(l.cidade).length));

  function luta() {
    const opcoes = ['solta', 'solta', 'solta', 'emboscada'];
    if (J().etapa < D.ETAPA_FIM && !(J().torre === 'de-pe' && J().etapa >= D.ETAPA_RUINAS) && !P.faltaMissao()) opcoes.push('historia', 'historia', 'historia', 'historia');
    if (J().etapa >= D.ETAPA_FLORESTA && ['de-pe', 'aberta'].includes(J().torre)) opcoes.push('torre');
    if (aberta('ruinas') && P.bandosEm('ruinas').length) opcoes.push('bando', 'bando', 'bando');
    if (J().capitaes.length) opcoes.push('capitao', 'capitao', 'capitao');
    if (P.lutaDaDefesa('floresta')) opcoes.push('defesa', 'defesa', 'defesa');
    let tipo = um(opcoes);
    if (tipo === 'emboscada' && !(J().etapa || Object.keys(J().abates).length)) tipo = 'solta';
    let ref, base, foto = null, cfg;
    if (tipo === 'historia') { const e = D.ETAPAS[J().etapa]; ref = { tipo, etapa: J().etapa }; cfg = e.chefe ?? e.luta; if (e.chefe) tipo = 'chefe'; }
    else if (tipo === 'torre') { ref = { tipo }; cfg = D.CHEFES['torre-arco']; }
    else if (tipo === 'defesa') { ref = { tipo, regiao: 'floresta' }; cfg = P.lutaDaDefesa('floresta'); }
    else if (tipo === 'bando') {
      const b = um(P.bandosEm('ruinas'));
      ref = { tipo, cidade: 'ruinas', n: b.i, onde: [n(0, 900), n(0, 900)] };
      cfg = { ...P.lutaDaqui(b.grupo, 'ruinas'), bando: { cidade: 'ruinas', n: b.i } };
      foto = { n: b.i, cidade: 'ruinas', onde: ref.onde };
    } else if (tipo === 'capitao') {
      const c = um(J().capitaes);
      ref = { tipo, ...(c.n === undefined ? { id: c.id } : { n: c.n }) };
      base = P.lutaDoCapitao(c, regiaoEm(c.n === undefined ? c.em : mapa.slimes[c.n].em));
      cfg = base;
      foto = { ...(c.n !== undefined && { n: c.n }), capitao: base.capitao };
    } else if (tipo === 'solta') {
      const num = um([0, 1, 2, 3, 4, 5, 6, ...(J().etapa >= 4 ? [7, 8, 9, 10] : []), ...(aberta('ruinas') ? [11, 12, 13, 14] : []), ...(tudoAberto() ? [15, 18, 20, 25] : [])]);
      const grupos = { 0: 'green-slime', 1: 'green-slime green-slime', 2: 'blue-slime', 3: 'green-slime blue-slime', 4: 'green-slime green-slime green-slime',
        5: 'blue-slime blue-slime', 6: 'blue-slime green-slime blue-slime', 7: 'goblin-scout hopper-goblin', 8: 'goblin-scout hopper-goblin goblin-scout',
        9: 'hopper-goblin goblin-scout', 10: 'hopper-goblin goblin-scout hopper-goblin', 11: 'skeleton-warrior skeleton-warrior', 12: 'skeleton-warrior temple-guard',
        13: 'temple-guard temple-guard', 14: 'skeleton-warrior temple-guard skeleton-warrior', 15: 'stone-golem moss-golem', 18: 'orc-warrior orc-berserker',
        20: 'ghost-wraith ice-elemental', 25: 'dark-knight shadow-stalker dark-knight' };
      if (P.capitaoDe({ n: num })) return;
      ref = { tipo, n: num, novos: true };
      // a região do grupo no mapa, como o servidor: onde o lugar tem nível, os monstros e a XP sobem
      base = P.lutaDaqui(grupos[num].split(' '), regiaoEm(mapa.slimes[num].em));
      foto = { n: num };
    } else {
      const monstros = [um(['green-slime', 'blue-slime']), um(['green-slime', 'blue-slime'])];
      ref = { tipo, regiao: 'vila', monstros };
      base = { ...P.lutaDaqui(monstros, 'vila'), emboscada: true };
      foto = { emboscada: true, daRegiao: 'vila' };
    }
    const sorteia = tipo === 'solta' || tipo === 'emboscada';
    const regiao = sorteia ? E.regiaoDe(base.inimigos) : -1;
    const sortear = () => { // como sortearDe e lutaDoSorteio de regras.mjs
      let g = sorteios[regiao];
      if (!g) {
        const { elite, mistura } = P.sorteio, vistos = [], misturas = [];
        P.sorteio.elite = () => vistos[vistos.push(elite()) - 1];
        P.sorteio.mistura = () => misturas[misturas.push(mistura()) - 1];
        const luta = P.talvezElite(base);
        Object.assign(P.sorteio, { elite, mistura });
        g = sorteios[regiao] = { surge: !!luta.elite, qual: vistos[1] ?? 0, mistura: misturas };
      }
      let k = 0;
      cfg = P.misturar(g.surge ? E.lutaComElite(base, () => g.qual) : base, () => (g.mistura[k++] ??= P.sorteio.mistura()));
    };
    const abrir = () => {
      if (sorteia) sempre('talvezElite', { luta: ref }, sortear);
      sempre('fotografarLuta', { luta: ref }, () => P.fotografarLuta(foto && { ...foto, grupo: [...cfg.inimigos], ...(cfg.regiao && { regiao: cfg.regiao }),
        ...(cfg.piso && { piso: cfg.piso }), ...(cfg.mais && { mais: cfg.mais }), ...(cfg.visita && { visita: cfg.visita }) }, tipo === 'torre', tipo === 'defesa' ? 'floresta' : null));
    };
    abrir();
    const monstros = (cfg.inimigos ?? [cfg.tex]).map((t) => D.INIMIGOS[t]);
    if (monstros.some((m) => m.osso) && J().vela) fazer('gastarVela', {}, () => P.gastarVela());
    const pocoes = () => Object.keys(J().pocoes).filter((k) => J().pocoes[k] > 0);
    if (rnd() < 0.3 && pocoes().length) { const id = um(pocoes()); fazer('gastarPocao', { id }, () => P.gastarPocao(id)); }
    if (monstros.some((m) => m.golpes?.includes('roubo')) && rnd() < 0.5) {
      let levado = 0;
      sempre('furtar', {}, () => { levado = P.furtar(D.GOLPES.roubo.moedas); });
      if (levado && rnd() < 0.7) sempre('recuperar', { n: levado }, () => P.recuperar(levado));
    }
    if (rnd() < 0.05) { // jogo fechado no meio: volta à foto e recomeça a mesma luta
      sempre('retomarLuta', {}, () => P.retomarLuta());
      if (sorteia) ops.push({ ato: 'talvezElite', dados: { luta: ref } });
      sempre('fotografarLuta', { luta: ref }, () => P.fotografarLuta(foto && { ...foto, grupo: [...cfg.inimigos], ...(cfg.regiao && { regiao: cfg.regiao }),
        ...(cfg.piso && { piso: cfg.piso }), ...(cfg.mais && { mais: cfg.mais }), ...(cfg.visita && { visita: cfg.visita }) }, tipo === 'torre', tipo === 'defesa' ? 'floresta' : null));
    }
    const campo = P.emCampo({ historia: !foto && tipo !== 'defesa', chefe: tipo === 'chefe' || tipo === 'torre' });
    const apoios = campo.flatMap((c) => D.apoiosDe(c, P.nivelDoHeroi(c))).filter((a) => D.DURAM.includes(a.id));
    const herois = campo.map((cls, i) => {
      const max = D.atributos(cls, P.nivelDoHeroi(cls), J().veste[cls]), vivo = i === 0 || rnd() < 0.85;
      const efeitos = apoios.length && rnd() < 0.3 ? { [um(apoios).id]: n(1, 3) } : {};
      return { cls, vivo, vida: vivo ? n(1, max.vida) : 0, mp: n(0, max.mp), efeitos };
    });
    const completos = () => herois.map((u) => ({ ...u, max: D.atributos(u.cls, P.nivelDoHeroi(u.cls), J().veste[u.cls]).vida }));
    const fim = rnd();
    const solta = !!foto;
    if (fim < (solta ? 0.75 : 0.85)) { // as soltas perdem mais, para haver capitão
      const feitos = {};
      if (monstros.some((m) => !m.corpo)) feitos.nucleo = n(0, 3);
      if (monstros.some((m) => m.golpes?.includes('salto'))) feitos.saltos = n(0, 2);
      if (monstros.some((m) => m.osso)) feitos.quebrados = n(0, monstros.filter((m) => m.osso).length);
      feitos.aparos = n(0, 3);
      const chamado = tipo === 'chefe' ? (cfg.reforco ?? cfg.golpes.chamar)?.tex : null; // o Golem de Ferro não chama ninguém
      const invocados = tipo === 'chefe' ? (chamado ? n(0, 2) : 0) : undefined;
      sempre('vencer', { herois, feitos, ...(invocados !== undefined && { invocados }) }, () => {
        const lutadores = completos();
        for (const [k, v] of Object.entries(feitos)) for (let i = 0; i < v; i++) P.marcar(k);
        const derrotados = tipo === 'torre' ? [cfg.tex] : tipo === 'chefe' ? [cfg.tex, ...Array(invocados).fill(chamado)] : undefined;
        P.vencer(cfg, { herois: lutadores, derrotados });
        if (sorteia) delete sorteios[regiao];
        if (cfg.capitao && !sorteios[E.regiaoDe(cfg.inimigos)]?.surge) delete sorteios[E.regiaoDe(cfg.inimigos)];
      });
    } else if (solta && fim < 0.81) sempre('fugir', { herois }, () => P.fugir(completos()));
    else if (fim < 0.96) {
      const antes = J().luta, mapa = J().mapa;
      sempre('perder', {}, () => { P.perder(campo); if (sorteia && cfg.elite) delete sorteios[regiao]; });
      if (!solta && tipo !== 'defesa' && rnd() < 0.7) sempre('repetirLuta', { mapa }, () => P.repetirLuta(antes, mapa));
    } else sempre('apagarLuta', {}, () => P.apagarLuta());
  }

  const bolso = (lista) => { const i = n(0, lista.length - 1); return [i, lista[i]]; };
  // os postos: cada ato mira no que há (a obra, a serraria, o caído), senão quase nada seria aceito
  function posto() {
    const regiao = 'floresta', p = P.postoDe(regiao), lugar = um(LUGARES_DOS_POSTOS.floresta), tipo = um(Object.keys(OBRAS).filter((t) => t !== 'pedreira')); // a Pedreira é só das Ruínas: sortear entre as outras mantém o passeio que passa por todos os atos
    const erguer = (t = tipo) => fazer('erguerPosto', { lugar, tipo: t }, () => P.erguerPosto(lugar, t));
    if (!p) { erguer('serraria'); return; }
    const obras = Object.entries(p.obras), onde = (serve) => { const l = obras.filter(([, o]) => serve(o)).map(([k]) => +k); return l.length ? um(l) : null; };
    const no = (ato, serve, f, extra = {}) => { const l = onde(serve); if (l !== null) fazer(ato, { lugar: l, ...extra }, () => f(l)); };
    no('recolherPosto', (o) => o.tipo === 'serraria', (l) => P.recolherPosto(l));
    no('consertarPosto', (o) => o.danificada, (l) => P.consertarPosto(l));
    no('descansarNoPosto', (o) => o.tipo === 'acampamento', (l) => P.descansarNoPosto(l));
    const caido = p.time.findIndex((s) => !s.dePe);
    if (caido >= 0) fazer('chamarSoldado', { regiao, n: caido }, () => P.chamarSoldado(regiao, caido));
    um([
      () => erguer(), () => erguer('serraria'), () => erguer('quartel'), () => erguer('acampamento'),
      () => { if (rnd() < 0.3) no('trocarPosto', (o) => o.tipo !== 'serraria', (l) => P.trocarPosto(l, tipo), { tipo }); },
      () => no('melhorarPosto', () => true, (l) => P.melhorarPosto(l)),
      () => fazer('erguerTorreDoPosto', { regiao }, () => P.erguerTorreDoPosto(regiao)),
      () => { if (ops.filter((o) => o.ato === '_dia').length < 40) passarDia(); },
      () => { const t = um(Object.keys(SOLDADOS)); fazer('contratarSoldado', { regiao, tipo: t }, () => P.contratarSoldado(regiao, t)); },
      () => { if (rnd() < 0.4) fazer('cairSoldados', { regiao }, () => P.cairSoldados(regiao)); },
    ])();
  }
  const atos = [
    posto, posto, posto, posto, posto, posto,
    () => sempre('mover', ...(() => { const mapa = rnd() < 0.2 ? null : [n(0, 3712), n(0, 1440)]; return [{ mapa }, () => { J().mapa = mapa; P.salvar(); }]; })()),
    () => { const ms = n(1000, 9000); sempre('passarNoMapa', { ms }, () => P.passarNoMapa(ms)); },
    () => { const d = um(Object.keys(D.DIFICULDADES)); sempre('mudarDificuldade', { dificuldade: d }, () => P.mudarDificuldade(d)); },
    () => { const marca = um(['intro', 'itemContado', ...P.FINS.map((f) => f.marca)]);
      if (J().etapa >= ({ intro: 0, itemContado: 3 }[marca] ?? P.FINS.find((f) => f.marca === marca)?.etapa)) sempre('contar', { marca }, () => { J()[marca] = true; P.salvar(); }); },
    () => { const num = tudoAberto() ? n(0, 11) : 0, tipo = num ? ['bau-madeira', 'bau-madeira', 'bau-ferro', 'bau-forja', 'bau-madeira', 'bau-madeira', 'bau-ferro', 'bau-forja', 'bau-madeira', 'bau-madeira', 'bau-ferro', 'bau-forja'][num] : 'bau-madeira';
      if (P.turmaCompleta()) fazer('abrirBau', { n: num }, () => P.abrirBau(num, tipo)); },
    () => { const nome = um(Object.keys(F.REVELAM)); if (P.aOuvir(nome)) sempre('ouvir', { nome }, () => P.ouvir(nome)); },
    () => { const cls = um(J().liberados); fazer('alternarNoGrupo', { cls }, () => P.alternarNoGrupo(cls)); },
    () => { if (J().etapa >= D.ETAPA_FLORESTA) fazer('erguerTorre', {}, () => P.erguerTorre()); },
    () => { if (J().torre !== 'nossa') return; if (rnd() < 0.5 && ops.filter((o) => o.ato === '_dia').length < 5) passarDia(); fazer('recolherTorre', {}, () => P.recolherTorre()); },
    () => { if (!aberta('vila')) return; const cidade = um(['vila', 'ruinas']); if (!aberta(cidade) || P.bandosEm(cidade).length) return;
      sempre('quadro', { cidade }, () => P.quadro(cidade));
      const id = um(P.listaDe(cidade).quadro); if (id) fazer('aceitar', { id }, () => P.aceitar(id));
      if (!fazer('receber', { cidade }, () => P.receber(cidade)) && rnd() < 0.05) fazer('desistir', { cidade }, () => P.desistir(cidade)); },
    () => { for (const [cidade, c] of Object.entries(C.CIDADES)) {
      if (!aberta(cidade)) continue;
      if (cidade === 'montanha') fazer('infestar', {}, () => P.infestar());
      for (const quem of [...Object.keys(c.moradores), ...(c.chega ? [c.chega.quem] : [])]) {
        const m = P.missaoCom(quem);
        if (m) sempre('tratar', { quem, id: m.id, tipo: m.tipo }, () => P.tratar(m));
      }
    } },
    () => { const id = um(Object.keys(I.POCAO)); if (loja(['pocoes'])) fazer('comprarPocao', { id }, () => P.comprarPocao(id)); },
    () => { const cidade = um(['vila', 'ruinas']); if (!loja(['banca'], cidade)) return;
      sempre('abrirBanca', { cidade }, () => P.abrirBanca(cidade));
      const itens = J()[cidade === 'vila' ? 'banca' : 'bancaRuinas'].itens; if (!itens.length) return;
      const [i, item] = bolso(itens); fazer('comprarPeca', { cidade, i, id: item.id, r: item.r }, () => P.comprarPeca(item, cidade)); },
    () => { const id = um(I.ARMAS_DE_LOJA), r = rnd() < 0.2 ? 'raro' : undefined;
      if (loja(['armas'], I.ITENS[id].cidade) && J().liberados.includes(I.ITENS[id].de)) fazer('comprarArma', { id, ...(r && { r }) }, () => P.comprarArma(id, r)); },
    () => { const cls = um(J().liberados), cidade = um(['vila', 'ruinas', 'mina']); if (!loja(['pocoes'], cidade)) return;
      const l = P.livrosA(cls, cidade); if (l.length) { const { id } = um(l); fazer('comprarLivro', { id, cidade }, () => P.comprarLivro(id, cidade)); } },
    () => { const cls = um(J().liberados), em = P.magiasEmUso(cls), fora = P.conhecidas(cls).filter((m) => !em.some((x) => x.id === m.id));
      if (em.length && fora.length) { const sai = um(em).id, entra = um(fora).id; fazer('trocarMagia', { cls, sai, entra }, () => P.trocarMagia(cls, sai, entra)); } },
    () => { if (loja(['vela'])) fazer('acenderVela', {}, () => P.acenderVela()); },
    () => { if (!loja(['banca']) || !J().bolsa.length) return; const [i, item] = bolso(J().bolsa); fazer('vender', { i, id: item.id, r: item.r }, () => P.vender(item)); },
    () => { if (!loja(['armas', 'melhorar'])) return; const cls = um(J().liberados), runa = um(Object.keys(R.RUNAS)), pos = n(0, 2);
      const lugar = um(I.LUGARES_EM_USO), cidade = um(['vila', 'ruinas', 'mina']);
      um([() => { if (loja(['armas', 'melhorar'], cidade)) fazer('melhorar', { cls, lugar, cidade }, () => P.melhorar(cls, lugar, cidade)); }, () => fazer('encaixar', { cls, runa }, () => P.encaixar(cls, runa)),
        () => fazer('tirarRuna', { cls, pos }, () => P.tirarRuna(cls, pos)), () => fazer('abrirEncaixe', { cls }, () => P.abrirEncaixe(cls))])(); },
    () => { if (loja(['descanso'])) fazer('descansar', {}, () => P.descansar()); },
    () => { if (loja(['pocoes'], 'vila')) fazer('comprarLugar', {}, () => P.comprarLugar()); },
    () => { if (!J().bolsa.length) return; const [i, item] = bolso(J().bolsa), mao = rnd() < 0.2 ? 'apoio' : undefined;
      const cls = I.ITENS[item.id].de === null ? um(J().liberados) : undefined;
      fazer('equipar', { i, id: item.id, r: item.r, ...(mao && { mao }), ...(cls && { cls }) }, () => P.equipar(item, mao, cls)); },
    () => { const cls = um(D.CLASSES), lugar = um(I.LUGARES_EM_USO); if (J().veste[cls][lugar]) fazer('desequipar', { cls, lugar }, () => P.desequipar(cls, lugar)); },
    () => { const cls = um(J().liberados), id = um(Object.keys(I.POCAO)); fazer('usarPocao', { cls, id }, () => P.usarPocao(cls, id)); },
  ];
  atos.push(...atos.slice(-1), ...atos.slice(-1), ...atos.filter((f) => f.toString().includes('tirarRuna')));


  P.trazer(P.lerArquivo('{"versao":6}'));
  for (const cls of ['mage', 'rogue', 'dwarf']) sempre('liberar', { cls }, () => P.liberar(cls));
  let recomecou = false;
  while (ops.filter((o) => o.ato !== '_dia').length < +quantos) {
    if (!recomecou && ops.length > quantos * 0.85) { // um jogo novo no meio do caminho também é ato
      recomecou = true;
      sempre('comecarNovo', {}, () => P.comecarNovo());
      sorteios = {};
      for (const cls of ['mage', 'rogue', 'dwarf']) sempre('liberar', { cls }, () => P.liberar(cls));
    }
    if (rnd() < 0.3) luta(); else um(atos)();
  }
  process.stdout.write(JSON.stringify({ ops, salvo: P.jogo }));
}
