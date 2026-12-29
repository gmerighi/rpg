// Progresso salvo no próprio navegador (localStorage). O que for lido é conferido campo a campo:
// um registro estragado vira jogo novo em vez de quebrar a tela.
import { CLASSES, INIMIGOS, DIFICULDADES, ETAPAS, ETAPA_FLORESTA, ETAPA_RUINAS, ETAPA_TEMPLO, ETAPA_MINA, ETAPA_ORCS, ETAPA_POS_MINA, ETAPA_POS_MONTANHA, ETAPA_FIM, VIDA_CAIDO, VIDA_DERROTA, atributos, reveladas, mestres, rendimento, nivelDe, nivelDoLugar, ACOMPANHA, pisoDaRegiao, NO_CAMPO, LUGARES_EXTRAS, TORRE_NOSSA, TURMA, CHEGAM_DEPOIS, CHEGA_NO_NIVEL, XP_NIVEL, MAGIAS, DURAM, TURNO_NO_MAPA, EMBOSCADA, REGIOES, REGIOES_DA_INFESTACAO, INFESTACAO, maisDaInfestacao, lutaSolta, fatorDoChefe, CAPITAO, forcaDoCapitao, MAPA, TORRE_NO_MAPA, IDS_DAS_REGIOES } from './dados.js';
import { ITENS, ARMA_INICIAL, LUGARES_EM_USO, POCAO, BAU, DROP, PRECO, BANCA, itemValido, cabeEm, aoVestir, fixo, sortearItem, sortearPocao, sortearBau, maxDe,
  sortearBanca, quemUsa, melhoravel, tetoDaRaridade, tetoDoFerreiro, precoDeMelhorar, precoDaArma } from './itens.js';
import { doHeroi, comDegrau, melhora, precoDoLivro, espacosDe, CIDADES_DO_LIVRO, MAX_DEGRAU, MAX_ESPACOS } from './magias.js';
import { REVELAM } from './falas.js';
import { MISSOES, LISTA, NO_QUADRO, cumprida, somar, progressoValido, feitoDe, totalDe, cidadeDaLista } from './missoes.js';
import { CIDADES, LOJAS } from './cidades.js';
import { RUNAS, PRECO_TIRAR, encaixesDe, precoDoEncaixe, runasValidas } from './runas.js';
import { regiaoDe, conferirContagem, sortearElite, contarVitoria, lutaComElite, quedaDaPedra, baseDe } from './elites.js';
import { sorte } from './sorte.js';
import { POSTOS, LUGARES_DOS_POSTOS, OBRAS, RECURSO_MAX, SOLDADOS, CHAMAR, ATAQUE, CONSERTO, regiaoDoPosto } from './postos.js';

// As antigas só são lidas: uma versão velha aberta sem internet não grava por cima do progresso novo. A 6 é a da 0.16.0, que lê como
// começo de jogo qualquer etapa depois da 24.
const CHAVE = 'a-ultima-forja-7', ANTIGAS = ['a-ultima-forja-6', 'a-ultima-forja-5', 'a-ultima-forja-4', 'a-ultima-forja-3', 'a-ultima-forja'];
const ALARGOU = 1.45; // quanto o mapa cresceu na largura depois da 0.7.0
const MAX_BOLSA = 300;
const FOLGA = 8; // na leitura, o que a conversão ou o conserto manda para a bolsa cheia não se perde
const BANCAS = { vila: 'banca', ruinas: 'bancaRuinas', mina: 'bancaMina', montanha: 'bancaMontanha', arcana: 'bancaArcana' }; // onde fica salva a banca de cada cidade
const comum = (id) => ({ id, r: 'comum' });
// ---- conta (js/conta.js) ----
// Com a conta aberta o jogo salvo é outro (o deste aparelho sem conta fica como estava), cada ato sem sorteio é avisado a quem o manda
// ao servidor, e nada se sorteia aqui. É um objeto, e não funções soltas: para o servidor, toda função exportada daqui é um ato ou só lê.
const CHAVE_CONTA = 'a-ultima-forja-conta';
let sobra = null; // o jogo da conta que não coube no aparelho: enquanto a página viver, é ele que vale, e não o antigo do armazenamento
export const gancho = {
  conta: false, ato: null,
  mapa: null, // dados/mapa.json: quem carrega o jogo (ou o servidor) põe aqui
  doAparelho() { const era = gancho.conta; gancho.conta = false; const d = lerSalvo(); gancho.conta = era; return d; },
  largar() { sobra = null; try { localStorage.removeItem(CHAVE_CONTA); } catch { /* sem armazenamento */ } },
  // o que as cenas mudam sem passar por uma função do jogo
  mover(pos) {
    const mudou = String(jogo.mapa) !== String(pos);
    jogo.mapa = pos;
    salvar();
    if (mudou) feito('mover', { mapa: pos });
  },
  contar(marca) { jogo[marca] = true; salvar(); feito('contar', { marca }); },
};
const feito = (ato, dados = {}) => { if (gancho.conta) gancho.ato?.(ato, dados); };
// O fim de cada fase: a etapa em que se chega, a conversa (falas.js), a marca salva de que já foi contada e o lugar onde se conta.
export const FINS = [
  { etapa: ETAPA_FLORESTA, chave: 'fim', marca: 'fimContado', lugar: 'fim' },
  { etapa: ETAPA_RUINAS, chave: 'f2-fim', marca: 'fim2Contado', lugar: ETAPA_RUINAS - 1 },
  { etapa: ETAPA_TEMPLO, chave: 'f3-fim', marca: 'fim3Contado', lugar: ETAPA_TEMPLO - 1 },
  { etapa: ETAPA_MINA, chave: 'f4-fim', marca: 'fim4Contado', lugar: ETAPA_MINA - 1 },
  { etapa: ETAPA_ORCS, chave: 'f5-fim', marca: 'fim5Contado', lugar: ETAPA_ORCS - 1 },
  { etapa: ETAPA_POS_MINA, chave: 'f6-fim', marca: 'fim6Contado', lugar: ETAPA_POS_MINA - 1 },
  { etapa: ETAPA_POS_MONTANHA, chave: 'f7-fim', marca: 'fim7Contado', lugar: ETAPA_POS_MONTANHA - 1 },
];
const novo = () => ({
  versao: 6, dificuldade: 'padrao', intro: false,
  liberados: ['warrior'], // quem já entrou na história
  grupo: ['warrior'], // quem está em campo, de 1 a NO_CAMPO; o resto espera na taverna
  vagas: 0, // lugares a mais comprados, só contra chefe (LUGARES_EXTRAS)
  xp: Object.fromEntries(CLASSES.map((c) => [c, 0])), // a experiência de cada herói, { classe: número }
  vida: {}, mp: {}, // como cada herói saiu da última luta, { classe: número }; sem registro = cheio
  efeitos: {}, // magias que ainda valem depois da luta, { classe: { magia: turnos que faltam } }
  // `livros`: o degrau da cidade do livro de cada magia; `uso`: as escolhidas; `minimo`: espaços de quem já usava mais que os do nível
  magias: {}, // { classe: { livros: { id: degrau }, uso: [ids], minimo } }
  moedas: 0,
  brasas: 0, // brasas já recuperadas: com uma, a forja da vila acende
  ouvidas: [], // conversas que revelam a história já ouvidas: nomes em REVELAM (falas.js)
  banca: { itens: [], resta: 0 }, // peças à venda no mercado e quantas vitórias faltam para renovar (0 = renova ao abrir)
  bancaRuinas: { itens: [], resta: 0 }, // a do Pedreiro
  bancaMina: { itens: [], resta: 0 }, // a do Capataz
  bancaMontanha: { itens: [], resta: 0 }, // a do Sineiro
  bancaArcana: { itens: [], resta: 0 }, // a do Padeiro
  vela: false, // a vela da Coveira está acesa: vale na próxima luta contra esqueletos
  // `quadro`: as da taverna que estão à mostra; `ativa`: a aceita, { id, p }; `pessoas`: as dos moradores, { id: { p, feita } }. `p`: o progresso (missoes.js)
  // a lista de outra cidade fica em `missoes[cidade]`, { quadro, ativa }, desde a primeira vez que se abre (listaDe)
  missoes: { quadro: [], ativa: null, pessoas: {} },
  etapa: 0, // a próxima luta, em ETAPAS (dados.js); ETAPA_FIM = a história contada até aqui acabou
  torre: 'de-pe', // a torre da ponte: 'de-pe' fecha as Ruínas; 'aberta' = de pé, mas quem já tinha passado segue; 'caida'; 'nossa' = reconstruída
  guarda: 0, // o dia (hoje()) em que se recolheu pela última vez o que a nossa torre rende
  veste: Object.fromEntries(CLASSES.map((c) => [c, { arma: comum(ARMA_INICIAL[c]), ...(c === 'rogue' && { apoio: comum('adaga-gasta') }) }])), // o que cada herói usa: { lugar: item }
  bolsa: [comum('varinha-galho')], // itens guardados, do mais novo para o mais antigo; o que está vestido não fica aqui
  pocoes: Object.fromEntries(Object.keys(POCAO).map((k) => [k, 0])),
  runas: Object.fromEntries(Object.keys(RUNAS).map((k) => [k, 0])), // pedras na mochila; as encaixadas ficam no item (`runas`, `abertos`)
  elites: conferirContagem(), // vitórias por região desde o último elite
  abates: {}, // quantos de cada monstro já foram derrotados, { tipo: n }
  baus: [], // baús do mapa já abertos (posição na lista de mapa.json)
  bandos: {}, // os bandos já vencidos em cada cidade tomada, { cidade: [posição em CIDADES.bandos] }
  itemContado: false, fimContado: false, fim2Contado: false, fim3Contado: false, fim4Contado: false, fim5Contado: false, fim6Contado: false,
  mapa: null, // onde o grupo parou no mapa-múndi, [x, y]
  mapaLargo: true, // a posição já é a do mapa de 3712 px; até a 0.7.0 ele tinha 2560 (ALARGOU)
  capitaes: [], // grupos que venceram o time: { n, grupo, v, visita? } (do mapa) ou { id, em, grupo, v, visita? } (de emboscada)
  infesta: '', // a Infestação: '' não começou, 'ligada', 'vencida' (teve e acabou) ou 'acabada' (passou da Mina sem ela)
});

// Até a 0.2.0 o registro era uma lista de armas e a escolhida de cada herói: viram itens comuns.
function daVersao1(d) {
  const tem = Object.values(ARMA_INICIAL).concat(Array.isArray(d.itens) ? d.itens : []);
  const armas = Object.keys(ITENS).filter((i) => ITENS[i].lugar === 'arma' && tem.includes(i));
  const veste = {}, usadas = [];
  for (const c of CLASSES) {
    const a = d.armas?.[c], id = armas.includes(a) && ITENS[a].de === c ? a : ARMA_INICIAL[c];
    veste[c] = { arma: comum(id) };
    if (ITENS[id].de === c) usadas.push(id); // a espada inicial do Paladino não gasta a do Guerreiro
  }
  return { ...d, versao: 2, veste, bolsa: armas.filter((a) => !usadas.includes(a)).map(comum) };
}

// Até a 0.4.2 cada luta começava do zero e não havia moedas.
const daVersao2 = (d) => ({ ...d, versao: 3, vida: {}, mp: {}, moedas: 0 });

// Até a 0.5.0 não havia segunda mão: o Ladino ganha a adaga gasta vestida, e o Mago a varinha de galho na bolsa.
const daVersao3 = (d) => ({
  ...d, versao: 4, veste: { ...d.veste, rogue: { ...d.veste?.rogue, apoio: comum('adaga-gasta') } },
  bolsa: [...(Array.isArray(d.bolsa) ? d.bolsa.slice(0, MAX_BOLSA) : []), comum('varinha-galho')],
});

// Até a 0.9.0 a experiência era uma só, do grupo: cada herói começa com ela.
const daVersao4 = (d) => ({ ...d, versao: 5, xp: Object.fromEntries(CLASSES.filter((c) => !CHEGAM_DEPOIS.includes(c)).map((c) => [c, d.xp])) });

// Até a 0.13.0 não havia livros nem espaços de magia; quem usava mais magias que os espaços do nível as mantém (`conferir`).
const daVersao5 = (d) => ({ ...d, versao: 6, magias: {} });
const MIN_ESPACOS = 3; // o menor `minimo` que faz diferença: com 2 espaços todos já começam

