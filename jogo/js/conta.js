// Conta: cada ato vira uma operação numerada, guardada no aparelho até o servidor confirmar. O reenvio repete o mesmo `n` e `id`, e por isso
// nada se perde nem se paga duas vezes. Com a conta, o que vale é o servidor. Sem conta, nada daqui faz pedido nenhum.
// A tela fica em telas-conta.js, que se inscreve em `ui`. A sessão é um cookie que o script não lê: nada de senha nem sessão guardada aqui.
import { jogo, gancho, trazer, continuar, comecarNovo, lerArquivo, lerMemoria } from './progresso.js';
import { MAGIAS, nivelDe } from './dados.js';
import { antes } from './interface.js';

const ESTADO = 'forja-conta'; // { apelido, dono, filas: { apelido: { n, ops } } }
const PRAZO = 12000, NOVA_TENTATIVA = 4000, JUNTAR = 300; // ms
const SORTEIAM = new Set(['talvezElite', 'vencer', 'abrirBau', 'abrirBanca', 'receber']); // cada um fecha o lote
const LOTE = { ops: 100, bytes: 60000 };
// o que o servidor aceita contar de uma luta (regras.mjs, TETO_FEITOS); `pocoes` ele conta sozinho
const TETO_FEITOS = { nucleo: 30, aparos: 40, saltos: 10, quebrados: 12 };
export const TEXTOS = {
  premio: 'Sem conexão. Seu prêmio está guardado.',
  fora: 'Sem conexão. Com a conta aberta, o jogo precisa de internet.',
  outro: 'Sua conta foi usada em outro aparelho. O progresso foi atualizado.',
  entre: 'Entre na sua conta',
};

export const ui = { bloquear() {}, aviso() {}, semAviso() {}, levar() {}, paraTitulo() {}, renovarTitulo() {}, entrar() {}, lutando: () => false };

function ler() {
  try {
    const e = JSON.parse(localStorage.getItem(ESTADO));
    if (e && typeof e.filas === 'object' && e.filas) return e;
  } catch { /* sem armazenamento ou estragado */ }
  return { apelido: null, filas: {} };
}
const est = ler();
function gravar() { try { localStorage.setItem(ESTADO, JSON.stringify(est)); } catch { /* sem armazenamento: a fila vale enquanto a página */ } }
export const apelido = () => (typeof est.apelido === 'string' ? est.apelido : null);
const fila = () => {
  if (!Object.hasOwn(est.filas, est.apelido)) est.filas[est.apelido] = { n: null, ops: [] };
  return est.filas[est.apelido];
};

// ---- um pedido ao servidor ----
export class SemRede extends Error {}
export async function api(rota, corpo) {
  const corte = new AbortController(), prazo = setTimeout(() => corte.abort(), PRAZO);
  let r, dados = null;
  try {
    r = await fetch(`/api/${rota}`, { cache: 'no-store', signal: corte.signal,
      ...(corpo && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) }) });
    try { dados = await r.json(); } catch { if (r.ok) throw new SemRede(); } // resposta cortada
  } catch { throw new SemRede(); } finally { clearTimeout(prazo); }
  if (r.status >= 500 && r.status !== 503) throw new SemRede();
  return { status: r.status, ok: r.ok, dados, detalhe: typeof dados?.detail === 'string' ? dados.detail : null, espera: Number(r.headers.get('retry-after')) || 0 };
}
class Espera extends Error {
  constructor(ms, texto, botao = true) { super('espera'); Object.assign(this, { ms, texto, botao }); }
}
class SemSessao extends Error {}
function conferir(r) {
  if (r.status === 401) throw new SemSessao();
  if (r.status === 429) throw new Espera((r.espera || 60) * 1000, r.detalhe, false);
  if (!r.ok) throw new Espera((r.espera || 2) * 1000, r.detalhe);
  return r.dados;
}

