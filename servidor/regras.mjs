// As regras do jogo no servidor: o próprio jogo/js/progresso.js, num processo Node chamado por atos.py. Uma linha JSON entra, uma sai.
// Não guarda nada entre um pedido e outro: o jogo salvo e o auxiliar da conta vêm no pedido e voltam na resposta, e por isso ele pode cair e subir.
// O pedido diz o que o jogador fez, nunca quanto ganhou: cada ato tem os campos dele, e campo a mais é recusado.
import { createHmac, randomInt } from 'node:crypto';
import { createInterface } from 'node:readline';
import { existsSync, readFileSync, realpathSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

// A pasta do jogo: a do repositório ou, na VPS, a cópia em FORJA_JOGO. A cópia leva estes arquivos e um package.json com {"type": "module"},
// sem o qual o Node 20 não os carrega como módulo. testar_atos.py monta uma cópia assim e confere a lista.
export const ARQUIVOS = ['js/cidades.js', 'js/dados.js', 'js/elites.js', 'js/falas.js', 'js/itens.js', 'js/magias.js', 'js/missoes.js', 'js/postos.js', 'js/progresso.js', 'js/runas.js',
  'js/sorte.js', 'dados/mapa.json'];
const PASTA = resolve(process.env.FORJA_JOGO || fileURLToPath(new URL('../jogo/', import.meta.url)));
const faltam = ARQUIVOS.filter((a) => !existsSync(resolve(PASTA, a)));
if (faltam.length) {
  process.stderr.write(`regras.mjs: a pasta do jogo (FORJA_JOGO) está incompleta ou não existe: ${PASTA}. Faltam: ${faltam.join(', ')}\n`);
  process.exit(1);
}
const JOGO = `${pathToFileURL(PASTA).href}/`;

const guardado = new Map(); // o localStorage do jogo, esvaziado a cada pedido
Object.defineProperty(globalThis, 'localStorage', { configurable: true,
  value: { getItem: (k) => guardado.get(k) ?? null, setItem: (k, v) => guardado.set(k, String(v)), removeItem: (k) => guardado.delete(k) } });
// O relógio é o do pedido: a torre rende pelo dia do servidor.
const DataReal = Date;
let relogio = DataReal.now();
globalThis.Date = class extends DataReal {
  constructor(...a) { if (a.length) super(...a); else super(relogio); }
  static now() { return relogio; }
};

const modulo = (m) => import(`${JOGO}js/${m}.js`);
const P = await modulo('progresso');
const { CLASSES, TURMA, CHEGA_NO_NIVEL, INIMIGOS, ETAPAS, ETAPA_FIM, ETAPA_FLORESTA, ETAPA_RUINAS, ETAPA_MONTANHA, CHEFES, REGIOES, REGIOES_DA_INFESTACAO, EMBOSCADA, DIFICULDADES, GOLPES, MAGIAS, DURAM,
  atributos, nivelDe, forcaDoCapitao } = await modulo('dados');
const { ITENS, POCAO, LUGARES_EM_USO, serveEm } = await modulo('itens');
const { RUNAS } = await modulo('runas');
const { CIDADES, LOJAS, lojaAberta } = await modulo('cidades');
const { LISTA, cidadeDaLista } = await modulo('missoes');
const { REVELAM } = await modulo('falas');
const { LUGARES_DOS_POSTOS, OBRAS, SOLDADOS, DEFESA } = await modulo('postos');
const { trocarSorte } = await modulo('sorte');
const { lutaComElite, regiaoDe } = await modulo('elites');
const mapa = JSON.parse(readFileSync(resolve(PASTA, 'dados/mapa.json'), 'utf8'));
P.gancho.mapa = mapa; // o ponto onde o capitão de emboscada espera sai daqui

// Duração mínima, em segundos, entre abrir a luta e vencê-la, no relógio do servidor. A conta, pelas animações (turnos.js e combate.js):
// 500 ms até a primeira vez + um golpe à distância (430 de quadros + 520 do acerto + 80) + 180 do fim = 1,7 s de jogo, 0,85 s em 2x;
// a emboscada espera 1100 no lugar de 500 = 1,15 s; chefe e torre pedem várias ações. Arredondado para baixo, para não barrar quem joga.
export const DURACAO = { historia: 0.7, solta: 0.7, emboscada: 1, capitao: 0.7, bando: 0.7, chefe: 3, torre: 3, defesa: 3 };
// Teto, por luta, do que só o aparelho conta e serve às missões.
const TETO_FEITOS = { nucleo: 30, aparos: 40, saltos: 10, quebrados: 12 };
const INVOCADOS = 8; // monstros que um chefe chama e que, derrubados, deixam moedas
const MARCAS = { intro: 0, itemContado: ETAPAS.findIndex((e) => e.item), semMapaContado: ETAPAS.findIndex((e) => e.requer === 'mapa5'), ...Object.fromEntries(P.FINS.map((f) => [f.marca, f.etapa])) };

class Recusado extends Error {
  constructor(motivo) { super(motivo); this.motivo = motivo; }
}
const exigir = (certo, motivo = 'regra') => { if (!certo) throw new Recusado(motivo); return certo; };

// ---- o formato de cada ato: só estes campos, com estes valores ----
const inteiro = (min, max) => (v) => Number.isInteger(v) && v >= min && v <= max;
const um = (lista) => (v) => lista.includes(v);
const de = (objeto) => (v) => typeof v === 'string' && Object.hasOwn(objeto, v);
const objeto = (v) => !!v && typeof v === 'object' && !Array.isArray(v);
const talvez = (ok) => (v) => v === undefined || ok(v);
const posicao = (v) => Array.isArray(v) && v.length === 2 && inteiro(0, mapa.largura)(v[0]) && inteiro(0, mapa.altura)(v[1]);
const ponto = (v) => Array.isArray(v) && v.length === 2 && v.every((n) => Number.isFinite(n) && Math.abs(n) <= 10000);
function campos(dados, forma) {
  exigir(objeto(dados) && Object.keys(dados).every((k) => Object.hasOwn(forma, k)) && Object.entries(forma).every(([k, ok]) => ok(dados[k])), 'campos');
  return dados;
}
const classe = um(CLASSES), qualCidade = de(CIDADES), naBolsa = { i: inteiro(0, 999), id: de(ITENS), r: (v) => typeof v === 'string' };

// ---- onde se está: o mesmo que o mapa e as cidades deixam fazer ----
function contem(pontos, x, y) {
  let dentro = false;
  for (let i = 0, j = pontos.length - 1; i < pontos.length; j = i++) {
    const [a, b] = pontos[i], [c, d] = pontos[j];
    if ((b > y) !== (d > y) && x < ((c - a) * (y - b)) / (d - b) + a) dentro = !dentro;
  }
  return dentro;
}
const aberta = (r) => !!r && r.aberta && (!r.etapa || (P.jogo.etapa >= r.etapa && !(P.jogo.torre === 'de-pe' && r.etapa >= ETAPA_RUINAS)));
// Onde estavam, até a 0.14.0, os baús que mudaram de região na 0.15.0: o jogo antigo ainda aberto, ou com a fila de quem jogou sem internet, os abre dali,
// e um ato recusado derruba a fila inteira. Dá para tirar quando ninguém mais usar a 0.14.0.
const BAUS_ANTES = { 1: [812, 1310], 3: [1116, 1255], 5: [682, 655], 6: [341, 600], 9: [464, 125], 11: [152, 350] };
const regiaoEm = (x, y) => mapa.regioes.find((r) => aberta(r) && contem(r.terra, x, y));
const cidadeAberta = (c) => P.turmaCompleta() && aberta(mapa.regioes.find((r) => r.id === c));
// Há uma loja destes tipos ao alcance? Com a cidade tomada, só o descanso atende.
function loja(tipos, cidade = null) {
  exigir(Object.entries(LOJAS).some(([quem, l]) => tipos.includes(l.tipo) && (!cidade || l.cidade === cidade) && cidadeAberta(l.cidade)
    && lojaAberta(quem, P.jogo.brasas) && (l.tipo === 'descanso' || !P.bandosEm(l.cidade).length)), 'lugar');
}
const listaAberta = (cidade) => exigir(Object.values(LOJAS).some((l) => l.cidade === cidade && l.missoes) && cidadeAberta(cidade) && !P.bandosEm(cidade).length, 'lugar');
const doBolso = (lista, { i, id, r }) => { const item = lista[i]; exigir(item && item.id === id && item.r === r, 'item'); return item; };
const chaveDaBanca = (c) => (c === 'vila' ? 'banca' : `banca${c[0].toUpperCase()}${c.slice(1)}`);

const LUGARES = Object.values(LUGARES_DOS_POSTOS).flat(), noLugar = { lugar: um(LUGARES) }, naRegiao = { regiao: de(LUGARES_DOS_POSTOS) };

// As casas das torres na defesa: até duas, diferentes, das marcadas na tabela.
// As casas de antes das torres grandes: o ato que esperava na fila do aparelho ainda passa, e fotografarLuta fica só com as marcadas.
const CASAS_ANTIGAS = [[3, 0], [3, 6], [1, 5]];
const casasMarcadas = (v) => Array.isArray(v) && v.length <= 2
  && v.every((c) => Array.isArray(c) && c.length === 2 && [...DEFESA.torres, ...CASAS_ANTIGAS].some((m) => m[0] === c[0] && m[1] === c[1])) && new Set(v.map(String)).size === v.length;

// O que havia, até a 0.15.0, nas três regiões que ganharam monstros próprios na 0.16.0. O jogo novo manda `novos` no pedido; sem a marca é o jogo
// antigo ainda aberto, ou a fila de quem jogou sem internet: os grupos saem com os esqueletos de antes, e a emboscada de lá aceita os dois.
// Dá para tirar quando ninguém mais usar a 0.15.0.
const ESQUELETO = 'skeleton-warrior', GUARDA = 'temple-guard';
const GRUPOS_ANTES = {
  20: [ESQUELETO, GUARDA], 21: [GUARDA, GUARDA], 22: [ESQUELETO, GUARDA, ESQUELETO], 23: [ESQUELETO, ESQUELETO, GUARDA], 24: [GUARDA, ESQUELETO],
  25: [GUARDA, ESQUELETO, GUARDA], 26: [ESQUELETO, GUARDA], 27: [GUARDA, GUARDA], 28: [ESQUELETO, GUARDA, ESQUELETO],
};
const REGIOES_NOVAS = ['montanha', 'arcana', 'vulcao'];
const grupoDoMapa = (n, novos) => (!novos && Object.hasOwn(GRUPOS_ANTES, n) ? [...GRUPOS_ANTES[n]] : mapa.slimes[n].grupo);
const daEmboscada = (regiao, novos) => REGIOES[!novos && REGIOES_NOVAS.includes(regiao) ? EMBOSCADA.regiao.ruinas : EMBOSCADA.regiao[regiao] ?? 0].monstros;
// O jogo antigo não conhece os monstros novos: a luta que o novo abriu não se entrega a ele, que quebraria a tela.
const conheceALuta = (f, ref) => !!ref.novos || !f.luta?.inimigos?.some((t) => REGIOES.slice(REGIOES_DA_INFESTACAO).some((r) => r.monstros.includes(t)));

// ---- lutas: o aparelho diz qual é, o servidor monta com as tabelas do jogo ----
const FORMA_DA_LUTA = {
  historia: { etapa: talvez(inteiro(0, 99)) }, torre: {}, solta: { n: inteiro(0, 99), feridos: talvez(um([true])), novos: talvez(um([true])) }, defesa: { ...naRegiao, torres: talvez(casasMarcadas) },
  capitao: { n: talvez(inteiro(0, 99)), id: talvez(inteiro(1, 1e9)) }, // um dos dois: o do grupo do mapa ou o de emboscada
  emboscada: { regiao: talvez((v) => typeof v === 'string'), monstros: talvez((v) => Array.isArray(v) && v.length <= 8), novos: talvez(um([true])) },
  bando: { cidade: qualCidade, n: inteiro(0, 99), onde: talvez(ponto) },
};
function referencia(ref) {
  exigir(objeto(ref) && de(FORMA_DA_LUTA)(ref.tipo), 'campos');
  campos(ref, { tipo: () => true, ...FORMA_DA_LUTA[ref.tipo] });
  return ref;
}
// O que identifica a luta, para conferir o sorteio do elite e a retomada.
const chaveDaLuta = (r) => JSON.stringify([r.tipo, r.n ?? null, r.cidade ?? null, r.regiao ?? null, r.monstros ?? null]);
const mesmaLuta = (f, r) => !!f && (f.tipo === r.tipo || (f.tipo === 'chefe' && r.tipo === 'historia')) && (f.n ?? null) === (r.n ?? null) && (f.id ?? null) === (r.id ?? null) && (f.cidade ?? null) === (r.cidade ?? null);

// O jogo antigo lê como 0 a etapa que não conhece (depois da 24): sem isto ele ganharia a luta da Montanha vencendo a primeira do jogo, ou
// apagaria tudo num Novo jogo. Da Montanha em diante, o aparelho diz em que etapa está, e tem de ser a do servidor.
const conheceAEtapa = (etapa) => exigir(P.jogo.etapa < ETAPA_MONTANHA || etapa === P.jogo.etapa, 'etapa');

function montar(ref) {
  const j = P.jogo;
  exigir(P.turmaCompleta(), 'etapa');
  if (ref.tipo === 'historia') {
    exigir(j.etapa < ETAPA_FIM && !(j.torre === 'de-pe' && j.etapa >= ETAPA_RUINAS) && !P.faltaMissao(), 'etapa');
    return { tipo: ETAPAS[j.etapa].chefe ? 'chefe' : 'historia', etapa: j.etapa, foto: null };
  }
  if (ref.tipo === 'torre') {
    exigir(j.etapa >= ETAPA_FLORESTA && ['de-pe', 'aberta'].includes(j.torre), 'etapa');
    return { tipo: 'torre', foto: null, torre: true };
  }
  if (ref.tipo === 'defesa') { // a luta sai do ataque guardado no salvo: o aparelho só diz a região
    return { tipo: 'defesa', regiao: ref.regiao, casas: ref.torres, luta: exigir(P.lutaDaDefesa(ref.regiao), 'etapa') };
  }
  if (ref.tipo === 'bando') {
    exigir(cidadeAberta(ref.cidade) && P.bandosEm(ref.cidade).some((b) => b.i === ref.n), 'monstro');
    const { grupo } = CIDADES[ref.cidade].bandos[ref.n], bando = { cidade: ref.cidade, n: ref.n };
    return { tipo: 'bando', n: ref.n, cidade: ref.cidade, luta: { ...P.lutaDaqui(grupo, ref.cidade), bando }, foto: { n: ref.n, cidade: ref.cidade, onde: ref.onde } };
  }
  if (ref.tipo === 'capitao') {
    exigir((ref.n === undefined) !== (ref.id === undefined), 'campos');
    const c = exigir(P.capitaoDe(ref), 'monstro'), em = c.n === undefined ? c.em : exigir(mapa.slimes[c.n], 'monstro').em;
    const luta = P.lutaDoCapitao(c, c.regiao ?? exigir(regiaoEm(...em), 'etapa').id);
    return { tipo: 'capitao', n: ref.n, id: ref.id, luta, foto: { ...(c.n !== undefined && { n: c.n }), capitao: luta.capitao } };
  }
  if (ref.tipo === 'solta') {
    exigir(!P.capitaoDe({ n: ref.n }), 'monstro'); // com o capitão ali, o grupo normal não está
    const s = exigir(mapa.slimes[ref.n], 'monstro'), r = exigir(regiaoEm(...s.em), 'etapa');
    if (ref.feridos) exigir(P.esquadraoDe(r.id).length, 'etapa'); // só na região com soldado de pé e o Quartel valendo
    return { tipo: 'solta', n: ref.n, luta: P.lutaDaqui([...grupoDoMapa(ref.n, ref.novos)], r.id, ref.feridos), foto: { n: ref.n } };
  }
  const r = exigir(mapa.regioes.find((x) => x.id === ref.regiao && aberta(x)), 'etapa');
  exigir(j.etapa || Object.keys(j.abates).length, 'etapa');
  const monstros = daEmboscada(r.id, ref.novos), max = EMBOSCADA.max - (P.mediaEmCampo() < EMBOSCADA.cheio);
  exigir(Array.isArray(ref.monstros) && ref.monstros.length >= EMBOSCADA.min && ref.monstros.length <= max && ref.monstros.every(um(monstros)), 'monstro');
  return { tipo: 'emboscada', luta: { ...P.lutaDaqui([...ref.monstros], r.id), emboscada: true }, foto: { emboscada: true, daRegiao: r.id } };
}
const solto = (f) => ['solta', 'emboscada', 'capitao', 'bando'].includes(f.tipo);
const tabela = (f) => (f.luta ? f.luta : f.tipo === 'torre' ? CHEFES['torre-arco'] : f.tipo === 'chefe' ? ETAPAS[f.etapa].chefe : ETAPAS[f.etapa].luta);
const monstrosDe = (f) => tabela(f).inimigos ?? [tabela(f).tex];
const emLuta = (aux) => exigir(P.jogo.luta && aux.luta, 'sem_luta');

// Como os heróis terminaram a luta: os que entraram nela, sem passar do máximo que tinham.
function herois(lista, f) {
  exigir(Array.isArray(lista) && lista.length === f.campo.length, 'herois');
  const conhecidas = new Set(f.campo.flatMap((c) => P.conhecidas(c).map((m) => m.id)));
  return f.campo.map((cls) => {
    const u = exigir(lista.find((x) => x?.cls === cls), 'herois'), max = f.max[cls];
    campos(u, { cls: classe, vivo: (v) => typeof v === 'boolean', vida: inteiro(0, max.vida), mp: inteiro(0, max.mp), efeitos: talvez(objeto) });
    exigir(!u.vivo || u.vida > 0, 'vida');
    const efeitos = u.efeitos ?? {};
    for (const [id, turnos] of Object.entries(efeitos)) {
      exigir(de(MAGIAS)(id) && inteiro(1, MAGIAS[id].turnos ?? 0)(turnos), 'efeito');
      exigir(!DURAM.includes(id) || conhecidas.has(id) || P.jogo.efeitos[cls]?.[id] >= turnos, 'efeito');
    }
    return { cls, vivo: u.vivo, vida: u.vida, mp: u.mp, max: max.vida, efeitos };
  });
}
function contarFeitos(feitos, f) {
  if (feitos === undefined) return;
  campos(feitos, Object.fromEntries(Object.entries(TETO_FEITOS).map(([k, teto]) => [k, talvez(inteiro(0, teto))])));
  const monstros = monstrosDe(f).map((t) => INIMIGOS[t]), invoca = tabela(f).golpes?.chamar ? INVOCADOS : 0;
  exigir(!feitos.nucleo || monstros.some((m) => !m.corpo), 'feitos');
  exigir(!feitos.saltos || monstros.some((m) => m.golpes?.includes('salto')), 'feitos');
  exigir(!feitos.quebrados || feitos.quebrados <= monstros.filter((m) => m.osso).length + invoca, 'feitos');
  for (const [que, n] of Object.entries(feitos)) for (let k = 0; k < n; k++) P.marcar(que);
}

// O sorteio do elite do jogo (e o do visitante da Infestação), guardando os números que escolhem, para aplicar a mesma sorte a outra luta.
function sortearDe(base, chave) {
  const { elite, mistura } = P.sorteio, vistos = [], misturas = [];
  P.sorteio.elite = () => vistos[vistos.push(elite()) - 1];
  P.sorteio.mistura = () => misturas[misturas.push(mistura()) - 1];
  try {
    const luta = P.talvezElite(base);
    return { chave, surge: !!luta.elite, qual: vistos[1] ?? 0, mistura: misturas };
  } finally {
    Object.assign(P.sorteio, { elite, mistura });
  }
}
// A luta com a sorte guardada, refeita sobre a de agora: a Infestação pode ter começado ou acabado desde o sorteio.
function lutaDoSorteio(base, g) {
  let k = 0;
  g.mistura ??= [];
  return P.misturar(g.surge ? lutaComElite(base, () => g.qual) : base, () => (g.mistura[k++] ??= P.sorteio.mistura()));
}

// Nenhuma luta acaba antes do mínimo dela, contado desde que abriu e somado entre as lutas do mesmo lote.
function demorou(aux, ctx, minimo) {
  ctx.lutado += minimo;
  exigir(ctx.agora - aux.luta.aberta_em >= minimo && ctx.lutado <= ctx.agora - (aux.vencida_em ?? 0), 'rapido');
}

// ---- os atos, em lista fixa: `(dados, aux, ctx) => resultado` ----
function ferreiro(cls) {
  loja(['armas', 'melhorar']);
  exigir(P.jogo.liberados.includes(cls), 'heroi');
}
export const ATOS = {
  talvezElite(d, aux) {
    const ref = referencia(campos(d, { luta: objeto }).luta);
    exigir(['solta', 'emboscada'].includes(ref.tipo), 'campos');
    if (P.jogo.luta) { exigir(mesmaLuta(aux.luta, ref) && conheceALuta(aux.luta, ref), 'sem_luta'); return aux.luta.luta; } // recomeço de luta fica como estava
    const base = montar(ref).luta, regiao = regiaoDe(base.inimigos), chave = chaveDaLuta(ref);
    // Um sorteio por região, que vale até uma vitória solta nela: chamar de novo, trocar de luta, fugir, perder ou largar não sorteia outro.
    const guardado = ((aux.sorteios ??= {})[regiao] ??= sortearDe(base, chave));
    guardado.chave = chave; // outra luta da região: a mesma sorte, nos monstros dela
    return lutaDoSorteio(base, guardado);
  },
  fotografarLuta(d, aux, ctx) {
    const ref = referencia(campos(d, { luta: objeto }).luta);
    if (ref.tipo === 'historia') conheceAEtapa(ref.etapa);
    let f;
    if (P.jogo.luta) { // jogo fechado no meio: a mesma luta, com o elite que já tinha
      exigir(mesmaLuta(aux.luta, ref), 'sem_luta');
      f = aux.luta;
    } else {
      f = montar(ref);
      if (f.tipo === 'solta' || f.tipo === 'emboscada') {
        f.sorteio = regiaoDe(f.luta.inimigos); // a da luta sem o visitante, que é a do sorteio
        const guardado = aux.sorteios?.[f.sorteio];
        exigir(guardado?.chave === chaveDaLuta(ref), 'sem_sorteio');
        f.luta = lutaDoSorteio(f.luta, guardado);
      }
    }
    const defesa = f.tipo === 'defesa' ? f.regiao : null;
    const solta = f.luta && !defesa ? { ...f.foto, grupo: [...f.luta.inimigos], ...(f.luta.regiao && { regiao: f.luta.regiao }),
      ...(f.luta.piso && { piso: f.luta.piso }), ...(f.luta.mais && { mais: f.luta.mais }), ...(f.luta.visita && { visita: f.luta.visita }),
      ...(f.luta.feridos && { feridos: true }) } : null;
    if (solta && solta.onde === undefined) delete solta.onde;
    P.fotografarLuta(solta, f.torre, defesa, f.casas);
    const campo = P.emCampo({ historia: !solta && !defesa, chefe: f.tipo === 'chefe' || f.tipo === 'torre' });
    const max = Object.fromEntries(campo.map((c) => { const { vida, mp } = atributos(c, P.nivelDoHeroi(c), P.jogo.veste[c]); return [c, { vida, mp }]; }));
    Object.assign(aux, { luta: { ...f, campo, max, aberta_em: ctx.agora, levado: 0, devolvido: 0 }, derrota: null });
    return { campo };
  },
  retomarLuta(d, aux) {
    campos(d, { etapa: talvez(inteiro(0, 99)) });
    if (aux.luta?.tipo === 'historia' || aux.luta?.tipo === 'chefe') conheceAEtapa(d.etapa);
    exigir(P.retomarLuta());
    P.reporMemoria({ ...P.lerMemoria(), feitos: {} }); // a luta recomeça: o que foi feito nela também
    if (aux.luta) Object.assign(aux.luta, { levado: 0, devolvido: 0 });
  },
  apagarLuta(d, aux, ctx) {
    campos(d, {});
    if (aux.luta?.tipo === 'defesa') ctx.defesa = aux.luta.regiao; // largar a defesa é perdê-la
    P.apagarLuta();
    aux.luta = null;
  },
  gastarVela(d, aux) {
    campos(d, {});
    emLuta(aux);
    exigir(monstrosDe(aux.luta).some((t) => INIMIGOS[t].osso) && P.gastarVela());
  },
  gastarPocao(d, aux) {
    campos(d, { id: de(POCAO) });
    emLuta(aux);
    exigir(P.gastarPocao(d.id));
  },
  furtar(d, aux) {
    campos(d, {});
    emLuta(aux);
    const f = aux.luta, ladroes = monstrosDe(f).filter((t) => INIMIGOS[t].golpes?.includes('roubo')).length;
    exigir(f.levado - f.devolvido < ladroes * GOLPES.roubo.moedas, 'monstro');
    const n = P.furtar(GOLPES.roubo.moedas);
    f.levado += n;
    return n;
  },
  recuperar(d, aux) {
    emLuta(aux);
    campos(d, { n: inteiro(1, aux.luta.levado - aux.luta.devolvido) }); // só volta o que foi levado nesta luta
    P.recuperar(d.n);
    aux.luta.devolvido += d.n;
  },
  vencer(d, aux, ctx) {
    emLuta(aux);
    const f = aux.luta, cfg = tabela(f), chefe = f.tipo === 'chefe';
    const invoca = chefe ? (cfg.reforco ? cfg.reforco.quantos ?? cfg.reforco.em.length : cfg.golpes.chamar ? INVOCADOS : 0) : 0;
    campos(d, { herois: Array.isArray, feitos: talvez(objeto), ...(chefe && { invocados: talvez(inteiro(0, invoca)) }) });
    demorou(aux, ctx, DURACAO[f.tipo] * forcaDoCapitao(f.luta ?? {})); // contra capitão, o tempo mínimo cresce com a força
    if (f.etapa !== undefined) exigir(P.jogo.etapa === f.etapa, 'etapa');
    if (f.tipo === 'torre') exigir(['de-pe', 'aberta'].includes(P.jogo.torre), 'etapa');
    if (f.tipo === 'defesa') { exigir(P.postoDe(f.regiao)?.ataque, 'etapa'); ctx.defesa = f.regiao; }
    const fim = herois(d.herois, f);
    contarFeitos(d.feitos, f);
    // no chefe as moedas não vêm da luta: ele e os que chamou (tatico.js)
    const derrotados = f.tipo === 'torre' ? [cfg.tex] : chefe ? [cfg.tex, ...Array(d.invocados ?? 0).fill((cfg.reforco ?? cfg.golpes.chamar)?.tex)] : undefined;
    const ganho = P.vencer(cfg, { herois: fim, derrotados });
    if (f.tipo === 'solta' || f.tipo === 'emboscada') delete aux.sorteios?.[f.sorteio ?? regiaoDe(f.luta.inimigos)]; // a próxima luta da região sorteia de novo
    if (f.tipo === 'capitao') { // também conta como vitória; o elite já sorteado e ainda não enfrentado fica
      const regiao = regiaoDe(f.luta.inimigos);
      if (!aux.sorteios?.[regiao]?.surge) delete aux.sorteios?.[regiao];
      ctx.capitao = chaveDoCapitao(f.luta.capitao);
    }
    aux.luta = null;
    return ganho;
  },
  perder(d, aux, ctx) {
    campos(d, {});
    emLuta(aux);
    if (aux.luta.tipo === 'defesa') ctx.defesa = aux.luta.regiao;
    // perder fortalece o capitão, e ele paga mais: a derrota na luta solta custa o mesmo tempo mínimo da vitória
    if (['solta', 'emboscada', 'capitao'].includes(aux.luta.tipo)) demorou(aux, ctx, DURACAO[aux.luta.tipo]);
    // só a luta da história se repete ("Tentar de novo"), com a vida e o MP que o servidor viu antes dela; a defesa perdida não
    aux.derrota = solto(aux.luta) || aux.luta.tipo === 'defesa' ? null : { vida: { ...P.jogo.luta.vida }, mp: { ...P.jogo.luta.mp } };
    // o elite sorteado que venceu virou capitão: o sorteio se gastou, senão o mesmo renderia vários, cada um com a pedra certa
    if (aux.luta.sorteio !== undefined && aux.luta.luta.elite) delete aux.sorteios?.[aux.luta.sorteio];
    P.perder(aux.luta.campo);
    aux.luta = null;
  },
  repetirLuta(d, aux) {
    campos(d, { mapa: (v) => v === null || posicao(v) });
    exigir(aux.derrota, 'sem_luta');
    P.repetirLuta(aux.derrota, d.mapa);
    aux.derrota = null;
  },
  fugir(d, aux) {
    campos(d, { herois: Array.isArray });
    emLuta(aux);
    exigir(solto(aux.luta));
    P.fugir(herois(d.herois, aux.luta));
    aux.luta = null;
  },
  passarNoMapa(d) { campos(d, { ms: inteiro(1, 60000) }); return P.passarNoMapa(d.ms); },
  mover(d) { campos(d, { mapa: (v) => v === null || posicao(v) }); P.jogo.mapa = d.mapa && [...d.mapa]; P.salvar(); },
  contar(d) {
    campos(d, { marca: de(MARCAS) });
    exigir(P.jogo.etapa >= MARCAS[d.marca], 'etapa');
    P.jogo[d.marca] = true;
    P.salvar();
  },
  abrirBau(d) {
    campos(d, { n: inteiro(0, mapa.baus.length - 1) });
    const b = mapa.baus[d.n];
    exigir(P.turmaCompleta() && (regiaoEm(...b.em) || (BAUS_ANTES[d.n] && regiaoEm(...BAUS_ANTES[d.n]))), 'lugar');
    return exigir(P.abrirBau(d.n, b.tipo));
  },
  ouvir(d) { campos(d, { nome: de(REVELAM) }); exigir(P.aOuvir(d.nome)); P.ouvir(d.nome); },
  liberar(d) {
    campos(d, { cls: um(TURMA) }); // quem chega depois entra por missão, em `tratar`
    exigir(!P.jogo.liberados.includes(d.cls));
    return P.liberar(d.cls);
  },
  alternarNoGrupo(d) { campos(d, { cls: classe }); exigir(P.alternarNoGrupo(d.cls)); },
  infestar(d) { campos(d, {}); exigir(cidadeAberta('montanha') && P.infestar()); },
  erguerTorre(d) { campos(d, {}); exigir(P.jogo.etapa >= ETAPA_FLORESTA && P.erguerTorre()); },
  recolherTorre(d) { campos(d, {}); return exigir(P.recolherTorre()); },
  quadro(d) { campos(d, { cidade: qualCidade }); listaAberta(d.cidade); return P.quadro(d.cidade); },
  aceitar(d) { campos(d, { id: de(LISTA) }); listaAberta(cidadeDaLista(d.id)); exigir(P.aceitar(d.id)); },
  desistir(d) { campos(d, { cidade: qualCidade }); listaAberta(d.cidade); exigir(P.desistir(d.cidade)); },
  receber(d) { campos(d, { cidade: qualCidade }); listaAberta(d.cidade); exigir(P.receber(d.cidade)); return P.listaDe(d.cidade).quadro; },
  tratar(d) {
    campos(d, { quem: (v) => typeof v === 'string', id: (v) => typeof v === 'string', tipo: um(['pede', 'passo', 'entrega']) });
    const cidade = Object.keys(CIDADES).find((c) => Object.hasOwn(CIDADES[c].moradores, d.quem) || CIDADES[c].chega?.quem === d.quem);
    exigir(cidade && cidadeAberta(cidade), 'lugar');
    const m = P.missaoCom(d.quem); // o que este morador tem a tratar agora: nada além disso se entrega
    exigir(m && m.id === d.id && m.tipo === d.tipo);
    return P.tratar(m);
  },
  comprarPocao(d) { campos(d, { id: de(POCAO) }); loja(['pocoes']); exigir(P.comprarPocao(d.id)); },
  abrirBanca(d) { campos(d, { cidade: qualCidade }); loja(['banca'], d.cidade); return P.abrirBanca(d.cidade); },
  comprarPeca(d) {
    campos(d, { cidade: qualCidade, ...naBolsa });
    loja(['banca'], d.cidade);
    exigir(P.comprarPeca(doBolso(P.jogo[chaveDaBanca(d.cidade)].itens, d), d.cidade));
  },
  comprarArma(d) {
    campos(d, { id: de(ITENS), r: talvez(um(['comum', 'raro'])) });
    const arma = ITENS[d.id];
    exigir(arma.deLoja);
    loja(['armas'], arma.cidade);
    exigir(P.jogo.liberados.includes(arma.de) && P.comprarArma(d.id, d.r));
  },
  comprarLivro(d) {
    campos(d, { id: de(MAGIAS), cidade: qualCidade });
    loja(['pocoes'], d.cidade);
    exigir(P.comprarLivro(d.id, d.cidade));
  },
  trocarMagia(d) { campos(d, { cls: classe, sai: de(MAGIAS), entra: de(MAGIAS) }); exigir(P.trocarMagia(d.cls, d.sai, d.entra)); },
  acenderVela(d) { campos(d, {}); loja(['vela']); exigir(P.acenderVela()); },
  vender(d) { campos(d, naBolsa); loja(['banca']); exigir(P.vender(doBolso(P.jogo.bolsa, d))); },
  melhorar(d) { // sem `lugar` e `cidade`, é o jogo de antes: a arma, na forja da vila
    campos(d, { cls: classe, lugar: talvez(um(LUGARES_EM_USO)), cidade: talvez(qualCidade) });
    loja(['armas', 'melhorar'], d.cidade ?? 'vila');
    exigir(P.jogo.liberados.includes(d.cls), 'heroi');
    exigir(P.melhorar(d.cls, d.lugar, d.cidade));
  },
  encaixar(d) { campos(d, { cls: classe, runa: de(RUNAS) }); ferreiro(d.cls); exigir(P.encaixar(d.cls, d.runa)); },
  tirarRuna(d) { campos(d, { cls: classe, pos: inteiro(0, 2) }); ferreiro(d.cls); exigir(P.tirarRuna(d.cls, d.pos)); },
  abrirEncaixe(d) { campos(d, { cls: classe }); ferreiro(d.cls); exigir(P.abrirEncaixe(d.cls)); },
  descansar(d) { campos(d, {}); loja(['descanso']); exigir(P.descansar()); },
  // Postos: o pedido diz a obra e o lugar; preço, vaga, dia e o que se ganha são das regras.
  erguerPosto(d) { campos(d, { ...noLugar, tipo: de(OBRAS) }); exigir(P.erguerPosto(d.lugar, d.tipo)); },
  trocarPosto(d) { campos(d, { ...noLugar, tipo: de(OBRAS) }); exigir(P.trocarPosto(d.lugar, d.tipo)); },
  melhorarPosto(d) { campos(d, noLugar); exigir(P.melhorarPosto(d.lugar)); },
  erguerTorreDoPosto(d) { campos(d, naRegiao); exigir(P.erguerTorreDoPosto(d.regiao)); },
  consertarPosto(d) { campos(d, noLugar); exigir(P.consertarPosto(d.lugar)); },
  recolherPosto(d) { campos(d, noLugar); return exigir(P.recolherPosto(d.lugar)); },
  descansarNoPosto(d) { campos(d, noLugar); exigir(P.descansarNoPosto(d.lugar)); },
  contratarSoldado(d) { campos(d, { ...naRegiao, tipo: de(SOLDADOS) }); exigir(P.contratarSoldado(d.regiao, d.tipo)); },
  cairSoldados(d) { campos(d, naRegiao); exigir(P.cairSoldados(d.regiao)); },
  chamarSoldado(d) { campos(d, { ...naRegiao, n: inteiro(0, 3) }); exigir(P.chamarSoldado(d.regiao, d.n)); },
  comprarLugar(d) { campos(d, {}); loja(['pocoes'], 'vila'); exigir(P.comprarLugar()); }, // quem vende é a maga
  equipar(d) {
    campos(d, { ...naBolsa, mao: talvez(um(['apoio'])), cls: talvez(classe) });
    const item = doBolso(P.jogo.bolsa, d);
    // só dizem quem veste o item sem dono e o do Guerreiro indo para o Paladino; nos outros o campo não é aceito
    const { de } = ITENS[item.id];
    if (de === null) exigir(P.jogo.liberados.includes(d.cls), 'heroi');
    else if (d.cls !== undefined) { exigir(d.cls !== de && serveEm(item.id, d.cls), 'campos'); exigir(P.jogo.liberados.includes(d.cls), 'heroi'); }
    exigir(P.equipar(item, d.mao, d.cls));
  },
  desequipar(d) { campos(d, { cls: classe, lugar: um(LUGARES_EM_USO) }); exigir(P.desequipar(d.cls, d.lugar)); },
  usarPocao(d) { campos(d, { cls: classe, id: de(POCAO) }); exigir(P.jogo.liberados.includes(d.cls) && P.usarPocao(d.cls, d.id)); },
  mudarDificuldade(d) { campos(d, { dificuldade: de(DIFICULDADES) }); P.mudarDificuldade(d.dificuldade); },
  comecarNovo(d, aux) {
    campos(d, { etapa: talvez(inteiro(0, 99)) });
    if (P.jogo.etapa > ETAPA_MONTANHA) conheceAEtapa(d.etapa); // na 24 o antigo ainda lê certo
    P.comecarNovo();
    Object.assign(aux, { luta: null, sorteios: {}, derrota: null, importado: null });
  },
};
// As funções de progresso.js que não são ato: só leem, ou o servidor as usa por dentro. Função nova entra numa das duas listas (testar_atos.py).
export const SO_LEITURA = ['lerSalvo', 'lerArquivo', 'trazer', 'salvar', 'quandoVestir', 'continuar', 'forcaDosMonstros', 'fimPendente', 'lugarAtual', 'aOuvir',
  'nivelDoHeroi', 'degrauDe', 'conhecidas', 'espacosDoHeroi', 'magiasEmUso', 'livrosA', 'cabeNaBolsa', 'nivelDoGrupo', 'mediaEmCampo', 'turmaCompleta', 'emCampo', 'condicao', 'efeitosDe', 'bandosEm', 'marcar', 'previsao', 'podeEquipar', 'diferenca',
  'podeTirar', 'feridos', 'cansado', 'proximoLugar', 'capitaoDe', 'lutaDoCapitao', 'hoje', 'rendeTorre', 'emboscar', 'podeInfestar', 'lutaDaqui', 'misturar', 'listaDe', 'missaoCom', 'entregue', 'faltaMissao', 'repeteDe', 'emCurso', 'rende', 'lerMemoria', 'reporMemoria',
  'postoDe', 'estoque', 'precoDeChamar', 'precoDeConsertar', 'lugarLivre', 'obraAtiva', 'esquadraoDe', 'rendePosto', 'podeDescansarNoPosto', 'lutaDaDefesa'];
// Com uma luta aberta, só o que é dela: comprar no meio e retomar a foto devolveria as moedas.
const NA_LUTA = ['talvezElite', 'fotografarLuta', 'retomarLuta', 'apagarLuta', 'gastarVela', 'gastarPocao', 'furtar', 'recuperar', 'vencer', 'perder', 'fugir',
  'mover', 'mudarDificuldade', 'comecarNovo'];
// O que veio começado do aparelho (missão com progresso, a torre por recolher) rende no jogo, mas não no ranking: ninguém conferiu.
const chaveDoCapitao = (c) => (c.n !== undefined ? `n${c.n}` : `i${c.id}`);
function pendenteDeFora() {
  const andou = (p) => Object.keys(p ?? {}).length > 0;
  return { pessoas: Object.entries(P.jogo.missoes.pessoas).filter(([, s]) => !s.feita && andou(s.p)).map(([id]) => id),
    listas: Object.keys(CIDADES).filter((c) => (c === 'vila' || P.jogo.missoes[c]) && andou(P.listaDe(c).ativa?.p)), torre: P.jogo.torre === 'nossa', capitaes: P.jogo.capitaes.map(chaveDoCapitao),
    defesas: Object.keys(LUGARES_DOS_POSTOS).filter((r) => P.postoDe(r)?.ataque) };
}
// Este ato, já feito, encerra algo que veio do aparelho? Uma vez só: a marca sai.
function eraDeFora(ato, dados, aux, ctx) {
  const f = aux.importado;
  if (!f) return false;
  const tirar = (lista, x) => { const i = lista.indexOf(x); if (i >= 0) lista.splice(i, 1); return i >= 0; };
  if (ato === 'tratar' && dados.tipo === 'entrega') return tirar(f.pessoas, dados.id);
  if (ato === 'receber' || ato === 'desistir') return tirar(f.listas, dados.cidade);
  if (ato === 'vencer' && ctx.capitao) return tirar(f.capitaes ?? [], ctx.capitao);
  if (['vencer', 'perder', 'apagarLuta'].includes(ato) && ctx.defesa) return tirar(f.defesas ?? [], ctx.defesa); // o ataque trazido se gasta, vencido ou não
  if (ato === 'recolherTorre' && f.torre) { f.torre = false; return true; }
  return false;
}
const PREMIO = ['vencer', 'receber', 'tratar', 'recolherTorre']; // os que dão experiência

// ---- um pedido ----
const somaXp = (quem = CLASSES) => quem.reduce((n, c) => n + P.jogo.xp[c], 0);
// Quem conta para o ranking neste ato: o herói que ainda vai chegar traz o nível do grupo pronto, e isso ninguém ganhou jogando.
const pontuam = () => CLASSES.filter((c) => !CHEGA_NO_NIVEL.includes(c) || P.jogo.liberados.includes(c));
function resumo() {
  const heroi = CLASSES.reduce((a, b) => (P.jogo.xp[b] > P.jogo.xp[a] ? b : a));
  const { brasas, moedas, etapa } = P.jogo;
  return { xp: somaXp(), nivel: nivelDe(P.jogo.xp[heroi]), heroi, brasas, moedas, etapa };
}
// O jogo salvo passa sempre pela conferência do jogo, que também converte o de versão antiga. Sem salvo, é um jogo novo.
function carregar(salvo) {
  const d = exigir(P.lerArquivo(JSON.stringify(salvo ?? { versao: 6 })), 'salvo');
  guardado.clear();
  P.trazer(d);
}

// O acaso de cada operação sai da semente secreta da conta e do número dela: se a gravação falha ou o processo cai depois de sortear,
// repetir dá o mesmo resultado. `fixo`: o teste manda no acaso.
let fixo = false;
function fluxo(semente, n) {
  let k = 0;
  return () => parseInt(createHmac('sha256', semente).update(`${n}:${k++}`).digest('hex').slice(0, 12), 16) / 2 ** 48;
}

export function responder({ agora, salvo = null, aux = null, ops = [], importar = null, semente = null }) {
  relogio = agora * 1000;
  if (importar) { // o progresso do aparelho: o que sobra da conferência do jogo, sem luta em aberto
    try { carregar(importar); } catch (e) { if (e instanceof Recusado) return { recusado: 0, motivo: e.motivo }; throw e; }
    if (P.jogo.luta) { P.retomarLuta(); P.apagarLuta(false); }
    for (const c of CLASSES) P.jogo.xp[c] = Math.min(10 ** 7, P.jogo.xp[c]);
    P.salvar();
    return { salvo: P.jogo, aux: { importado: pendenteDeFora() }, resumo: resumo() };
  }
  try { carregar(salvo); } catch (e) { if (e instanceof Recusado) return { recusado: 0, motivo: e.motivo }; throw e; }
  const conta = { ...aux }, ctx = { agora, lutado: 0 };
  P.reporMemoria(conta.memoria);
  const resultados = [];
  for (const [i, { ato, dados, n }] of ops.entries()) {
    if (semente && !fixo) trocarSorte(fluxo(semente, n));
    try {
      exigir(Object.hasOwn(ATOS, ato), 'ato');
      exigir(!P.jogo.luta || NA_LUTA.includes(ato), 'em_luta');
      const quem = pontuam(), antes = somaXp(quem), resultado = ATOS[ato](dados, conta, ctx) ?? null, deFora = eraDeFora(ato, dados, conta, ctx);
      delete ctx.capitao;
      delete ctx.defesa;
      // a cópia é do momento deste ato: um ato seguinte ainda pode mexer no mesmo objeto
      resultados.push({ resultado: structuredClone(resultado), ganhou: PREMIO.includes(ato) && !deFora ? Math.max(0, somaXp(quem) - antes) : 0 });
    } catch (e) {
      if (!(e instanceof Recusado)) throw e;
      return { recusado: i, motivo: e.motivo };
    }
  }
  if (ctx.lutado) conta.vencida_em = agora;
  conta.memoria = P.lerMemoria();
  return { salvo: P.jogo, aux: conta, resultados, resumo: resumo() };
}

export function servir(deTeste = null) {
  fixo = !!deTeste;
  trocarSorte(deTeste ?? (() => randomInt(0, 2 ** 48 - 1) / 2 ** 48));
  createInterface({ input: process.stdin, crlfDelay: Infinity }).on('line', (linha) => {
    let saida;
    try { saida = responder(JSON.parse(linha)); } catch (e) { saida = { erro: e?.constructor?.name ?? 'Error' }; } // sem a mensagem: poderia levar dado do jogador para o log
    process.stdout.write(`${JSON.stringify(saida)}\n`);
  });
}

// chamado direto (e não importado por um teste)
if (process.argv[1] && existsSync(process.argv[1]) && realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url))) servir();