// Os livros e a escolha de um herói, campo a campo: só magia dele, com o nível dela.
function conferirMagias(d, cls, nivel) {
  const livros = {};
  for (const m of doHeroi(cls)) {
    const g = d?.livros?.[m.id];
    // a que vem com o nível já é o degrau 0: só o livro que a melhora fica anotado
    if (Number.isInteger(g) && g >= 0 && g <= MAX_DEGRAU && nivel >= m.nivel && (m.livro || (g > 0 && melhora(m)))) livros[m.id] = g;
  }
  const dele = doHeroi(cls).filter((m) => nivel >= m.nivel && (!m.livro || Object.hasOwn(livros, m.id))).map((m) => m.id);
  const uso = Array.isArray(d?.uso) ? [...new Set(d.uso.filter((id) => dele.includes(id)))].slice(0, MAX_ESPACOS) : [];
  const minimo = Number.isInteger(d?.minimo) && d.minimo >= MIN_ESPACOS && d.minimo <= MAX_ESPACOS ? d.minimo : 0;
  return uso.length || minimo || Object.keys(livros).length ? { livros, uso, ...(minimo && { minimo }) } : null;
}

function conferirMissoes(d) {
  const lista = (x, cidade) => {
    const q = { quadro: [], ativa: null };
    if (Array.isArray(x?.quadro)) q.quadro = [...new Set(x.quadro.filter((id) => typeof id === 'string' && Object.hasOwn(LISTA, id) && cidadeDaLista(id) === cidade))].slice(0, NO_QUADRO);
    if (q.quadro.includes(x?.ativa?.id)) q.ativa = { id: x.ativa.id, p: progressoValido(LISTA[x.ativa.id], x.ativa.p) };
    return q;
  };
  const m = { ...lista(d, 'vila'), pessoas: {} };
  for (const c of Object.keys(CIDADES)) if (c !== 'vila' && d?.[c] && typeof d[c] === 'object') m[c] = lista(d[c], c);
  for (const [id, x] of Object.entries(MISSOES)) {
    const s = d?.pessoas?.[id];
    if (s && typeof s === 'object') m.pessoas[id] = { p: progressoValido(x, s.p), feita: s.feita === true };
  }
  return m;
}

// ---- capitães (dados.js): a conferência fica antes de `jogo`, que lê o salvo assim que o módulo abre ----
// Só monstro comum de região, ou o elite dele: chefe nunca é capitão.
const podeSerCapitao = (t) => typeof t === 'string' && REGIOES.some((r) => r.monstros.includes(baseDe(t)));
const mesmoCapitao = (c, q) => (q.n !== undefined ? c.n === q.n : c.n === undefined && c.id === q.id);
const daEmboscada = (id) => IDS_DAS_REGIOES.includes(id);
const BUSCA = 700; // px: até onde se procura chão livre para o capitão de emboscada
const marcaDe = (c) => ({ v: c.v, ...(c.n === undefined ? { id: c.id } : { n: c.n }) });
const visitaValida = (v, grupo) => Number.isInteger(v?.i) && v.i >= 0 && v.i < grupo.length && REGIOES.some((r) => r.monstros.includes(v.era));
// O salvo é dado de fora: o que não fecha some, sem erro.
function conferirCapitaes(lista) {
  const certos = [];
  for (const c of Array.isArray(lista) ? lista.slice(0, 200) : []) {
    const daVez = c?.n === undefined, grupo = c?.grupo;
    if (!Number.isInteger(c?.v) || c.v < 1 || c.v > CAPITAO.vitorias) continue;
    if (!Array.isArray(grupo) || !grupo.length || grupo.length > (daVez ? EMBOSCADA.max : 3) || !grupo.every(podeSerCapitao) || grupo.filter((t) => INIMIGOS[t].elite).length > 1) continue;
    if (daVez ? !(Number.isInteger(c.id) && c.id > 0 && c.id < 1e9) : !(Number.isInteger(c.n) && c.n >= 0 && c.n < 100)) continue;
    if (daVez && !(Array.isArray(c.em) && c.em.length === 2 && c.em.every(Number.isFinite) && c.em[0] >= 0 && c.em[0] <= MAPA.largura && c.em[1] >= 0 && c.em[1] <= MAPA.altura)) continue;
    if (certos.some((x) => mesmoCapitao(x, c))) continue;
    certos.push({ ...(daVez ? { id: c.id, em: [...c.em] } : { n: c.n }), grupo: [...grupo], v: c.v, ...(visitaValida(c.visita, grupo) && { visita: { i: c.visita.i, era: c.visita.era } }),
      ...(daVez && daEmboscada(c.regiao) && { regiao: c.regiao }) });
  }
  const sobram = certos.filter((c) => c.n === undefined).slice(0, -CAPITAO.emboscadas);
  return certos.filter((c) => !sobram.includes(c));
}
// ---- postos (postos.js): como os capitães, a conferência fica antes de `jogo` ----
// Vencido na história. No último lugar de uma fase, só depois da conversa de fim dela, que se conta ali.
const vencido = (estado, lugar) => estado.etapa >= POSTOS[regiaoDoPosto(lugar)].etapa && estado.etapa > lugar
  && !FINS.some((f) => f.lugar === lugar && f.etapa === estado.etapa && !estado[f.marca]);
const entre = (v, min, max, senao = min) => (Number.isInteger(v) ? Math.max(min, Math.min(max, v)) : senao);
const nivelDaObra = (o) => OBRAS[o.tipo].niveis[o.nivel - 1];
function obraNova(tipo) {
  return { tipo, nivel: 1, ...(OBRAS[tipo].dias && { desde: hoje(), junto: 0 }), ...(tipo === 'acampamento' && { lutas: 0 }) };
}
function conferirObra(o, regiao) {
  if (!o || typeof o.tipo !== 'string' || !Object.hasOwn(POSTOS[regiao].precos, o.tipo)) return null;
  const obra = obraNova(o.tipo);
  if (o.nivel === 2) obra.nivel = 2;
  if (OBRAS[o.tipo].dias) {
    obra.desde = entre(o.desde, 1, hoje(), hoje()); // com o relógio atrasado, conta a partir de agora
    obra.junto = entre(o.junto, 0, OBRAS[o.tipo].dias * nivelDaObra(obra).porDia);
  }
  if (o.tipo === 'acampamento') obra.lutas = entre(o.lutas, 0, nivelDaObra(obra).lutas);
  if (o.danificada === true) obra.danificada = true;
  return obra;
}
// `estado`: o jogo já conferido. Só as regiões e os lugares da tabela são lidos; sem obra, a região não existe.
function conferirPostos(d, estado) {
  const certos = {};
  let haAtaque = false; // um de cada vez no mapa todo: de um salvo com dois, fica o primeiro
  for (const [regiao, { lugares, recurso, defesa }] of Object.entries(POSTOS)) {
    const x = d?.[regiao], obras = {}, tipos = new Set();
    for (const lugar of lugares) {
      const obra = vencido(estado, lugar) ? conferirObra(x?.obras?.[lugar], regiao) : null;
      if (obra && !tipos.has(obra.tipo)) { obras[lugar] = obra; tipos.add(obra.tipo); }
    }
    if (!tipos.size) continue;
    const quartel = Object.values(obras).find((o) => o.tipo === 'quartel');
    const time = (quartel && Array.isArray(x.time) ? x.time.slice(0, nivelDaObra(quartel).vagas) : [])
      .filter((s) => typeof s?.tipo === 'string' && Object.hasOwn(SOLDADOS, s.tipo))
      .map((s) => (s.dePe === false ? { tipo: s.tipo, dePe: false, lutas: entre(s.lutas, 0, CHAMAR.lutas - 1) } : { tipo: s.tipo, dePe: true }));
    const a = x.ataque, atacada = !haAtaque && !!a && Number.isInteger(a.lugar) && Object.hasOwn(obras, a.lugar) && defesa.elites.includes(a.elite);
    haAtaque ||= atacada;
    const grande = atacada && a.grande === true && !!defesa.grande; // a marca só vale onde há ataque grande
    certos[regiao] = { [recurso]: entre(x[recurso], 0, RECURSO_MAX), torres: entre(x.torres, 0, POSTOS[regiao].torre.max), obras, time,
      lutas: atacada ? 0 : entre(x.lutas, 0, ATAQUE.lutas - 1), ataque: atacada ? { lugar: a.lugar, elite: a.elite, ...(grande && { grande }) } : null };
  }
  return Object.keys(certos).length ? certos : null;
}
function conferir(d) {
  if (!d || typeof d !== 'object') return null;
  const antiga = d.versao < 5; // de antes da torre
  const semLivros = d.versao < 6;
  if (d.versao === 1) d = daVersao1(d);
  if (d.versao === 2) d = daVersao2(d);
  if (d.versao === 3) d = daVersao3(d);
  if (d.versao === 4) d = daVersao4(d);
  if (d.versao === 5) d = daVersao5(d);
  if (d.versao !== 6) return null;
  const p = novo();
  for (const k of Object.keys(RUNAS)) if (Number.isInteger(d.runas?.[k]) && d.runas[k] > 0) p.runas[k] = Math.min(99, d.runas[k]);
  p.elites = conferirContagem(d.elites);
  const limpo = (i) => {
    const { id, r, m } = i, item = melhoravel(id) && Number.isInteger(m) && m >= 1 && m <= tetoDaRaridade(r) ? { id, r, m } : { id, r };
    const { runas, abertos, sobram } = runasValidas(i);
    if (runas.length) item.runas = runas;
    if (abertos) item.abertos = abertos;
    for (const k of sobram) p.runas[k] = Math.min(99, p.runas[k] + 1); // o que não coube volta para a mochila
    return item;
  };
  p.intro = d.intro === true;
  if (Object.hasOwn(DIFICULDADES, d.dificuldade)) p.dificuldade = d.dificuldade;
  // registro sem `liberados` (até a 0.9.0): são os do grupo
  const entrou = Array.isArray(d.liberados) ? d.liberados : Array.isArray(d.grupo) ? d.grupo : [];
  // o Necromante só entra depois da 3ª brasa e o Paladino, depois da 4ª
  const cedo = (c) => { const minimo = { necromancer: 3, paladin: 4 }[c]; return !!minimo && !(Number.isInteger(d.brasas) && d.brasas >= minimo && d.brasas <= 6); };
  p.liberados = CLASSES.filter((c) => c === 'warrior' || (entrou.includes(c) && !cedo(c)));
  const emCampoSalvo = p.liberados.filter((c) => Array.isArray(d.grupo) && d.grupo.includes(c)).slice(0, NO_CAMPO);
  if (emCampoSalvo.length) p.grupo = emCampoSalvo;
  if (Number.isInteger(d.vagas) && d.vagas >= 0 && d.vagas <= LUGARES_EXTRAS.length) p.vagas = d.vagas;
  for (const c of CLASSES) if (Number.isInteger(d.xp?.[c]) && d.xp[c] >= 0) p.xp[c] = d.xp[c];
  for (const c of CLASSES) {
    const nivel = nivelDe(p.xp[c]), lidas = conferirMagias(d.magias?.[c], c, nivel);
    if (lidas) p.magias[c] = lidas;
    const usava = doHeroi(c).filter((m) => !m.livro && nivel >= m.nivel).length; // o que ele já levava para a luta
    if (semLivros && usava > espacosDe(nivel)) p.magias[c] = { livros: {}, uso: [], minimo: usava };
  }
  if (Number.isInteger(d.moedas) && d.moedas >= 0) p.moedas = Math.min(999999, d.moedas);
  if (Number.isInteger(d.brasas) && d.brasas >= 0 && d.brasas <= 6) p.brasas = d.brasas;
  if (Array.isArray(d.ouvidas)) p.ouvidas = Object.keys(REVELAM).filter((k) => d.ouvidas.includes(k));
  for (const b of Object.values(BANCAS)) {
    if (Array.isArray(d[b]?.itens)) p[b].itens = d[b].itens.filter((i) => itemValido(i) && PRECO.peca[i.r]).slice(0, BANCA.comum + BANCA.raro).map(({ id, r }) => ({ id, r }));
    if (Number.isInteger(d[b]?.resta) && d[b].resta >= 0 && d[b].resta <= BANCA.vitorias) p[b].resta = d[b].resta;
  }
  p.vela = d.vela === true;
  p.missoes = conferirMissoes(d.missoes);
  if (Array.isArray(d.bolsa)) p.bolsa = d.bolsa.filter(itemValido).slice(0, MAX_BOLSA + FOLGA).map(limpo);
  for (const c of CLASSES) {
    for (const l of LUGARES_EM_USO) {
      const i = d.veste?.[c]?.[l];
      if (!itemValido(i)) continue;
      if (cabeEm(i.id, c, l)) p.veste[c][l] = limpo(i);
      else if (l === 'arma' || l === 'apoio') p.bolsa.push(limpo(i)); // mão errada: vai para a bolsa, sem perder
    }
    const { arma, apoio } = p.veste[c];
    if (apoio && ITENS[arma.id].duas) { delete p.veste[c].apoio; p.bolsa.push(apoio); } // arma de duas mãos não deixa mão livre
  }
  for (const c of CLASSES) {
    const at = atributos(c, nivelDe(p.xp[c]), p.veste[c]), vida = d.vida?.[c], mp = d.mp?.[c];
    if (Number.isInteger(vida) && vida > 0) p.vida[c] = Math.min(at.vida, vida);
    if (Number.isInteger(mp) && mp >= 0) p.mp[c] = Math.min(at.mp, mp);
    for (const id of DURAM) {
      const n = d.efeitos?.[c]?.[id];
      if (Number.isInteger(n) && n > 0 && n <= MAGIAS[id].turnos) (p.efeitos[c] ??= {})[id] = n;
    }
  }
  if (Number.isInteger(d.etapa) && d.etapa >= 0 && d.etapa <= ETAPA_FIM) p.etapa = d.etapa;
  if (antiga && p.etapa >= ETAPA_RUINAS) p.torre = 'aberta'; // já estava nas Ruínas: a passagem fica aberta
  else if (['aberta', 'caida', 'nossa'].includes(d.torre)) p.torre = d.torre;
  if (p.torre === 'nossa') p.guarda = Number.isInteger(d.guarda) && d.guarda > 0 ? Math.min(hoje(), d.guarda) : hoje(); // com o relógio atrasado, conta a partir de agora
  for (const k of Object.keys(POCAO)) if (Number.isInteger(d.pocoes?.[k]) && d.pocoes[k] > 0) p.pocoes[k] = Math.min(maxDe(k), d.pocoes[k]);
  for (const k of Object.keys(INIMIGOS)) if (Number.isInteger(d.abates?.[k]) && d.abates[k] > 0) p.abates[k] = Math.min(9999, d.abates[k]);
  if (Array.isArray(d.baus)) p.baus = [...new Set(d.baus.filter((n) => Number.isInteger(n) && n >= 0 && n < 100))];
  for (const [cidade, { bandos }] of Object.entries(CIDADES)) {
    const lidos = d.bandos?.[cidade];
    if (bandos && Array.isArray(lidos)) p.bandos[cidade] = bandos.map((b, i) => i).filter((i) => lidos.includes(i));
  }
  p.itemContado = d.itemContado === true;
  p.semMapaContado = d.semMapaContado === true;
  for (const { marca } of FINS) p[marca] = d[marca] === true;
  if (Array.isArray(d.mapa) && d.mapa.length === 2 && d.mapa.every(Number.isFinite)) p.mapa = d.mapaLargo === true ? d.mapa : [Math.round(d.mapa[0] * ALARGOU), d.mapa[1]];
  if (p.etapa >= ETAPA_POS_MINA) p.infesta = d.infesta === 'vencida' ? 'vencida' : 'acabada';
  else if (d.infesta === 'ligada' && p.etapa >= ETAPA_MINA) p.infesta = 'ligada';
  p.capitaes = conferirCapitaes(d.capitaes);
  const postos = conferirPostos(d.postos, p);
  if (postos) p.postos = postos;
  const luta = conferirLuta(d.luta, p);
  if (luta) p.luta = luta;
  return p;
}