// ---- a fila ----
// Como o herói saiu da luta, só com o que o servidor aceita.
function fimDoHeroi(u) {
  const entre = (v, max) => Math.max(0, Math.min(max, Math.round(v)));
  const efeitos = Object.fromEntries(Object.entries(u.efeitos ?? {}).filter(([id, t]) => Object.hasOwn(MAGIAS, id) && Number.isInteger(t) && t > 0 && t <= MAGIAS[id].turnos));
  return { cls: u.cls, vivo: !!u.vivo, vida: entre(u.vida, u.max), mp: entre(u.mp, u.mpMax), efeitos };
}
function porNaFila(ato, dados) {
  const f = fila(), limpo = dados.herois ? { ...dados, herois: dados.herois.map(fimDoHeroi) } : dados;
  const op = { n: (f.ops.at(-1)?.n ?? f.n ?? 0) + 1, id: crypto.randomUUID(), ato, dados: JSON.parse(JSON.stringify(limpo)) };
  f.ops.push(op);
  gravar();
  return op;
}
let marcado = null;
function anotar(ato, dados) {
  porNaFila(ato, dados);
  acordar();
  clearTimeout(marcado);
  marcado = setTimeout(rodar, JUNTAR);
}
function lote(ops) {
  let fim = ops.findIndex((o) => SORTEIAM.has(o.ato));
  if (fim < 0) fim = ops.length - 1;
  else if (ops[fim].ato === 'talvezElite' && ops[fim + 1]?.ato === 'fotografarLuta' && JSON.stringify(ops[fim].dados) === JSON.stringify(ops[fim + 1].dados)) fim++;
  const l = ops.slice(0, Math.min(fim + 1, LOTE.ops));
  while (l.length > 1 && new Blob([JSON.stringify({ ops: l })]).size > LOTE.bytes) l.pop();
  return l;
}

// ---- o motor: um pedido por vez, até não sobrar nada ----
let rodando = null, acordar = () => {};
let conferirSessao = false, baixarJa = null; // 'sempre' (carrega o do servidor) ou 'mudou' (só se outro aparelho andou)
let importavel = false, perguntando = false, avisoDepois = null, semSessao = false, falhas = 0, cedo = 0;
const esperando = [], respostas = new Map(); // quem espera o resultado de um ato
const dormir = (ms) => new Promise((ok) => {
  const t = setTimeout(ok, ms);
  acordar = () => { clearTimeout(t); acordar = () => {}; ok(); };
});

function rodar() {
  if (!rodando && apelido() && !semSessao) rodando = motor().finally(() => { rodando = null; });
  return rodando ?? Promise.resolve();
}

async function motor() {
  while (apelido()) {
    try {
      if (conferirSessao) {
        const eu = conferir(await api('conta'));
        if (eu.apelido !== apelido()) throw new SemSessao(); // o link de outra conta trocou o cookie: a fila não vai para ela
        conferirSessao = false;
      } else if (fila().ops.length) await mandar();
      else if (baixarJa) await baixar();
      else break;
      falhas = 0;
    } catch (e) {
      if (e instanceof SemSessao) { pedirEntrada(); return; }
      await falhou(e);
    }
  }
  if (!apelido()) return;
  ui.semAviso();
  if (avisoDepois) {
    const texto = avisoDepois;
    avisoDepois = null;
    ui.bloquear(false);
    ui.aviso(texto, [['Continuar', () => { ui.semAviso(); ui.paraTitulo(); }]]);
    return;
  }
  if (importavel && gancho.doAparelho()) {
    ui.bloquear(false);
    if (!perguntando) { perguntando = true; ui.levar(); }
    return;
  }
  ui.bloquear(false);
  for (let i = esperando.length - 1; i >= 0; i--) {
    const { ids, ok } = esperando[i];
    if (!ids.every((id) => respostas.has(id))) continue;
    esperando.splice(i, 1);
    ok(ids.map((id) => respostas.get(id)));
  }
  respostas.clear();
}

async function falhou(e) {
  // no meio da luta ela segue: o aviso só aparece no prêmio ou fora dela
  const premio = fila().ops.some((o) => o.ato === 'vencer'), mostra = premio || !ui.lutando();
  const denovo = [['Tentar de novo', () => acordar()]];
  if (e instanceof Espera) {
    falhas++;
    if (mostra && e.texto && (!e.botao || falhas > 3)) ui.aviso(e.texto, e.botao ? denovo : []);
    await dormir(e.ms);
    return;
  }
  if (!(e instanceof SemRede)) console.error(e);
  if (mostra) ui.aviso(premio ? TEXTOS.premio : TEXTOS.fora, denovo); else ui.semAviso();
  await dormir(NOVA_TENTATIVA);
}

// Fechou a tela de entrar sem entrar: o aviso volta, senão o jogo seguiria sem mandar nada.
export function cobrarEntrada() { if (semSessao) pedirEntrada(); }
export function pedirEntrada() {
  semSessao = true;
  ui.bloquear(false);
  ui.aviso(TEXTOS.entre, [['Entrar', () => ui.entrar()], ['Sair', () => desligar()]]);
}

async function mandar() {
  const f = fila(), l = lote(f.ops), r = await api('jogo/atos', { ops: l });
  if (r.ok) {
    const { n, resultados, resumo, salvo } = r.dados;
    cedo = 0;
    f.n = n;
    f.ops = f.ops.filter((o) => o.n > n);
    gravar();
    for (const x of resultados) {
      const op = l.find((o) => o.n === x.n);
      if (op) respostas.set(op.id, x.resultado);
    }
    // o do servidor vale; com ato novo na fila, ele é buscado depois que ela esvaziar
    if (salvo) { if (f.ops.length) baixarJa = 'sempre'; else aplicar(salvo); } else if (!f.ops.length && !ui.lutando() && diferente(resumo)) baixarJa = 'sempre';
    return;
  }
  if (r.status === 409) { // `n` usado por outro aparelho, ou o servidor está atrás do que a fila supõe
    descartar(r.dados.n >= l[0].n - 1 ? TEXTOS.outro : null);
    return;
  }
  if (r.status === 422 && r.dados?.motivo === 'rapido' && ++cedo < 5) throw new Espera(1000, null); // a luta acabou antes da duração mínima
  if ([403, 413, 415, 422].includes(r.status)) { descartar(r.detalhe); return; }
  conferir(r);
}
// O que está na fila não vale: larga tudo, carrega o do servidor e, com `texto`, avisa.
function descartar(texto) {
  const f = fila();
  f.ops = [];
  f.n = null;
  gravar();
  esperando.length = 0; // a cena que esperava sai com o "Continuar" do aviso
  respostas.clear();
  baixarJa = 'sempre';
  if (texto) avisoDepois = texto; else ui.paraTitulo();
}

function diferente(resumo) {
  const xp = Object.values(jogo.xp);
  const meu = { xp: xp.reduce((a, b) => a + b, 0), nivel: nivelDe(Math.max(...xp)), brasas: jogo.brasas, moedas: jogo.moedas, etapa: jogo.etapa };
  return Object.entries(meu).some(([k, v]) => resumo[k] !== v);
}
function aplicar(salvo) {
  const d = lerArquivo(JSON.stringify(salvo ?? { versao: 5 })); // conta sem progresso é um jogo novo
  if (d) trazer(d);
}
async function baixar() {
  const d = conferir(await api('jogo/abrir', {})), f = fila(), andou = f.n !== null && d.n > f.n;
  if (f.ops.length) return;
  if (baixarJa === 'sempre' || d.n !== f.n) aplicar(d.salvo);
  if (andou && !avisoDepois) avisoDepois = TEXTOS.outro;
  f.n = d.n;
  importavel = d.importacao_disponivel;
  baixarJa = null;
  gravar();
  ui.renovarTitulo();
}

// Manda os atos e espera os resultados. Se o servidor recusar ou a conta for usada em outro lugar, a promessa não volta: a cena sai pelo aviso.
export function pedir(...atos) {
  const ids = atos.map(([ato, dados]) => porNaFila(ato, dados).id);
  return new Promise((ok) => {
    esperando.push({ ids, ok });
    ui.bloquear(true);
    acordar();
    rodar();
  });
}

function sincronizar(modo) {
  if (!apelido()) return Promise.resolve();
  conferirSessao = true;
  if (baixarJa !== 'sempre') baixarJa = modo;
  if (modo === 'sempre') ui.bloquear(true);
  acordar();
  return rodar();
}