export function lerSalvo() {
  try {
    if (gancho.conta && sobra) return conferir(JSON.parse(sobra));
    for (const k of gancho.conta ? [CHAVE_CONTA] : [CHAVE, ...ANTIGAS]) {
      const d = conferir(JSON.parse(localStorage.getItem(k)));
      if (d) return d;
    }
    return null;
  } catch { return null; }
}
export let jogo = lerSalvo() ?? novo();
// Um progresso que vem de fora (conta.js e o servidor): passa pela mesma conferência do jogo salvo.
export function lerArquivo(texto) {
  try { return conferir(JSON.parse(texto)); } catch { return null; }
}
export function trazer(d) { jogo = d; salvar(); mudouRoupa(); }
export function salvar() {
  // navegação privada ou armazenamento cheio: o jogo segue, só não guarda
  const texto = JSON.stringify(jogo);
  try {
    localStorage.setItem(gancho.conta ? CHAVE_CONTA : CHAVE, texto);
    if (gancho.conta) sobra = null;
  } catch { if (gancho.conta) sobra = texto; }
}
// Quem desenha os heróis (vestido.js) se inscreve aqui para saber que a roupa mudou: de um herói, ou de todos (sem argumento).
let mudouRoupa = () => {};
export function quandoVestir(f) { mudouRoupa = f; }
// `etapa`: a que se larga, para o servidor saber que quem pediu a conhecia (o jogo antigo lê como 0 o que não conhece)
export function comecarNovo() { const { etapa } = jogo; jogo = { ...novo(), dificuldade: jogo.dificuldade }; salvar(); mudouRoupa(); feito('comecarNovo', { etapa }); }
// No título: vale para o jogo salvo, na hora, e para o próximo jogo novo.
export function mudarDificuldade(d) {
  const salvo = lerSalvo();
  if (salvo) { jogo = salvo; mudouRoupa(); }
  jogo.dificuldade = d;
  if (jogo.luta && !jogo.luta.solta && !jogo.luta.torre && !jogo.luta.defesa) { // a luta guardada com o chefe da Mina recomeça com o nível da dificuldade nova
    delete jogo.luta.mais;
    const mais = maisDoChefe();
    if (mais) jogo.luta.mais = mais;
  }
  if (salvo) salvar();
  feito('mudarDificuldade', { dificuldade: d });
}
export const forcaDosMonstros = () => DIFICULDADES[jogo.dificuldade];
export function continuar() { jogo = lerSalvo() ?? novo(); mudouRoupa(); }

// A conversa de fim de fase que ainda falta (a chave em FINS), e o lugar onde a história está ('fim' = a vila ao amanhecer).
const faseAcabou = () => FINS.find((f) => jogo.etapa === f.etapa && !jogo[f.marca]);
export const fimPendente = () => faseAcabou()?.chave ?? null;
export const lugarAtual = () => faseAcabou()?.lugar ?? Math.min(jogo.etapa, ETAPA_FIM - 1);

// Conversa que revela a história: ainda falta ouvir?
export const aOuvir = (nome) => jogo.brasas > 0 && Object.hasOwn(REVELAM, nome) && !jogo.ouvidas.includes(nome)
  && (nome !== 'sineiro' || jogo.brasas >= 4)
  && (nome !== 'hospedeira' || (jogo.brasas >= 4 && jogo.liberados.includes('paladin'))) // o pão no beliche é o dele
  && (nome !== 'coveira3' || (jogo.brasas >= 3 && jogo.ouvidas.includes('coveira2')));
export function ouvir(nome) {
  if (!aOuvir(nome)) return;
  jogo.ouvidas.push(nome);
  salvar();
  feito('ouvir', { nome });
}

// Moedas levadas na luta saem na hora e ficam salvas; `recuperar` devolve. Fechar o jogo no meio volta às da foto (retomarLuta), sem criar nem dobrar.
export function furtar(max) {
  const n = Math.min(max, jogo.moedas);
  jogo.moedas -= n;
  if (n) { salvar(); feito('furtar'); }
  return n;
}
export function recuperar(n) { jogo.moedas = Math.min(999999, jogo.moedas + n); salvar(); if (n) feito('recuperar', { n }); }

// ---- níveis ----
export const nivelDoHeroi = (cls) => nivelDe(jogo.xp[cls]);
// Todas na ordem da tabela e já com a força do livro: as que vieram com o nível e as dos livros.
export const degrauDe = (id) => jogo.magias[MAGIAS[id].cls]?.livros[id] ?? 0;
export const conhecidas = (cls) => doHeroi(cls).filter((m) => nivelDoHeroi(cls) >= m.nivel && (!m.livro || jogo.magias[cls]?.livros[m.id] >= 0))
  .map((m) => comDegrau(m, degrauDe(m.id)));
export const espacosDoHeroi = (cls) => Math.max(espacosDe(nivelDoHeroi(cls)), jogo.magias[cls]?.minimo ?? 0);
// As que o herói leva para a luta: as escolhidas; sobrando espaço, as que vêm com o nível e depois as dos livros.
export function magiasEmUso(cls) {
  const todas = conhecidas(cls), uso = jogo.magias[cls]?.uso ?? [], resto = todas.filter((m) => !uso.includes(m.id));
  const levam = [...todas.filter((m) => uso.includes(m.id)), ...resto.filter((m) => !m.livro), ...resto.filter((m) => m.livro)].slice(0, espacosDoHeroi(cls));
  return todas.filter((m) => levam.includes(m));
}
// Os livros que a cidade tem para o herói: [{ id, degrau, preco, nivelMinimo, pode }]. Só o que passa do degrau que ele já tem.
export function livrosA(cls, cidade) {
  const degrau = CIDADES_DO_LIVRO.indexOf(cidade);
  if (degrau < 0) return [];
  return doHeroi(cls).filter((m) => degrau > (jogo.magias[cls]?.livros[m.id] ?? (m.livro ? -1 : 0)) && (m.livro || melhora(m))).map((m) => {
    const preco = precoDoLivro(m.id, degrau);
    return { id: m.id, degrau, preco, nivelMinimo: m.nivel, pode: jogo.liberados.includes(cls) && nivelDoHeroi(cls) >= m.nivel && jogo.moedas >= preco };
  });
}
export function comprarLivro(id, cidade = 'vila') {
  if (!Object.hasOwn(MAGIAS, id)) return false;
  const { cls } = MAGIAS[id], oferta = livrosA(cls, cidade).find((l) => l.id === id);
  if (!oferta?.pode || !pagar(oferta.preco)) return false;
  const uso = magiasEmUso(cls).map((m) => m.id); // o que estava em uso fica anotado, para o livro novo não tirar nada
  const dele = (jogo.magias[cls] ??= { livros: {}, uso: [] });
  dele.livros[id] = oferta.degrau;
  dele.uso = !uso.includes(id) && uso.length < espacosDoHeroi(cls) ? [...uso, id] : uso;
  salvar();
  feito('comprarLivro', { id, cidade });
  return true;
}
// Na mochila, fora da luta: sai uma que está em uso e entra uma conhecida que está fora.
export function trocarMagia(cls, sai, entra) {
  if (jogo.luta || !jogo.liberados.includes(cls)) return false;
  const uso = magiasEmUso(cls).map((m) => m.id);
  if (!uso.includes(sai) || uso.includes(entra) || !conhecidas(cls).some((m) => m.id === entra)) return false;
  (jogo.magias[cls] ??= { livros: {}, uso: [] }).uso = uso.map((id) => (id === sai ? entra : id));
  salvar();
  feito('trocarMagia', { cls, sai, entra });
  return true;
}
// Onde vale um nível só (a vida do chefe): o maior entre os que estão em campo.
export const nivelDoGrupo = (quem = jogo.grupo) => Math.max(...quem.map(nivelDoHeroi));
// A força dos monstros soltos olha a média, arredondada para baixo: levar um herói novo não puxa a luta para cima.
export const mediaEmCampo = () => { const quem = emCampo(); return Math.floor(quem.reduce((a, c) => a + nivelDoHeroi(c), 0) / quem.length); };

// ---- quem luta ----
export const turmaCompleta = () => TURMA.every((c) => jogo.liberados.includes(c));
const naOrdem = (lista) => CLASSES.filter((c) => lista.includes(c));
// Herói novo na história: entra no grupo se houver lugar; se não, espera na taverna. Diz se entrou no grupo.
export function liberar(cls) {
  if (!CLASSES.includes(cls) || jogo.liberados.includes(cls)) return false;
  const cabe = chegar(cls);
  feito('liberar', { cls });
  return cabe;
}
function chegar(cls) {
  if (jogo.liberados.includes(cls)) return false;
  if (CHEGA_NO_NIVEL.includes(cls)) jogo.xp[cls] = Math.max(jogo.xp[cls], XP_NIVEL[nivelDoGrupo() - 1]);
  jogo.liberados = naOrdem([...jogo.liberados, cls]);
  const cabe = jogo.grupo.length < NO_CAMPO;
  if (cabe) jogo.grupo = naOrdem([...jogo.grupo, cls]);
  salvar();
  return cabe;
}
// Na taverna: tira do grupo ou põe nele. Não deixa o grupo vazio nem passa de NO_CAMPO.
export function alternarNoGrupo(cls) {
  const dentro = jogo.grupo.includes(cls);
  if (!jogo.liberados.includes(cls) || (dentro ? jogo.grupo.length === 1 : jogo.grupo.length >= NO_CAMPO)) return false;
  jogo.grupo = dentro ? jogo.grupo.filter((c) => c !== cls) : naOrdem([...jogo.grupo, cls]);
  salvar();
  feito('alternarNoGrupo', { cls });
  return true;
}
// Quem entra numa luta, sem mexer no grupo escolhido. Na da história o Guerreiro vai sempre (com o grupo cheio, no lugar do último);
// contra chefe entram também os que ficaram fora, na ordem, até o número de lugares comprados.
export function emCampo({ historia = false, chefe = false } = {}) {
  let quem = [...jogo.grupo];
  if (historia && !quem.includes('warrior')) quem = ['warrior', ...quem.slice(0, NO_CAMPO - 1)];
  if (chefe) quem.push(...jogo.liberados.filter((c) => !quem.includes(c)).slice(0, jogo.vagas));
  return quem;
}

// ---- vida e MP, que passam de uma luta para a outra ----
export function condicao(cls) {
  const at = atributos(cls, nivelDoHeroi(cls), jogo.veste[cls]);
  return { vida: Math.min(at.vida, jogo.vida[cls] ?? at.vida), mp: Math.min(at.mp, jogo.mp[cls] ?? at.mp) };
}
// Derrota: nada se perde; o grupo acorda na vila com parte da vida e o MP que tinha antes da luta.
export function perder(quem = jogo.grupo) {
  ficarCapitao(); // antes: lê a luta e o ponto do mapa, que saem logo abaixo
  cair(quem);
  delete jogo.luta;
  salvar();
  feito('perder');
}
// O que toda derrota custa; na defesa, também a obra atacada.
function cair(quem) {
  if (jogo.luta?.defesa && encerrarAtaque(jogo.luta.defesa, false)) derrubarTime(jogo.luta.defesa);
  for (const c of quem) jogo.vida[c] = Math.max(1, Math.round(atributos(c, nivelDoHeroi(c), jogo.veste[c]).vida * VIDA_DERROTA));
  jogo.mapa = null;
  jogo.efeitos = {};
}

// ---- capitães (dados.js) ----
export const capitaoDe = (q) => jogo.capitaes.find((c) => mesmoCapitao(c, q)) ?? null;
// A revanche, como começaria agora na região da emboscada (ou, sem ela, na `daqui`, a do ponto): o nível é o de uma luta solta de hoje, sem novo sorteio de elite nem de visitante.
export const lutaDoCapitao = (c, daqui, regiao = c.regiao ?? daqui) => lutaSolta([...c.grupo], regiao, { mais: jogo.infesta === 'ligada' ? maisDaInfestacao(regiao) : 0,
  piso: pisoDaRegiao(regiao, mediaEmCampo()), visita: c.visita, capitao: marcaDe(c) });
// Onde o capitão de emboscada espera: no ponto onde o time caiu, ou no chão livre mais perto que não tape entrada, lugar, baú nem outro grupo.
// O ponto vem do aparelho: fora das regiões abertas (no mar), vale o começo do mapa, e a busca para em `BUSCA` px.
function pontoDoCapitao(caiu) {
  const m = gancho.mapa;
  let [x0, y0] = caiu ?? m?.lugares[0] ?? [392, 1150];
  if (!m) return [Math.round(x0), Math.round(y0)];
  const abertas = m.regioes.filter((r) => r.aberta && (!r.etapa || (jogo.etapa >= r.etapa && !(jogo.torre === 'de-pe' && r.etapa >= ETAPA_RUINAS))));
  const dentro = (pontos, x, y) => pontos.reduce((sim, [a, b], i) => { const [c, d] = pontos.at(i - 1); return (b > y) !== (d > y) && x < ((c - a) * (y - b)) / (d - b) + a ? !sim : sim; }, false);
  const ocupado = [...m.lugares, ...m.baus.map((b) => b.em), ...m.regioes.flatMap((r) => (r.cidade ? [r.cidade] : [])), TORRE_NO_MAPA, ...m.slimes.map((s) => s.em),
    ...jogo.capitaes.flatMap((c) => (c.em ? [c.em] : []))];
  const naTerra = (x, y) => abertas.some((r) => dentro(r.terra, x, y));
  const serve = (x, y) => naTerra(x, y) && ocupado.every(([a, b]) => Math.hypot(x - a, y - b) > CAPITAO.longe);
  if (!naTerra(x0, y0)) [x0, y0] = m.lugares[0];
  for (let raio = 0; raio <= BUSCA; raio += 8) {
    const voltas = Math.max(1, Math.ceil((Math.PI * 2 * raio) / 12));
    for (let k = 0; k < voltas; k++) {
      const a = (k / voltas) * Math.PI * 2, x = Math.round(x0 + Math.cos(a) * raio), y = Math.round(y0 + Math.sin(a) * raio);
      if (serve(x, y)) return [x, y];
    }
  }
  return [...m.lugares[0]];
}
// Na derrota: o grupo do mapa ou da emboscada vira capitão, e o capitão que venceu de novo fica mais forte. Bando, história, chefe e torre não.
function ficarCapitao() {
  const s = jogo.luta?.solta;
  if (!s || s.cidade !== undefined) return;
  if (s.capitao) {
    const c = capitaoDe(s.capitao);
    if (c) c.v = Math.min(CAPITAO.vitorias, c.v + 1);
    return;
  }
  if (!s.grupo.every(podeSerCapitao)) return;
  const novo = { grupo: [...s.grupo], v: 1, ...(s.visita && { visita: { ...s.visita } }) };
  if (!s.emboscada) {
    if (!capitaoDe({ n: s.n })) jogo.capitaes.push({ n: s.n, ...novo });
    return;
  }
  const deles = jogo.capitaes.filter((c) => c.n === undefined), id = 1 + Math.max(0, ...deles.map((c) => c.id));
  if (deles.length >= CAPITAO.emboscadas) jogo.capitaes.splice(jogo.capitaes.indexOf(deles[0]), 1); // o mais antigo sai
  jogo.capitaes.push({ id, em: pontoDoCapitao(jogo.mapa), ...novo, ...(s.daRegiao && { regiao: s.daRegiao }) });
}

// ---- magias que continuam depois da luta ----
// Como o herói entra numa luta: com o que sobrou das magias.
export const efeitosDe = (cls) => ({ ...jogo.efeitos[cls] });
// Fim de luta: fica o que dura, de quem está de pé; quem caiu perde.
function guardarEfeitos(herois) {
  for (const u of herois) {
    const sobra = DURAM.filter((id) => u.vivo && u.efeitos?.[id] > 0);
    if (sobra.length) jogo.efeitos[u.cls] = Object.fromEntries(sobra.map((id) => [id, u.efeitos[id]])); else delete jogo.efeitos[u.cls];
  }
}
// No mapa: `ms` de mapa aberto. A cada turno completo a cura e o MP pingam e tudo perde um turno. Diz se algo mudou.
let andado = 0;
export function passarNoMapa(ms) {
  if (!Object.keys(jogo.efeitos).length) { andado = 0; return false; }
  andado += ms;
  if (andado < TURNO_NO_MAPA) return false;
  const gasto = andado - (andado % TURNO_NO_MAPA);
  for (; andado >= TURNO_NO_MAPA; andado -= TURNO_NO_MAPA) {
    for (const [cls, efeitos] of Object.entries(jogo.efeitos)) {
      const max = atributos(cls, nivelDoHeroi(cls), jogo.veste[cls]);
      for (const id of Object.keys(efeitos)) {
        const m = comDegrau(MAGIAS[id], degrauDe(id));
        for (const [campo, fracao] of [['vida', m.cura], ['mp', m.mp]]) if (fracao) jogo[campo][cls] = Math.min(max[campo], condicao(cls)[campo] + Math.round(max[campo] * fracao));
        if ((efeitos[id] -= 1) <= 0) delete efeitos[id];
      }
      if (!Object.keys(efeitos).length) delete jogo.efeitos[cls];
    }
  }
  salvar();
  feito('passarNoMapa', { ms: Math.min(gasto, 60000) });
  return true;
}

// Fuga de luta solta: sem XP nem item; vida e MP ficam como estão (quem caiu levanta, como na vitória).
export function fugir(herois) {
  guardarEfeitos(herois);
  for (const u of herois) { jogo.vida[u.cls] = u.vivo ? u.vida : Math.max(1, Math.round(u.max * VIDA_CAIDO)); jogo.mp[u.cls] = u.mp; }
  delete jogo.luta;
  salvar();
  feito('fugir', { herois });
}

// ---- cidade tomada ----
// Os bandos que ainda estão na cidade, [{ em, grupo, i }]; vazio = livre. Com a forja dela acesa, a invasão já passou.
export function bandosEm(cidade) {
  const { bandos = [], forja } = CIDADES[cidade];
  return jogo.brasas >= forja.brasa ? [] : bandos.map((b, i) => ({ ...b, i })).filter((b) => !jogo.bandos[cidade]?.includes(b.i));
}

// ---- o que se faz numa luta e as missões contam: nucleo, aparos, saltos, pocoes, quebrados. Só vale se a luta for vencida ----
let feitos = {};
export function marcar(que) { feitos[que] = (feitos[que] ?? 0) + 1; }

// ---- foto de antes da luta ----
// `luta`: { solta: null (a da história), { n, grupo } ou { emboscada, grupo } (com `regiao`, se o lugar tem nível), vida, mp, pocoes, moedas, vela }. Existe só enquanto a luta não termina.
export function fotografarLuta(solta, torre = false, defesa = null, casas = null) {
  feitos = {};
  semLuta = 0; // depois de qualquer luta, a emboscada espera a folga de novo
  // o chefe da Mina leva os níveis com que começou; a luta solta já os traz nela
  const antes = jogo.luta && !jogo.luta.solta && !jogo.luta.torre && !jogo.luta.defesa ? jogo.luta : null;
  const mais = solta || torre || defesa ? 0 : antes ? antes.mais ?? 0 : maisDoChefe();
  // as casas das torres; ao retomar a defesa não vêm de novo, e ficam as da foto
  const marcadas = defesa ? casasDasTorres(casas ?? (jogo.luta?.defesa === defesa ? jogo.luta.casas : null), postoDe(defesa)?.torres, defesa) : [];
  jogo.luta = { ...(mais && { mais }), solta, vida: { ...jogo.vida }, mp: { ...jogo.mp }, pocoes: { ...jogo.pocoes }, moedas: jogo.moedas, vela: jogo.vela, ...(torre && { torre }), ...(defesa && { defesa }), ...(marcadas.length && { casas: marcadas }) };
  salvar();
}
// Largar a defesa no meio é perdê-la; `abandono` falso é a luta que chega num jogo importado, que só some.
export function apagarLuta(abandono = true) {
  if (!jogo.luta) return;
  if (abandono && postoDe(jogo.luta.defesa)?.ataque) cair(emCampo());
  delete jogo.luta;
  salvar();
  feito('apagarLuta');
}
// Jogo fechado no meio da luta: volta vida, MP, poções e moedas da foto e devolve a foto, para recomeçar; sem foto, null.
export function retomarLuta() {
  const foto = jogo.luta;
  if (!foto) return null;
  Object.assign(jogo, { vida: { ...foto.vida }, mp: { ...foto.mp }, pocoes: { ...foto.pocoes }, moedas: foto.moedas, vela: foto.vela });
  salvar();
  feito('retomarLuta', { etapa: jogo.etapa });
  return foto;
}
// "Tentar de novo" depois da derrota: vida, MP e lugar no mapa de antes; a poção gasta continua gasta.
export function repetirLuta({ vida, mp }, mapa) {
  Object.assign(jogo, { vida: { ...vida }, mp: { ...mp }, mapa });
  salvar();
  feito('repetirLuta', { mapa });
}
// As casas escolhidas para as torres: só as marcadas na defesa da região, sem repetir, e não mais que as torres dela.
function casasDasTorres(pedidas, torres = 0, regiao) {
  if (!Array.isArray(pedidas)) return [];
  const marcadas = POSTOS[regiao].defesa.torres.map(String);
  return [...new Set(pedidas.slice(0, 8).filter((c) => Array.isArray(c) && c.every(Number.isInteger)).map(String))].filter((c) => marcadas.includes(c)).slice(0, torres).map((c) => c.split(',').map(Number));
}
function conferirLuta(d, p) {
  if (!d || typeof d !== 'object') return null;
  let solta = null;
  if (d.solta) {
    // contra capitão, o grupo e a força são os da lista, e não os da foto
    const { capitao } = d.solta, rival = capitao ? p.capitaes.find((c) => mesmoCapitao(c, capitao)) : null;
    if (capitao !== undefined && !rival) return null;
    const { n, grupo, cidade, onde, emboscada, regiao } = rival ? { n: rival.n, grupo: rival.grupo, regiao: d.solta.regiao } : d.solta, daVez = emboscada === true; // a emboscada não é grupo do mapa (`n`)
    if (!rival && ((!daVez && (!Number.isInteger(n) || n < 0 || n >= 100)) || !Array.isArray(grupo) || !grupo.length || grupo.length > (daVez ? EMBOSCADA.max : 3) || !grupo.every((t) => Object.hasOwn(INIMIGOS, t)))) return null;
    solta = rival ? { ...(n !== undefined && { n }), grupo: [...grupo], capitao: marcaDe(rival), ...(rival.visita && { visita: { ...rival.visita } }) }
      : daVez ? { emboscada: true, grupo: [...grupo] } : { n, grupo: [...grupo] };
    if (!rival && daVez && daEmboscada(d.solta.daRegiao)) solta.daRegiao = d.solta.daRegiao;
    // "monstros feridos": só o grupo do mapa que os soldados podiam estar enfrentando
    if (!rival && !daVez && cidade === undefined && d.solta.feridos === true && Object.keys(POSTOS).some((r) => esquadraoEm(p, r).length)) solta.feridos = true;
    if (typeof regiao === 'string' && nivelDoLugar(regiao)) solta.regiao = regiao; // foto sem região (de antes) recomeça sem o nível do lugar
    const { mais, visita, piso } = d.solta;
    if (Object.values(ACOMPANHA).some((a) => Number.isInteger(piso) && piso >= a.de && piso <= a.ate)) solta.piso = piso;
    if (mais === INFESTACAO.resto || mais === INFESTACAO.mina) {
      solta.mais = mais;
      if (!rival && visitaValida(visita, grupo)) solta.visita = { i: visita.i, era: visita.era };
    }
    if (cidade !== undefined) { // bando de uma cidade: tem de ser um dos declarados nela
      if (!Object.hasOwn(CIDADES, cidade) || CIDADES[cidade].bandos?.[n]?.grupo.join() !== grupo.join()) return null;
      solta.cidade = cidade;
      if (Array.isArray(onde) && onde.length === 2 && onde.every(Number.isFinite)) solta.onde = [...onde];
    }
  } else if (d.defesa !== undefined) { // a defesa de um posto: só com o ataque esperando
    if (!Object.hasOwn(LUGARES_DOS_POSTOS, d.defesa) || !p.postos?.[d.defesa]?.ataque) return null;
  } else if (d.torre === true ? ['caida', 'nossa'].includes(p.torre) : !ETAPAS[p.etapa]) return null;
  const foto = { solta, vida: {}, mp: {}, pocoes: {}, moedas: Number.isInteger(d.moedas) && d.moedas >= 0 ? Math.min(999999, d.moedas) : p.moedas, vela: d.vela === true }; // foto de antes da 0.7.0 não tem moedas
  if (d.defesa !== undefined && !solta) {
    foto.defesa = d.defesa;
    const casas = casasDasTorres(d.casas, p.postos[d.defesa].torres, d.defesa);
    if (casas.length) foto.casas = casas;
  }
  else if (d.torre === true && !solta) foto.torre = true;
  else if (!solta && d.mais && Object.values(INFESTACAO.chefe).includes(d.mais)) foto.mais = d.mais;
  for (const c of CLASSES) {
    const at = atributos(c, nivelDe(p.xp[c]), p.veste[c]), vida = d.vida?.[c], mp = d.mp?.[c];
    if (Number.isInteger(vida) && vida > 0) foto.vida[c] = Math.min(at.vida, vida);
    if (Number.isInteger(mp) && mp >= 0) foto.mp[c] = Math.min(at.mp, mp);
  }
  for (const k of Object.keys(POCAO)) foto.pocoes[k] = Number.isInteger(d.pocoes?.[k]) && d.pocoes[k] > 0 ? Math.min(maxDe(k), d.pocoes[k]) : 0;
  return foto;
}