// ---- entrar e sair ----
function ligar() {
  if (est.dono !== est.apelido) { gancho.largar(); est.dono = est.apelido; gravar(); }
  gancho.conta = true;
  gancho.ato = anotar;
  continuar();
}
function desligar() {
  est.apelido = null;
  gravar();
  gancho.conta = false;
  gancho.ato = null;
  gancho.largar();
  continuar();
  esperando.length = 0;
  respostas.clear();
  [conferirSessao, baixarJa, importavel, perguntando, avisoDepois, semSessao] = [false, null, false, false, null, false];
  acordar();
  ui.semAviso();
  ui.bloquear(false);
  ui.paraTitulo();
}

export async function entrar(email, senha) {
  const r = await api('conta/entrar', { email, senha });
  if (!r.ok) return r;
  if (apelido() && apelido() !== r.dados.apelido) { // outra conta: quem esperava era da anterior
    esperando.length = 0;
    respostas.clear();
    ui.bloquear(false);
    ui.paraTitulo();
  }
  est.apelido = r.dados.apelido;
  if (!fila().ops.length) fila().n = null;
  gravar();
  semSessao = false;
  perguntando = false;
  ligar();
  ui.semAviso();
  ui.renovarTitulo();
  sincronizar('sempre');
  return r;
}
// Só sai depois de mandar o que falta: sair com prêmio na fila o deixaria para trás.
export async function sair() {
  if (fila().ops.length) await rodar();
  await api('conta/sair', {});
  desligar();
}
export async function apagar(senha) {
  const r = await api('conta/apagar', { senha });
  if (r.ok) {
    delete est.filas[apelido()];
    delete est.dono;
    desligar();
  } else if (r.status === 401) pedirEntrada();
  return r;
}

// ---- o progresso deste aparelho, uma vez só ----
export async function levar() {
  const salvo = gancho.doAparelho(), r = await api('salvo', { salvo });
  if (!r.ok && r.status !== 403) { // 403: já tinha entrado (a resposta se perdeu)
    if (r.status === 401) pedirEntrada();
    return r;
  }
  importavel = perguntando = false;
  baixarJa = 'sempre';
  ui.bloquear(true);
  rodar();
  return { ok: true };
}
export function doZero() {
  importavel = perguntando = false;
  ui.bloquear(true);
  comecarNovo(); // o primeiro ato gasta a importação
  rodar();
}

// ---- lutas ----
// Antes de abrir a cena: o servidor confere a luta e, nas soltas, sorteia o elite.
async function prepararLuta(cena, dados) {
  const s = dados.solta, retomada = !!jogo.luta;
  let luta;
  if (cena === 'Tatico') luta = { tipo: dados.chefe ? 'torre' : 'historia' };
  else if (!s) luta = { tipo: 'historia' };
  else if (s.bando) luta = { tipo: 'bando', cidade: dados.cidade, n: dados.n, ...(dados.onde && { onde: dados.onde }) };
  else if (s.emboscada) luta = retomada ? { tipo: 'emboscada' } : { tipo: 'emboscada', regiao: s.doMapa, monstros: s.inimigos };
  else luta = { tipo: 'solta', n: dados.n };
  if (!s || s.bando) {
    await pedir(['fotografarLuta', { luta }]);
    return dados;
  }
  const [pronta] = await pedir(['talvezElite', { luta }], ['fotografarLuta', { luta }]);
  return { ...dados, pronta };
}
antes.Turnos = (dados) => (gancho.conta ? prepararLuta('Turnos', dados) : null);
antes.Tatico = (dados) => (gancho.conta ? prepararLuta('Tatico', dados) : null);

export async function vencerNaConta({ herois, invocados }) {
  const feitos = Object.fromEntries(Object.entries(lerMemoria().feitos).filter(([k]) => Object.hasOwn(TETO_FEITOS, k)).map(([k, v]) => [k, Math.min(v, TETO_FEITOS[k])]));
  const [ganho] = await pedir(['vencer', { herois, feitos, ...(invocados !== undefined && { invocados }) }]);
  return ganho;
}

// ---- ao abrir o jogo ----
export function iniciar() {
  const conferirAoVoltar = () => { if (apelido() && !ui.lutando()) sincronizar('mudou'); };
  window.addEventListener('online', () => { acordar(); conferirAoVoltar(); });
  window.addEventListener('offline', conferirAoVoltar);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) conferirAoVoltar(); });
  sincronizar('sempre');
}
if (apelido()) ligar();