// ---- mochila ----
// Como o servidor acha um item: a posição e o que há nela.
const naBolsa = (lista, item) => ({ i: lista.indexOf(item), id: item.id, r: item.r });
function guardar(item) {
  jogo.bolsa.unshift(item);
  if (jogo.bolsa.length > MAX_BOLSA) jogo.bolsa.splice(MAX_BOLSA).forEach(devolverPedras);
}
// Item que deixa de existir: as pedras dele voltam para a mochila.
function devolverPedras(item) { for (const k of item.runas ?? []) jogo.runas[k] = Math.min(99, jogo.runas[k] + 1); }
// Como fica a roupa ao equipar um item (da bolsa ou da banca): { veste, saem, bolsa }, ou null se não der.
// `cls`: quem veste o item sem dono (amuleto e fivela); nos outros vale o dono. O mesmo nas três funções abaixo.
const quemVeste = (item, cls) => quemUsa(item.id, CLASSES.includes(cls) ? cls : null);
export function previsao(item, mao, cls) {
  const dono = quemVeste(item, cls);
  const r = dono && aoVestir(jogo.veste[dono], jogo.bolsa, item, mao, dono);
  if (!r) return null;
  const vestidos = Object.values(r.veste), n = jogo.bolsa.indexOf(item), bolsa = [...jogo.bolsa];
  bolsa.splice(n < 0 ? 0 : n, n < 0 ? 0 : 1, ...r.saem); // o que sai volta para a posição do que entrou
  return { ...r, bolsa: bolsa.filter((i) => !vestidos.includes(i)) };
}
export const cabeNaBolsa = () => jogo.bolsa.length < MAX_BOLSA;
// Com a bolsa cheia, só a troca que não aumenta o que está guardado.
export const podeEquipar = (item, mao, cls) => {
  const r = previsao(item, mao, cls);
  return !!r && r.bolsa.length <= Math.max(MAX_BOLSA, jogo.bolsa.length);
};
// Quanto muda o atributo do item (Ataque, Armadura, MP, Vida ou o ataque da adaga) se ele for equipado.
export function diferenca(item, mao, cls) {
  const r = previsao(item, mao, cls), it = ITENS[item.id], dono = quemVeste(item, cls);
  if (!r) return 0;
  const campo = it.dado === 'MP' ? 'mp' : it.dado === 'Vida' ? 'vida' : it.dado === 'Armadura' ? 'armadura' : it.perto ? 'atkPerto' : 'atk';
  const de = (veste) => atributos(dono, nivelDoHeroi(dono), veste)[campo];
  return de(r.veste) - de(jogo.veste[dono]);
}
// Veste um item da bolsa em quem pode usá-lo; o que estava no lugar volta para a bolsa.
export function equipar(item, mao, cls) {
  // `dizQuem`: a peça sem dono, ou a do Guerreiro no Paladino, vai com o herói na ação
  const dizQuem = ITENS[item.id].de === null || quemVeste(item, cls) !== ITENS[item.id].de;
  const semEle = (dizQuem || ITENS[item.id].de === 'paladin') && !jogo.liberados.includes(quemVeste(item, cls));
  if (!jogo.bolsa.includes(item) || semEle || !podeEquipar(item, mao, cls)) return false;
  const dados = { ...naBolsa(jogo.bolsa, item), ...(mao === 'apoio' && { mao }), ...(dizQuem && { cls }) };
  const { veste, bolsa } = previsao(item, mao, cls), de = quemVeste(item, cls);
  jogo.veste[de] = veste;
  jogo.bolsa = bolsa;
  salvar();
  mudouRoupa(de);
  feito('equipar', dados);
  return true;
}
// Tira e guarda o que não é fixo. Com a bolsa cheia não tira: o item mais antigo se perderia.
export const podeTirar = (cls, lugar) => {
  const item = jogo.veste[cls][lugar];
  return !!item && !fixo(item, lugar) && jogo.bolsa.length < MAX_BOLSA;
};
export function desequipar(cls, lugar) {
  if (!podeTirar(cls, lugar)) return false;
  const item = jogo.veste[cls][lugar];
  delete jogo.veste[cls][lugar];
  guardar(item);
  salvar();
  mudouRoupa(cls);
  feito('desequipar', { cls, lugar });
  return true;
}
// Gasta uma poção; devolve o efeito dela, ou null se não houver.
export function gastarPocao(id) {
  const efeito = tirarPocao(id);
  if (efeito) feito('gastarPocao', { id });
  return efeito;
}
function tirarPocao(id) {
  if (!(jogo.pocoes[id] > 0)) return null;
  jogo.pocoes[id] -= 1;
  marcar('pocoes');
  salvar();
  return POCAO[id];
}
// Quem do grupo está de pé sem a vida cheia: em quem o Elixir faz efeito fora da luta.
export const feridos = () => jogo.grupo.map((c) => [c, atributos(c, nivelDoHeroi(c), jogo.veste[c]).vida, condicao(c).vida]).filter(([, max, vida]) => vida > 0 && vida < max);
// Fora da luta, só as poções de vida, de mana e o Elixir do grupo se usam.
export function usarPocao(cls, id) {
  if (POCAO[id]?.grupo) {
    const alvos = feridos();
    if (!alvos.length || !tirarPocao(id)) return false;
    for (const [c, max, vida] of alvos) jogo.vida[c] = Math.min(max, vida + Math.round(max * POCAO[id].grupo));
    salvar();
    feito('usarPocao', { cls, id });
    return true;
  }
  const p = POCAO[id], campo = p?.cura ? 'vida' : p?.mp ? 'mp' : null;
  if (!campo) return false;
  const max = atributos(cls, nivelDoHeroi(cls), jogo.veste[cls])[campo], agora = condicao(cls)[campo];
  if (agora >= max || !tirarPocao(id)) return false;
  jogo[campo][cls] = Math.min(max, agora + Math.round(max * (p.cura ?? p.mp)));
  salvar();
  feito('usarPocao', { cls, id });
  return true;
}

// ---- lojas das cidades: conferem o saldo, mudam, salvam e dizem se deu certo ----
function pagar(preco) {
  if (jogo.moedas < preco) return false;
  jogo.moedas -= preco;
  return true;
}
// O descanso cura todos, inclusive quem está fora do grupo.
export const cansado = () => jogo.liberados.some((c) => {
  const at = atributos(c, nivelDoHeroi(c), jogo.veste[c]), u = condicao(c);
  return u.vida < at.vida || u.mp < at.mp;
});
export function descansar() {
  if (!cansado() || !pagar(PRECO.descanso)) return false;
  Object.assign(jogo, { vida: {}, mp: {} });
  salvar();
  feito('descansar');
  return true;
}
// O próximo lugar à venda, { n, preco }, ou null: só há o que comprar se houver herói para ocupá-lo.
export function proximoLugar() {
  const n = jogo.vagas;
  return n < Math.min(LUGARES_EXTRAS.length, jogo.liberados.length - NO_CAMPO) ? { n: NO_CAMPO + n + 1, preco: LUGARES_EXTRAS[n] } : null;
}
export function comprarLugar() {
  const oferta = proximoLugar();
  if (!oferta || !pagar(oferta.preco)) return false;
  jogo.vagas += 1;
  salvar();
  feito('comprarLugar');
  return true;
}
// ---- a nossa torre ----
// O dia corrente no relógio do aparelho, em número: vira à meia-noite de quem joga.
export function hoje(agora = new Date()) { return Math.floor((agora.getTime() - agora.getTimezoneOffset() * 60000) / 86400000); }
export function erguerTorre() {
  if (jogo.torre !== 'caida' || !pagar(TORRE_NOSSA.preco)) return false;
  jogo.torre = 'nossa'; jogo.guarda = hoje();
  salvar();
  feito('erguerTorre');
  return true;
}
// O que há a recolher, { xp, moedas }; zero antes de virar o primeiro dia.
export function rendeTorre() {
  const dias = jogo.torre === 'nossa' ? Math.max(0, Math.min(TORRE_NOSSA.dias, hoje() - jogo.guarda)) : 0;
  return { xp: dias * TORRE_NOSSA.xp, moedas: dias * TORRE_NOSSA.moedas };
}
export function recolherTorre() {
  const ganho = rendeTorre();
  if (!ganho.xp) return null;
  jogo.guarda = hoje();
  premiar(ganho);
  salvar();
  feito('recolherTorre');
  return ganho;
}
// ---- os postos ----
// `jogo.postos`, só depois da primeira obra: { regiao: { madeira, comida ou pedra, torres, obras: { lugar: { tipo, nivel, danificada? } }, time, lutas, ataque } }.
// Serraria, Fazenda e Pedreira: `desde` (o dia) e `junto` (o recurso separado antes dele). Acampamento: `lutas` vencidas desde o descanso. Soldado: { tipo, dePe, lutas? }.
export const postoDe = (regiao) => (Object.hasOwn(POSTOS, regiao) ? jogo.postos?.[regiao] ?? null : null);
export const lugarLivre = (lugar) => !!regiaoDoPosto(lugar) && vencido(jogo, lugar);
const obraEm = (lugar) => postoDe(regiaoDoPosto(lugar))?.obras[lugar] ?? null;
// Os soldados que rondam: os de pé, com o Quartel valendo. `p`: o jogo a olhar (a conferência do salvo corre antes de `jogo`).
function esquadraoEm(p, regiao) {
  const x = p.postos?.[regiao];
  if (!x || !Object.entries(x.obras).some(([lugar, o]) => o.tipo === 'quartel' && !o.danificada && x.ataque?.lugar !== +lugar)) return [];
  return x.time.filter((s) => s.dePe).map((s) => s.tipo);
}
export const esquadraoDe = (regiao) => (Object.hasOwn(POSTOS, regiao) ? esquadraoEm(jogo, regiao) : []);
// Atacada ou danificada, a obra não dá o benefício.
export const obraAtiva = (lugar) => {
  const o = obraEm(lugar);
  return !!o && !o.danificada && postoDe(regiaoDoPosto(lugar)).ataque?.lugar !== lugar;
};
// A obra deste tipo na região, se estiver dando o benefício: { lugar, obra }.
function ativaDoTipo(regiao, tipo) {
  const [lugar, obra] = Object.entries(postoDe(regiao)?.obras ?? {}).find(([, o]) => o.tipo === tipo) ?? [];
  return obra && obraAtiva(+lugar) ? { lugar: +lugar, obra } : null;
}
const chanceComMirante = (regiao) => {
  const m = ativaDoTipo(regiao, 'mirante');
  return m ? nivelDaObra(m.obra).emboscada : 1;
};
// O recurso por recolher: o separado mais o dos dias que passaram (só com a obra em pé e sem ataque), até três dias ao todo.
function juntado(o, ativa) {
  const { porDia } = nivelDaObra(o), { dias } = OBRAS[o.tipo];
  return Math.min(dias * porDia, o.junto + (ativa ? Math.max(0, Math.min(dias, hoje() - o.desde)) * porDia : 0));
}
export const rendePosto = (lugar) => (OBRAS[obraEm(lugar)?.tipo]?.dias ? juntado(obraEm(lugar), obraAtiva(lugar)) : 0);
// Cada recurso fica guardado na região que o produz, e paga obra em qualquer uma que o peça.
const donoDo = (recurso) => Object.keys(POSTOS).find((r) => POSTOS[r].recurso === recurso);
export const estoque = (recurso) => jogo.postos?.[donoDo(recurso)]?.[recurso] ?? 0;
// Paga moedas e recurso juntos, ou nenhum.
function pagarPosto({ moedas = 0, ...recursos }) {
  if (Object.entries(recursos).some(([r, n]) => estoque(r) < n) || !pagar(moedas)) return false;
  for (const [r, n] of Object.entries(recursos)) if (n) jogo.postos[donoDo(r)][r] -= n;
  return true;
}
const temTipo = (regiao, tipo) => Object.values(postoDe(regiao)?.obras ?? {}).some((o) => o.tipo === tipo);
export function erguerPosto(lugar, tipo) {
  const regiao = regiaoDoPosto(lugar);
  if (!lugarLivre(lugar) || !Object.hasOwn(POSTOS[regiao].precos, tipo) || obraEm(lugar) || temTipo(regiao, tipo) || !pagarPosto(POSTOS[regiao].precos[tipo][0])) return false;
  ((jogo.postos ??= {})[regiao] ??= { [POSTOS[regiao].recurso]: 0, torres: 0, obras: {}, time: [], lutas: 0, ataque: null }).obras[lugar] = obraNova(tipo);
  salvar();
  feito('erguerPosto', { lugar, tipo });
  return true;
}
// A nova começa no nível 1. Sem o Quartel o time vai embora; o recurso (o guardado e o que estava por recolher) fica.
export function trocarPosto(lugar, tipo) {
  const regiao = regiaoDoPosto(lugar), o = obraEm(lugar);
  if (!obraAtiva(lugar) || !Object.hasOwn(POSTOS[regiao].precos, tipo) || temTipo(regiao, tipo) || !pagarPosto(POSTOS[regiao].precos[tipo][0])) return false;
  const p = jogo.postos[regiao], { recurso } = POSTOS[regiao];
  if (OBRAS[o.tipo].dias) p[recurso] = Math.min(RECURSO_MAX, p[recurso] + juntado(o, true));
  if (o.tipo === 'quartel') p.time = [];
  p.obras[lugar] = obraNova(tipo);
  salvar();
  feito('trocarPosto', { lugar, tipo });
  return true;
}
export function melhorarPosto(lugar) {
  const o = obraEm(lugar);
  if (!obraAtiva(lugar) || o.nivel !== 1 || !pagarPosto(POSTOS[regiaoDoPosto(lugar)].precos[o.tipo][1])) return false;
  if (OBRAS[o.tipo].dias) Object.assign(o, { junto: juntado(o, true), desde: hoje() }); // o que já passou vale o ritmo antigo
  o.nivel = 2;
  if (o.tipo === 'acampamento') o.lutas = Math.min(o.lutas, nivelDaObra(o).lutas);
  salvar();
  feito('melhorarPosto', { lugar });
  return true;
}
export function erguerTorreDoPosto(regiao) {
  const p = postoDe(regiao);
  if (!p || p.torres >= POSTOS[regiao].torre.max || !pagarPosto(POSTOS[regiao].torre.preco)) return false;
  p.torres += 1;
  salvar();
  feito('erguerTorreDoPosto', { regiao });
  return true;
}
// A obra volta a valer: a que produz conta os dias a partir de hoje.
function voltar(o) {
  delete o.danificada;
  if (OBRAS[o.tipo].dias) o.desde = hoje();
}
// O que custa o conserto agora: o botão mostra e o ato cobra pelo mesmo lugar, como em `precoDeChamar`.
export function precoDeConsertar(regiao) {
  const { recurso, conserto } = POSTOS[regiao];
  return recurso !== 'pedra' && estoque('pedra') >= CONSERTO.pedra ? { ...CONSERTO } : conserto;
}
export function consertarPosto(lugar) {
  const o = obraEm(lugar);
  if (!o?.danificada || !pagarPosto(precoDeConsertar(regiaoDoPosto(lugar)))) return false;
  voltar(o);
  salvar();
  feito('consertarPosto', { lugar });
  return true;
}
// Recolhe a madeira da Serraria, a comida da Fazenda ou a pedra da Pedreira, mesmo atacada ou danificada. Devolve quanto entrou, ou null.
export function recolherPosto(lugar) {
  const regiao = regiaoDoPosto(lugar), p = postoDe(regiao), n = rendePosto(lugar);
  const entra = n && Math.min(n, RECURSO_MAX - p[POSTOS[regiao].recurso]);
  if (!entra) return null;
  p[POSTOS[regiao].recurso] += entra;
  Object.assign(obraEm(lugar), { junto: n - entra, desde: hoje() }); // o que não coube no teto fica na obra
  salvar();
  feito('recolherPosto', { lugar });
  return entra;
}
export const podeDescansarNoPosto = (lugar) => {
  const o = obraEm(lugar);
  return o?.tipo === 'acampamento' && obraAtiva(lugar) && o.lutas >= nivelDaObra(o).lutas && cansado();
};
export function descansarNoPosto(lugar) {
  if (!podeDescansarNoPosto(lugar)) return false;
  Object.assign(jogo, { vida: {}, mp: {} });
  obraEm(lugar).lutas = 0;
  salvar();
  feito('descansarNoPosto', { lugar });
  return true;
}
export function contratarSoldado(regiao, tipo) {
  const q = ativaDoTipo(regiao, 'quartel'), p = postoDe(regiao);
  if (!q || !Object.hasOwn(SOLDADOS, tipo) || p.time.length >= nivelDaObra(q.obra).vagas || !pagar(POSTOS[regiao].soldados[tipo])) return false;
  p.time.push({ tipo, dePe: true });
  salvar();
  feito('contratarSoldado', { regiao, tipo });
  return true;
}
// O time perdeu uma briga no mapa: quem estava de pé volta ao Quartel. Quem avisa é o aparelho, e isso só piora para o jogador.
export function cairSoldados(regiao) {
  if (!derrubarTime(regiao)) return false;
  salvar();
  feito('cairSoldados', { regiao });
  return true;
}
// Os de pé voltam ao Quartel; falso se não havia nenhum.
function derrubarTime(regiao) {
  const dePe = (postoDe(regiao)?.time ?? []).filter((s) => s.dePe);
  for (const s of dePe) Object.assign(s, { dePe: false, lutas: 0 });
  return dePe.length > 0;
}
// O Quartel que manda gente à defesa: o danificado não manda; o atacado ainda manda, porque é ele que se defende.
const quartelDefende = (p) => Object.values(p.obras).some((o) => o.tipo === 'quartel' && !o.danificada);
// O ataque grande só existe com soldados bastantes de pé. A mesma conta vale no sorteio, no começo da luta e no fim dela.
const cabeGrande = (regiao, p) => {
  const g = POSTOS[regiao].defesa.grande;
  return !!g && quartelDefende(p) && p.time.filter((s) => s.dePe).length >= g.soldados;
};
// O que custa chamar um soldado de volta agora, em qualquer região: o botão mostra e o ato cobra pelo mesmo lugar.
export const precoDeChamar = () => (estoque('comida') >= CHAMAR.comida ? { comida: CHAMAR.comida } : { moedas: CHAMAR.moedas });
// Chama de volta, pagando, o soldado `n` do time (a posição dele).
export function chamarSoldado(regiao, n) {
  const s = postoDe(regiao)?.time[n];
  if (!s || s.dePe || !ativaDoTipo(regiao, 'quartel') || !pagarPosto(precoDeChamar())) return false;
  s.dePe = true;
  delete s.lutas;
  salvar();
  feito('chamarSoldado', { regiao, n });
  return true;
}
// A luta de defesa como começaria agora, ou null sem ataque: `ondas` é quem vem (os soldados de pé já tiraram os deles) e `inimigos`, todos juntos.
export function lutaDaDefesa(regiao) {
  const p = postoDe(regiao);
  if (!p?.ataque) return null;
  const { defesa } = POSTOS[regiao], ondas = defesa.ondas.map((o) => [...o]);
  ondas.at(-1).push(p.ataque.elite);
  const todos = lutaDeDefesa(ondas.flat(), defesa.piso);
  let tirar = quartelDefende(p) ? Math.floor(p.time.filter((s) => s.dePe).length / defesa.soldados) : 0;
  for (let i = 0; tirar > 0 && ondas.slice(0, 2).some((o) => o.length); i++) if (ondas[i % 2].length) { ondas[i % 2].pop(); tirar -= 1; }
  // o prêmio (`xp` aqui e as moedas em `premiados`) é o da lista inteira
  // o ataque grande junta o que sobrou numa onda só
  const grande = !!p.ataque.grande && cabeGrande(regiao, p); // marcado e sem gente para isso, vem o ataque comum
  return { ...todos, inimigos: ondas.flat(), ondas: grande ? [ondas.flat()] : ondas, premiados: todos.inimigos, xp: Math.round(todos.xp * defesa.xp), defesa: regiao, ...(grande && { grande }) };
}
// Sem região nem Infestação: a força é a média do grupo, com piso.
const lutaDeDefesa = (inimigos, piso) => lutaSolta(inimigos, undefined, { piso: Math.max(piso, mediaEmCampo()) });
// Fim de uma defesa. Vencida, o que estava danificado e o que estava atacado voltam a valer; perdida, a atacada fica danificada.
// Devolve se o ataque era grande: quem chama derruba os soldados.
function encerrarAtaque(regiao, venceu) {
  const p = postoDe(regiao);
  if (!p?.ataque) return;
  const parados = Object.keys(p.obras).map(Number).filter((l) => !obraAtiva(l));
  const grande = !!p.ataque.grande && cabeGrande(regiao, p); // antes de a derrota danificar o Quartel
  if (!venceu) p.obras[p.ataque.lugar].danificada = true;
  p.ataque = null;
  p.lutas = 0;
  if (venceu) for (const l of parados) voltar(p.obras[l]);
  return grande;
}
// Uma luta vencida: recurso, descanso e volta dos soldados, só das obras que estão valendo; e, fora da defesa, a contagem do próximo ataque.
function contarNosPostos(defesa) {
  const regioes = Object.entries(jogo.postos ?? {});
  for (const [regiao, p] of regioes) {
    const { recurso } = POSTOS[regiao], produz = Object.keys(POSTOS[regiao].precos).find((t) => OBRAS[t].dias);
    const fonte = ativaDoTipo(regiao, produz), camp = ativaDoTipo(regiao, 'acampamento');
    if (fonte) p[recurso] = Math.min(RECURSO_MAX, p[recurso] + nivelDaObra(fonte.obra).porLuta);
    if (camp) camp.obra.lutas = Math.min(nivelDaObra(camp.obra).lutas, camp.obra.lutas + 1);
    if (ativaDoTipo(regiao, 'quartel')) {
      for (const s of p.time) {
        if (s.dePe || ++s.lutas < CHAMAR.lutas) continue;
        s.dePe = true;
        delete s.lutas;
      }
    }
  }
  // um ataque por vez no mapa todo: a contagem é uma só, guardada igual em todas as regiões com obra
  if (defesa || !regioes.length || regioes.some(([, p]) => p.ataque)) return;
  const n = Math.max(...regioes.map(([, p]) => p.lutas)) + 1;
  for (const [, p] of regioes) p.lutas = n < ATAQUE.lutas ? n : 0;
  if (n < ATAQUE.lutas) return;
  const um = (l) => l[Math.min(l.length - 1, Math.floor(sorte() * l.length))];
  const [regiao, p] = regioes.length > 1 ? um(regioes) : regioes[0];
  const lugar = um(Object.keys(p.obras).map(Number)), obra = p.obras[lugar];
  if (OBRAS[obra.tipo].dias) obra.junto = juntado(obra, obraAtiva(lugar)); // separa antes de parar
  const { elites, grande } = POSTOS[regiao].defesa;
  p.ataque = { lugar, elite: um(elites) };
  // sorteado junto com o ataque, e só com soldados de pé para serem sobrepujados
  if (cabeGrande(regiao, p) && sorte() < grande.chance) p.ataque.grande = true;
}

export function comprarPocao(id) {
  if (!Object.hasOwn(POCAO, id) || jogo.pocoes[id] >= maxDe(id) || !pagar(PRECO.pocao[id])) return false;
  jogo.pocoes[id] += 1;
  salvar();
  feito('comprarPocao', { id });
  return true;
}
export function abrirBanca(cidade = 'vila') {
  const b = BANCAS[cidade];
  // com a conta, quem sorteia é o servidor (conta.js)
  if (jogo[b].resta <= 0 && !gancho.conta) { jogo[b] = { itens: sortearBanca(cidade, jogo.grupo), resta: BANCA.vitorias }; salvar(); }
  return jogo[b].itens;
}
export function comprarPeca(item, cidade = 'vila') {
  const { itens } = jogo[BANCAS[cidade]], n = itens.indexOf(item);
  if (n < 0 || jogo.bolsa.length >= MAX_BOLSA || !pagar(PRECO.peca[item.r])) return false;
  const dados = { cidade, ...naBolsa(itens, item) };
  itens.splice(n, 1);
  guardar(item);
  salvar();
  feito('comprarPeca', dados);
  return true;
}
// Arma que só a loja da cidade vende, comum ou rara, e não acaba.
export function comprarArma(id, r = 'comum') {
  if (!Object.hasOwn(ITENS, id) || !ITENS[id].deLoja || !['comum', 'raro'].includes(r) || jogo.bolsa.length >= MAX_BOLSA || !pagar(precoDaArma(id, r))) return false;
  guardar({ id, r });
  salvar();
  feito('comprarArma', { id, ...(r !== 'comum' && { r }) });
  return true;
}
export function acenderVela() {
  if (jogo.vela || !pagar(PRECO.vela)) return false;
  jogo.vela = true;
  salvar();
  feito('acenderVela');
  return true;
}
// Começou uma luta contra esqueletos: a vela se gasta. Diz se havia uma acesa.
export function gastarVela() {
  if (!jogo.vela) return false;
  jogo.vela = false;
  salvar();
  feito('gastarVela');
  return true;
}
// Só o que está na bolsa se vende: o vestido não fica nela.
export function vender(item) {
  const n = jogo.bolsa.indexOf(item);
  if (n < 0) return false;
  const dados = naBolsa(jogo.bolsa, item);
  jogo.bolsa.splice(n, 1);
  devolverPedras(item);
  jogo.moedas = Math.min(999999, jogo.moedas + PRECO.venda[item.r]);
  salvar();
  feito('vender', dados);
  return true;
}
// O ferreiro de `cidade` sobe um nível o que o herói veste no `lugar`, até o teto da forja e o da raridade.
export function melhorar(cls, lugar = 'arma', cidade = 'vila') {
  const item = LUGARES_EM_USO.includes(lugar) ? jogo.veste[cls]?.[lugar] : null;
  if (!item || (item.m ?? 0) >= tetoDoFerreiro(cidade)) return false;
  const preco = precoDeMelhorar(item);
  if (preco === null || !pagar(preco)) return false;
  item.m = (item.m ?? 0) + 1;
  salvar();
  feito('melhorar', { cls, lugar, cidade });
  return true;
}

// ---- runas: o ferreiro mexe na arma que o herói usa ----
export function encaixar(cls, runa) {
  const arma = jogo.veste[cls].arma;
  if (!Object.hasOwn(RUNAS, runa) || !(jogo.runas[runa] > 0) || (arma.runas?.length ?? 0) >= encaixesDe(arma)) return false;
  (arma.runas ??= []).push(runa);
  jogo.runas[runa] -= 1;
  salvar();
  feito('encaixar', { cls, runa });
  return true;
}
export function tirarRuna(cls, n) {
  const arma = jogo.veste[cls].arma, runa = arma.runas?.[n];
  if (!runa || !pagar(PRECO_TIRAR)) return false;
  arma.runas.splice(n, 1);
  if (!arma.runas.length) delete arma.runas;
  jogo.runas[runa] = Math.min(99, jogo.runas[runa] + 1);
  salvar();
  feito('tirarRuna', { cls, pos: n });
  return true;
}
export function abrirEncaixe(cls) {
  const arma = jogo.veste[cls].arma, preco = precoDoEncaixe(arma);
  if (!preco || !pagar(preco)) return false;
  arma.abertos = (arma.abertos ?? 0) + 1;
  salvar();
  feito('abrirEncaixe', { cls });
  return true;
}

// ---- elites: só na luta solta do mapa ----
export const sorteio = { elite: sorte, pedra: sorte, emboscada: sorte, bando: sorte, mistura: sorte }; // o teste troca, para repetir
// Ao começar a luta: pela contagem da região, um dos monstros vira o elite dela. Recomeço de luta fica como estava.
export function talvezElite(luta) {
  if (jogo.luta || luta.capitao) return luta;
  const { surge, contagem } = sortearElite(jogo.elites, regiaoDe(luta.inimigos), sorteio.elite);
  jogo.elites = contagem;
  return misturar(surge ? lutaComElite(luta, sorteio.elite) : luta);
}

// ---- Infestação (dados.js) ----
// O jogo e o servidor calculam o começo por aqui; o fim é em `vencer`.
export const podeInfestar = () => !jogo.infesta && jogo.etapa >= ETAPA_MINA && jogo.etapa < ETAPA_POS_MINA && mediaEmCampo() >= INFESTACAO.nivel;
export function infestar() {
  if (!podeInfestar()) return false;
  jogo.infesta = 'ligada';
  salvar();
  feito('infestar');
  return true;
}
// A luta solta, o bando ou a emboscada na região `regiao`, como começaria agora.
export const lutaDaqui = (inimigos, regiao, feridos) => lutaSolta(inimigos, regiao, { mais: jogo.infesta === 'ligada' ? maisDaInfestacao(regiao) : 0, piso: pisoDaRegiao(regiao, mediaEmCampo()), feridos });
// Na Infestação, um monstro do grupo (o elite não; o primeiro, que dá o cenário, só se não houver outro) vira um comum de outra região.
export function misturar(luta, acaso = sorteio.mistura) {
  if (!luta.mais || luta.visita) return luta;
  let vagas = luta.inimigos.map((t, i) => i).filter((i) => !INIMIGOS[luta.inimigos[i]].elite);
  if (vagas.some((i) => i > 0)) vagas = vagas.filter((i) => i > 0);
  if (!vagas.length) return luta;
  const um = (lista) => lista[Math.min(lista.length - 1, Math.floor(acaso() * lista.length))];
  const i = um(vagas), casa = regiaoDe(luta.inimigos);
  const novo = um(REGIOES.slice(0, REGIOES_DA_INFESTACAO).flatMap((r, n) => (n === casa ? [] : r.monstros)));
  const { regiao, mais, piso } = luta, visita = { i, era: luta.inimigos[i] };
  return { ...luta, ...lutaSolta(luta.inimigos.map((t, n) => (n === i ? novo : t)), regiao, { mais, visita, piso }) };
}
const maisDoChefe = () => (jogo.infesta === 'ligada' && INFESTACAO.chefes.includes(ETAPAS[jogo.etapa]?.chefe?.tex) ? INFESTACAO.chefe[jogo.dificuldade] : 0);

// ---- emboscada: conta só o tempo andando no mapa, e não vai para o salvo ----
let semLuta = 0; // ms andados desde a última luta, ou desde que o jogo abriu
// `ms` andados agora, na região `regiao` de mapa.json. Devolve os monstros que pegam o grupo, ou null. Só depois da primeira vitória.
export function emboscar(ms, regiao) {
  if (!jogo.etapa && !Object.keys(jogo.abates).length) return null;
  semLuta += ms;
  if (semLuta <= EMBOSCADA.folga || !(sorteio.emboscada() < (1 - Math.exp(-ms / EMBOSCADA.media)) * chanceComMirante(regiao))) return null;
  const { monstros } = REGIOES[EMBOSCADA.regiao[regiao] ?? 0], max = EMBOSCADA.max - (mediaEmCampo() < EMBOSCADA.cheio);
  const quantos = EMBOSCADA.min + Math.floor(sorteio.bando() * (max - EMBOSCADA.min + 1));
  return Array.from({ length: quantos }, () => monstros[Math.floor(sorteio.bando() * monstros.length)]);
}

// ---- missões ----
// Soma experiência a um herói; subindo de nível, ele fica cheio. Diz se subiu.
function ganharXp(cls, xp) {
  const antes = nivelDoHeroi(cls);
  jogo.xp[cls] += xp;
  const subiu = nivelDoHeroi(cls) > antes;
  if (subiu) { delete jogo.vida[cls]; delete jogo.mp[cls]; }
  return subiu;
}
// Moedas e experiência fora da luta: cada um do grupo recebe a experiência inteira.
function premiar({ xp, moedas }) {
  for (const c of jogo.grupo) ganharXp(c, xp);
  jogo.moedas = Math.min(999999, jogo.moedas + moedas);
}
const naLista = (cidade) => Object.keys(LISTA).filter((id) => cidadeDaLista(id) === cidade && jogo.etapa >= (LISTA[id].etapa ?? 0));
// A Lista de Missões de cada cidade, { quadro, ativa }: aceita-se uma em cada.
export const listaDe = (cidade) => (cidade === 'vila' ? jogo.missoes : (jogo.missoes[cidade] ??= { quadro: [], ativa: null }));
const listas = () => Object.keys(CIDADES).filter((c) => c === 'vila' || jogo.missoes[c]).map(listaDe);
// As três do quadro. Só completa o que falta: a troca é ao receber.
export function quadro(cidade = 'vila') {
  const { quadro: q } = listaDe(cidade), faltam = NO_QUADRO - q.length;
  if (faltam > 0) {
    const novas = naLista(cidade).filter((id) => !q.includes(id)).slice(0, faltam);
    q.push(...novas);
    salvar();
    if (novas.length) feito('quadro', { cidade });
  }
  return q;
}
export function aceitar(id) {
  const cidade = cidadeDaLista(id), m = listaDe(cidade);
  if (m.ativa || !quadro(cidade).includes(id)) return false;
  m.ativa = { id, p: {} };
  salvar();
  feito('aceitar', { id });
  return true;
}
export function desistir(cidade = 'vila') {
  const m = listaDe(cidade);
  if (!m.ativa) return false;
  m.ativa = null;
  salvar();
  feito('desistir', { cidade });
  return true;
}
// Recebe a da lista já cumprida; no lugar dela entra uma que não estava no quadro.
export function receber(cidade = 'vila') {
  const m = listaDe(cidade), a = m.ativa;
  if (!a || !cumprida(LISTA[a.id], a.p)) return false;
  const fora = naLista(cidade).filter((id) => !m.quadro.includes(id));
  if (fora.length) m.quadro[m.quadro.indexOf(a.id)] = fora[Math.floor(sorte() * fora.length)];
  m.ativa = null;
  premiar(LISTA[a.id]);
  salvar();
  return true;
}
const cidadeDe = (quem) => Object.keys(CIDADES).find((c) => CIDADES[c].moradores[quem]);
const tomada = (quem) => { const c = cidadeDe(quem); return !!c && bandosEm(c).length > 0; }; // com a cidade tomada, ninguém dela pede nada
export const entregue = (id) => !!jogo.missoes.pessoas[id]?.feita;
// A missão que falta entregar para chegar à etapa em que se está (a primeira da fila dela), ou null.
export function faltaMissao() {
  let id = ETAPAS[jogo.etapa]?.requer;
  if (!id || entregue(id)) return null;
  while (MISSOES[id].requer && !entregue(MISSOES[id].requer)) id = MISSOES[id].requer;
  return id;
}
// O que este morador tem a tratar agora: { id, tipo: 'entrega' | 'passo' | 'pede', falas }, ou null.
export function missaoCom(quem) {
  const achados = Object.entries(MISSOES).flatMap(([id, m]) => {
    const s = jogo.missoes.pessoas[id];
    if (s?.feita) return [];
    if (!s) return m.quem === quem && jogo.brasas >= m.brasas && jogo.etapa >= (m.etapa ?? 0) && (!m.requer || entregue(m.requer)) && !tomada(quem) ? [{ id, tipo: 'pede', falas: m.pede }] : [];
    if (m.traz && jogo.brasas < m.brasas) return []; // salvo mexido: ninguém entra antes da hora
    const muda = jogo.brasas >= 3 ? m.tresBrasas : null;
    if (m.quem === quem && cumprida(m, s.p)) return [{ id, tipo: 'entrega', falas: muda?.entrega ?? m.entrega }];
    const passo = m.passos?.[s.p.passo ?? 0];
    return passo?.[0] === quem ? [{ id, tipo: 'passo', falas: muda?.[quem] ?? passo[1] }] : [];
  });
  const achado = ['entrega', 'passo', 'pede'].map((t) => achados.find((a) => a.tipo === t)).find(Boolean);
  return achado ? { ...achado, quem } : null;
}
// O que diz, com a missão em curso, quem ainda não tem o que tratar e não é morador (heróis que chegam depois).
export function repeteDe(quem) {
  const [id, m] = Object.entries(MISSOES).find(([, x]) => x.quem === quem && x.repete);
  return m.repete[jogo.missoes.pessoas[id]?.p.passo ?? 0];
}
// Depois da conversa: aceita, avança ou entrega. Na entrega devolve { xp, moedas }.
export function tratar({ id, tipo, quem }) {
  const m = MISSOES[id], { pessoas } = jogo.missoes;
  if (tipo === 'pede') pessoas[id] = { p: {}, feita: false };
  else if (tipo === 'passo') pessoas[id].p = somar(m, pessoas[id].p, { passo: 1 });
  else { pessoas[id].feita = true; premiar(m); if (m.traz) chegar(m.traz); }
  salvar();
  feito('tratar', { quem, id, tipo });
  return tipo === 'entrega' ? { xp: m.xp, moedas: m.moedas } : null;
}
// As que estão em curso: [{ nome, feito, total, quem, de }], as das listas primeiro. `quem` pediu e a cidade `de` onde está; a da lista é de quem cuida dela.
// Com `cidade`, as dela vêm antes das outras.
export function emCurso(cidade) {
  const ver = (m, p, de, quem = m.quem) => ({ nome: m.nome, feito: feitoDe(m, p), total: totalDe(m), quem, de });
  const daLista = (c) => Object.keys(LOJAS).find((q) => LOJAS[q].missoes && LOJAS[q].cidade === c);
  const todas = [...listas().flatMap(({ ativa: a }) => (a ? [ver(LISTA[a.id], a.p, cidadeDaLista(a.id), daLista(cidadeDaLista(a.id)))] : [])),
    ...Object.entries(jogo.missoes.pessoas).filter(([, s]) => !s.feita).map(([id, s]) => ver(MISSOES[id], s.p, cidadeDe(MISSOES[id].quem) ?? Object.keys(CIDADES).find((c) => CIDADES[c].chega?.quem === MISSOES[id].quem)))]; // sem casa: quem espera na praça
  return cidade ? todas.sort((a, b) => (b.de === cidade) - (a.de === cidade)) : todas;
}
function contarMissoes(v) {
  for (const { ativa: a } of listas()) if (a) a.p = somar(LISTA[a.id], a.p, LISTA[a.id].conta(v));
  for (const [id, s] of Object.entries(jogo.missoes.pessoas)) if (!s.feita) s.p = somar(MISSOES[id], s.p, MISSOES[id].conta(v));
}

// Abre um baú do mapa, uma vez só. O item já fica guardado, mesmo que o jogador feche antes de a animação acabar.
export function abrirBau(n, tipo) {
  if (jogo.baus.includes(n)) return null;
  const item = sortearItem(BAU[tipo].minimo, jogo.grupo);
  jogo.baus.push(n);
  guardar(item);
  salvar();
  return item;
}

// Quanto rende o golpe de um herói neste monstro, com as fraquezas que o jogador já revelou.
export const rende = (tex, tipo, parte) => rendimento(jogo.abates, tex, tipo, parte);
// Soma os derrotados; devolve as fraquezas que acabaram de ser reveladas e se saiu um Dano Mestre.
function contarAbates(inimigos = []) {
  const antes = { ...jogo.abates };
  for (const m of inimigos) jogo.abates[m] = (jogo.abates[m] ?? 0) + 1;
  const fraquezas = [...new Set(inimigos)].flatMap((tex) => reveladas(jogo.abates, tex).slice(reveladas(antes, tex).length).map((fraco) => ({ tex, fraco })));
  return { fraquezas, mestre: mestres(jogo.abates) > mestres(antes) ? mestres(jogo.abates) : 0 };
}

// Cada um de pé ganha a experiência inteira; quem está caído, nada. Quem sobe de nível fica cheio; quem está abaixo de `maior` ganha em dobro.
function darXp(herois, xp, maior) {
  const lutadores = herois.map((u) => {
    const antes = jogo.xp[u.cls], mais = u.vivo ? xp * (nivelDe(antes) < maior ? 2 : 1) : 0;
    if (!ganharXp(u.cls, mais)) { jogo.vida[u.cls] = u.vivo ? u.vida : Math.max(1, Math.round(u.max * VIDA_CAIDO)); jogo.mp[u.cls] = u.mp; }
    return { cls: u.cls, vivo: u.vivo, antes, depois: jogo.xp[u.cls] };
  });
  guardarEfeitos(herois);
  andado = 0;
  return lutadores;
}

// A defesa vencida: o prêmio sai da tabela e do ataque guardado, e nada do que vem com a luta vale. Não mexe na etapa, nas brasas,
// na Infestação, nas missões nem nos capitães, e não conta para a contagem de elite.
function vencerDefesa(regiao, herois) {
  const luta = lutaDaDefesa(regiao), ganho = { item: null, pocao: null, bau: null, moedas: 0 };
  if (!luta) { delete jogo.luta; salvar(); return { xp: 0, ...ganho, herois: [], fraquezas: [], mestre: 0 }; }
  const maior = nivelDoGrupo(herois.length ? herois.map((u) => u.cls) : jogo.grupo);
  ganho.moedas = luta.premiados.reduce((n, m) => n + INIMIGOS[m].moedas, POSTOS[regiao].defesa.moedas);
  jogo.moedas = Math.min(999999, jogo.moedas + ganho.moedas);
  for (const b of Object.values(BANCAS)) if (jogo[b].resta > 0) jogo[b].resta -= 1;
  for (const t of luta.inimigos) {
    const pedra = quedaDaPedra(t, sorteio.pedra);
    if (pedra) { ganho.runa = pedra; jogo.runas[pedra] = Math.min(99, jogo.runas[pedra] + 1); }
  }
  const lutadores = darXp(herois, luta.xp, maior);
  Object.assign(ganho, contarAbates(luta.inimigos.map(baseDe)));
  if (sorte() < DROP.item) { ganho.item = sortearItem(undefined, jogo.grupo); guardar(ganho.item); }
  const grande = encerrarAtaque(regiao, true);
  contarNosPostos(true);
  if (grande) derrubarTime(regiao); // depois de contar: a própria defesa não vale para a volta deles
  delete jogo.luta;
  salvar();
  return { xp: luta.xp, ...ganho, herois: lutadores };
}

// Aplica a vitória e devolve o que mostrar na tela de resultado. Tudo o que caiu já está guardado.
// Luta solta não avança a história e sorteia item, poção e baú; a da história dá o `item` marcado nela.
// `herois`: como terminaram a luta; `derrotados`: os monstros que caíram, para as moedas (no chefe, não vêm da luta).
export function vencer(luta, { herois = [], derrotados = luta.inimigos ?? [] } = {}) {
  if (luta.defesa !== undefined) return vencerDefesa(luta.defesa, herois); // ramo próprio: a defesa nunca avança a história
  let { xp, item, solta, inimigos, brasa, bando, torre, visita, regiao, capitao } = luta;
  if (!solta && !torre && jogo.luta?.mais) xp = Math.round(xp * fatorDoChefe(ETAPAS[jogo.etapa].chefe.tex, jogo.luta.mais)); // chefe da Mina na Infestação
  const ganho = { item: null, pocao: null, bau: null }; // bau: { tipo, item }
  const maior = nivelDoGrupo(herois.length ? herois.map((u) => u.cls) : jogo.grupo); // o de antes da luta: quem está abaixo dele ganha em dobro
  const forca = forcaDoCapitao({ capitao }); // contra capitão, as moedas crescem como a XP (que já vem na luta)
  ganho.moedas = derrotados.reduce((n, m) => n + Math.round(INIMIGOS[m].moedas * forca), 0);
  jogo.moedas += ganho.moedas;
  for (const b of Object.values(BANCAS)) if (jogo[b].resta > 0) jogo[b].resta -= 1;
  const bases = inimigos?.map(baseDe); // para missões e abates, o elite é o monstro base
  if (inimigos) {
    jogo.elites = contarVitoria(jogo.elites, regiaoDe(inimigos), inimigos.some((t) => INIMIGOS[t].elite));
    for (const t of inimigos) { // cada elite vencido pode deixar a pedra dele
      const pedra = (capitao && INIMIGOS[t].pedra) || quedaDaPedra(t, sorteio.pedra); // o Elite Superior solta sempre
      if (pedra) { ganho.runa = pedra; jogo.runas[pedra] = Math.min(99, jogo.runas[pedra] + 1); }
    }
  }
  // para as missões, o visitante da Infestação é o monstro que ele substituiu: com o grupo misturado, a da primeira folha não fecharia
  contarMissoes({ solta: !!solta, n: bando ? undefined : jogo.luta?.solta?.n, inimigos: bases?.map((t, i) => (visita?.i === i ? visita.era : t)) ?? [], elites: (inimigos ?? []).filter((t) => INIMIGOS[t].elite), dePe: herois.length > 0 && herois.every((u) => u.vivo), feitos });
  const lutadores = darXp(herois, xp, maior);
  Object.assign(ganho, contarAbates(bases));
  if (solta) {
    // de onde é a luta, para o nível do que cai: a região com nível ou a Mina (o visitante conta como o monstro que ele substituiu)
    const daMina = regiaoDe(inimigos?.map((t, i) => (visita?.i === i ? visita.era : t))) === EMBOSCADA.regiao.mina;
    const queda = regiao ?? (daMina ? 'mina' : null);
    if (sorte() < DROP.item) ganho.item = sortearItem(undefined, jogo.grupo, queda);
    if (sorte() < DROP.pocao) ganho.pocao = sortearPocao();
    // o último bando de uma cidade deixa um baú de ferro, no lugar do sorteio
    let tipo = sorte() < DROP.bau ? sortearBau() : null;
    if (bando && bandosEm(bando.cidade).some((b) => b.i === bando.n)) {
      (jogo.bandos[bando.cidade] ??= []).push(bando.n);
      if (!bandosEm(bando.cidade).length) tipo = 'bau-ferro';
    }
    if (tipo) ganho.bau = { tipo, item: sortearItem(BAU[tipo].minimo, jogo.grupo, queda) };
  } else if (torre) { // fora da história: não avança a etapa, e o baú de ferro é certo
    jogo.torre = 'caida';
    ganho.bau = { tipo: 'bau-ferro', item: sortearItem(BAU['bau-ferro'].minimo, jogo.grupo) };
  } else {
    jogo.etapa += 1;
    if (jogo.etapa >= ETAPA_POS_MINA && jogo.infesta !== 'vencida') jogo.infesta = jogo.infesta === 'ligada' ? 'vencida' : 'acabada';
    if (brasa) jogo.brasas = Math.max(jogo.brasas, brasa);
    if (item) ganho.item = { id: item, r: 'comum' };
  }
  if (ganho.item) guardar(ganho.item);
  if (ganho.bau) guardar(ganho.bau.item);
  if (ganho.pocao) jogo.pocoes[ganho.pocao] = Math.min(99, jogo.pocoes[ganho.pocao] + 1);
  if (capitao) jogo.capitaes = jogo.capitaes.filter((c) => !mesmoCapitao(c, capitao));
  contarNosPostos(false);
  delete jogo.luta;
  salvar();
  return { xp, ...ganho, herois: lutadores };
}

// ---- servidor (servidor/regras.mjs) ----
// O que fica só na memória, fora do jogo salvo: o servidor guarda com a conta e repõe entre um pedido e outro.
export const lerMemoria = () => ({ feitos: { ...feitos }, andado, semLuta });
export function reporMemoria(m) { feitos = { ...m?.feitos }; andado = m?.andado ?? 0; semLuta = m?.semLuta ?? 0; }
