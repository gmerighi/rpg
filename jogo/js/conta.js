// Conta: cada ato vira uma operação numerada, guardada no aparelho até o servidor confirmar. O reenvio repete o mesmo `n` e `id`, e por isso
// nada se perde nem se paga duas vezes. Com a conta, o que vale é o servidor. Sem conta, nada daqui faz pedido nenhum.
// A tela fica em telas-conta.js, que se inscreve em `ui`. A sessão é um cookie que o script não lê: nada de senha nem sessão guardada aqui.
// Duas regras: (1) toda resposta pertence a uma sessão desta página (`sessao`, que muda em ligar e desligar) e, se ela mudou enquanto se
// esperava, a resposta vai fora sem tocar em nada; (2) a fila é uma só por navegador: relida do aparelho antes de mudar, e com trava.
import { jogo, gancho, trazer, continuar, comecarNovo, lerArquivo, lerMemoria } from './progresso.js';
import { MAGIAS, nivelDe } from './dados.js';
import { antes } from './interface.js';

// { apelido, dono, encerrar, filas: { apelido: { n, ops, ver, res, perdidos } } }. `ver` muda quando entra ou se larga ato, para a outra aba saber
// que o jogo dela ficou velho; `res` guarda os últimos resultados, para a aba que pediu recebê-los mesmo que outra tenha enviado.
// `encerrar`: saiu sem rede, e a sessão ainda vale no servidor. Até encerrá-la, nenhum pedido leva o cookie e ninguém entra.
const ESTADO = 'forja-conta';
const TRAVA_FILA = 'forja-fila', TRAVA_ENVIO = 'forja-envio', TRAVA_SESSAO = 'forja-sessao', RESULTADOS = 20;
// entrar, sair e apagar mexem no cookie: um de cada vez. O prazo cobre os dois pedidos que entrar pode fazer.
const PRAZO_SESSAO = 30000, ESPERA_MAXIMA = 60000; // ms
const PRAZO = 12000, NOVA_TENTATIVA = 4000, JUNTAR = 300; // ms
const PRAZO_SAIR = 4000; // ms: rede que não responde nem cai não segura quem quer sair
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

// resposta de uma sessão que já acabou: a tela não faz nada com ela
export const VELHA = { ok: false, velha: true };

export const ui = { bloquear() {}, aviso() {}, semAviso() {}, termos() {}, semTermos() {}, fechar() {}, levar() {}, paraTitulo() {}, renovarTitulo() {}, mudouFora() {}, entrar() {}, lutando: () => false };

function ler() {
  try {
    const e = JSON.parse(localStorage.getItem(ESTADO));
    if (e && typeof e.filas === 'object' && e.filas) return e;
  } catch { /* sem armazenamento ou estragado */ }
  return { apelido: null, filas: {} };
}
let est = ler(), semDisco = false; // sem armazenamento (cheio, navegação privada), o que vale é a memória
function reler() {
  if (semDisco) return;
  if (meu && sumiu()) { // apagada à mão com o jogo aberto: é sair deste aparelho, e a fila que estava na memória volta a ser guardada
    est = { apelido: null, dono: est.dono, encerrar: true, filas: est.filas };
    gravar();
    queueMicrotask(saiuPorFora);
    return;
  }
  est = ler();
}
function sumiu() { try { return localStorage.getItem(ESTADO) === null; } catch { return false; } }
const pendente = () => !!(semDisco ? est : ler()).encerrar; // falta encerrar a sessão no servidor
function gravar() {
  try { localStorage.setItem(ESTADO, JSON.stringify(est)); semDisco = false; } catch { semDisco = true; }
}
let meu = typeof est.apelido === 'string' ? est.apelido : null; // a conta desta aba
let sessao = 0;
export const apelido = () => meu;
const filaVazia = () => ({ n: null, ops: [], ver: 0, res: {} });
const fila = (quem = meu) => {
  if (!Object.hasOwn(est.filas, quem)) est.filas[quem] = filaVazia();
  const f = est.filas[quem];
  f.ver ??= 0;
  f.res ??= {};
  return f;
};

// ---- as travas ----
// Uma aba por vez mexe na fila e outra trava para quem envia. Aba parada não prende: passado o prazo, a trava é tomada.
// Sem `navigator.locks` (Safari antes do 15.4) segue sem trava, como era: cada aba relê e grava por si.
async function comTrava(nome, prazo, fn) {
  if (!navigator.locks) return fn();
  let dentro = null;
  const feito = () => (dentro ??= Promise.resolve().then(fn));
  for (let tomar = false; ; ) {
    const corte = new AbortController(), t = tomar ? undefined : setTimeout(() => corte.abort(), prazo);
    try {
      return await navigator.locks.request(nome, tomar ? { steal: true } : { signal: corte.signal }, feito);
    } catch (e) {
      if (dentro) return dentro; // tomaram a trava no meio: o que já começou termina
      if (e.name !== 'AbortError') throw e;
      tomar = !tomar; // passou o prazo, toma; tomaram antes de começar, volta para a fila
    } finally { clearTimeout(t); }
  }
}
const porGravar = new Set(); // mudanças à espera da trava: se a página fechar, são gravadas na hora
function mexer(fn) {
  let fez = false;
  const aplicar = () => {
    if (fez) return;
    fez = true;
    porGravar.delete(aplicar);
    reler();
    fn();
  };
  porGravar.add(aplicar);
  return comTrava(TRAVA_FILA, 2000, aplicar);
}

// ---- um pedido ao servidor ----
export class SemRede extends Error {}
const voos = new Set(); // pedidos sem resposta: sair ou trocar de conta os aborta
export async function api(rota, corpo, espera = PRAZO) {
  const corte = new AbortController(), prazo = setTimeout(() => corte.abort(), espera);
  // com a saída pendente, só o próprio sair e o entrar (que encerra antes) usam o cookie
  const credentials = rota !== 'conta/sair' && rota !== 'conta/entrar' && pendente() ? 'omit' : 'same-origin';
  voos.add(corte);
  let r, dados = null;
  try {
    r = await fetch(`/api/${rota}`, { cache: 'no-store', credentials, signal: corte.signal,
      ...(corpo && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) }) });
    try { dados = await r.json(); } catch { if (r.ok) throw new SemRede(); } // resposta cortada
  } catch { throw new SemRede(); } finally { clearTimeout(prazo); voos.delete(corte); }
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
function montarOp(ato, dados) {
  const limpo = dados.herois ? { ...dados, herois: dados.herois.map(fimDoHeroi) } : dados;
  return { id: crypto.randomUUID(), ato, dados: JSON.parse(JSON.stringify(limpo)) };
}
let vista = 0, outra = false; // o `ver` que esta aba conhece, e se outra aba mexeu depois
function notar(f) {
  if (f.ver !== vista) { outra = true; vista = f.ver; }
}
function porNaFila(quem, ops) {
  return mexer(() => {
    if (!Object.hasOwn(est.filas, quem) && est.apelido !== quem) return; // conta apagada
    const f = fila(quem);
    if (quem === meu) notar(f);
    for (const op of ops) f.ops.push({ n: (f.ops.at(-1)?.n ?? f.n ?? 0) + 1, ...op });
    f.ver++;
    if (quem === meu) vista = f.ver;
    gravar();
  });
}
let marcado = null;
function anotar(ato, dados) {
  porNaFila(meu, [montarOp(ato, dados)]);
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
let importavel = false, perguntando = false, avisoDepois = null, continuando = false, semSessao = false, falhas = 0, cedo = 0;
let calado = false, alheio = false, saindo = false, semRede = false;
let termosNovos = null; // a versão que o servidor pede para aceitar; enquanto houver, o jogo fica parado
const esperando = []; // quem espera o resultado de um ato: { ids, ok, gravado }
const minhas = new Set(); // os atos que esta aba mesma viu confirmados (e de que já tem o progresso)
const dormir = (ms) => new Promise((ok) => {
  const t = setTimeout(ok, ms);
  acordar = () => { clearTimeout(t); acordar = () => {}; ok(); };
});

function rodar() {
  if (!rodando && meu && !semSessao) rodando = motor(sessao);
  return rodando ?? Promise.resolve();
}

async function motor(s) {
  try {
    while (s === sessao) {
      try {
        await mexer(() => { if (s === sessao) notar(fila()); });
        if (s !== sessao) return;
        if (!semDisco && est.apelido !== meu) { acompanhar(); return; }
        const f = fila();
        if (conferirSessao) {
          const r = await api('conta');
          if (s !== sessao) return;
          const eu = conferir(r);
          if (eu.apelido !== meu) throw new SemSessao(); // o link de outra conta trocou o cookie: a fila não vai para ela
          conferirSessao = false;
          termosNovos = eu.aceitar_termos ? eu.termos : null;
          if (!termosNovos) ui.semTermos();
        } else if (f.ops.length) await comTrava(TRAVA_ENVIO, PRAZO + 1000, () => mandar(s));
        else if (saindo || (outra && ui.lutando())) break; // no meio da luta, o que veio da outra aba espera
        else if (outra) { outra = false; alheio = true; baixarJa = 'sempre'; }
        else if (baixarJa) await comTrava(TRAVA_ENVIO, PRAZO + 1000, () => baixar(s));
        else if (esperando.some((w) => w.ids.every((id) => Object.hasOwn(f.res, id)) && !w.ids.every((id) => minhas.has(id)))) {
          // quem enviou foi outra aba: antes de entregar o resultado, traz o progresso
          for (const w of esperando) for (const id of w.ids) if (Object.hasOwn(f.res, id)) minhas.add(id);
          baixarJa = 'sempre';
        } else break;
        falhas = 0;
        semRede = false;
      } catch (e) {
        if (s !== sessao) return;
        if (saindo && e instanceof SemRede) break; // saindo sem rede: a fila fica guardada para quando a conta voltar
        if (e instanceof SemSessao) { pedirEntrada(); return; }
        await falhou(e);
      }
    }
    if (s !== sessao || saindo) return;
    entregar();
  } finally {
    if (s === sessao) rodando = null;
  }
}

// Fila vazia: mostra o que ficou para depois e devolve os resultados a quem espera.
function entregar() {
  if (!continuando) ui.semAviso();
  const f = fila(), livre = !esperando.length;
  for (let i = esperando.length - 1; i >= 0; i--) {
    const w = esperando[i];
    if (!w.gravado || w.ids.every((id) => Object.hasOwn(f.res, id) || f.ops.some((o) => o.id === id))) continue;
    esperando.splice(i, 1); // outra aba largou o ato: o mesmo fim que ele teria aqui
    const texto = f.perdidos?.ids.some((id) => w.ids.includes(id)) ? f.perdidos.texto : null;
    if (texto) avisoDepois = texto; else ui.paraTitulo();
  }
  if (avisoDepois) {
    const texto = avisoDepois;
    avisoDepois = null;
    continuando = true;
    ui.bloquear(false);
    ui.aviso(texto, [['Continuar', () => { continuando = false; ui.semAviso(); ui.paraTitulo(); }]]);
    return;
  }
  if (termosNovos && !ui.lutando()) { ui.bloquear(false); ui.termos(); return; }
  if (alheio) { alheio = false; if (livre) ui.mudouFora(); }
  if (importavel && gancho.doAparelho()) {
    ui.bloquear(false);
    if (!perguntando) { perguntando = true; ui.levar(); }
    return;
  }
  ui.bloquear(false);
  for (let i = esperando.length - 1; i >= 0; i--) {
    const { ids, ok, gravado } = esperando[i];
    if (!gravado || !ids.every((id) => Object.hasOwn(f.res, id))) continue;
    esperando.splice(i, 1);
    ok(ids.map((id) => f.res[id]));
  }
}

async function falhou(e) {
  // no meio da luta ela segue: o aviso só aparece no prêmio ou fora dela
  const premio = fila().ops.some((o) => o.ato === 'vencer'), mostra = premio || !ui.lutando();
  const denovo = [['Tentar de novo', () => acordar()]];
  semRede = e instanceof SemRede;
  if (e instanceof Espera) {
    falhas++;
    if (mostra && e.texto && (!e.botao || falhas > 3)) ui.aviso(e.texto, e.botao ? denovo : []);
    await dormir(e.ms);
    return;
  }
  if (!(e instanceof SemRede)) console.error(e);
  if (mostra) ui.aviso(premio ? TEXTOS.premio : TEXTOS.fora, [...denovo, ['Sair', () => sairDoAviso([])]]); else ui.semAviso();
  await dormir(NOVA_TENTATIVA);
}

// Fechou a tela de entrar sem entrar: o aviso volta, senão o jogo seguiria sem mandar nada.
export function cobrarEntrada() { if (semSessao) pedirEntrada(); }
export function pedirEntrada() {
  semSessao = true;
  ui.bloquear(false);
  const entrarDaqui = ['Entrar', () => ui.entrar()];
  ui.aviso(TEXTOS.entre, [entrarDaqui, ['Sair', () => sairDoAviso([entrarDaqui])]]);
}
// O "Sair" de um aviso. Recusado pelo servidor, o aviso passa a dizer por quê, com os botões de `volta`.
let indo = false;
async function sairDoAviso(volta) {
  if (indo) return;
  indo = true;
  let r;
  try { r = await sair(); } finally { indo = false; }
  if (!r.ok && !r.velha) ui.aviso(r.detalhe, [['Tentar de novo', () => sairDoAviso(volta)], ...volta]);
}

async function mandar(s) {
  await mexer(() => {});
  if (s !== sessao || (!semDisco && est.apelido !== meu)) return; // outra aba saiu: o motor vê na volta
  const l = lote(fila().ops);
  if (!l.length) return;
  const r = await api('jogo/atos', { ops: l });
  if (s !== sessao) return;
  if (r.ok) {
    const { n, resultados, resumo, salvo } = r.dados;
    cedo = 0;
    await mexer(() => {
      if (s !== sessao) return;
      const f = fila();
      notar(f);
      f.n = Math.max(f.n ?? 0, n);
      f.ops = f.ops.filter((o) => o.n > n);
      for (const x of resultados) {
        const op = l.find((o) => o.n === x.n);
        if (op) { f.res[op.id] = x.resultado ?? null; minhas.add(op.id); }
      }
      f.res = Object.fromEntries(Object.entries(f.res).slice(-RESULTADOS));
      gravar();
      // o do servidor vale; com ato novo na fila, ele é buscado depois que ela esvaziar
      if (salvo) { if (f.ops.length || (outra && ui.lutando())) baixarJa = 'sempre'; else aplicar(salvo); } else if (!f.ops.length && !ui.lutando() && diferente(resumo)) baixarJa = 'sempre';
    });
    return;
  }
  if (r.status === 409) { // `n` usado por outro aparelho, ou o servidor está atrás do que a fila supõe
    await descartar(s, r.dados.n >= l[0].n - 1 ? TEXTOS.outro : null, r.dados.n);
    return;
  }
  if (r.status === 422 && r.dados?.motivo === 'rapido' && ++cedo < 5) throw new Espera(1000, null); // a luta acabou antes da duração mínima
  if ([403, 413, 415, 422].includes(r.status)) { await descartar(s, r.detalhe); return; }
  conferir(r);
}
// O que está na fila não vale: larga tudo, carrega o do servidor e, com `texto`, avisa. `n`: até onde o servidor diz que foi.
async function descartar(s, texto, n) {
  await mexer(() => {
    if (s !== sessao) return;
    const f = fila();
    f.perdidos = { ids: f.ops.map((o) => o.id), texto };
    f.ops = [];
    if (n !== undefined) f.n = n;
    vista = ++f.ver;
    gravar();
    esperando.length = 0; // a cena que esperava sai com o "Continuar" do aviso
    baixarJa = 'sempre';
    calado = true;
    if (texto) avisoDepois = texto; else ui.paraTitulo();
  });
}

function diferente(resumo) {
  const xp = Object.values(jogo.xp);
  const meus = { xp: xp.reduce((a, b) => a + b, 0), nivel: nivelDe(Math.max(...xp)), brasas: jogo.brasas, moedas: jogo.moedas, etapa: jogo.etapa };
  return Object.entries(meus).some(([k, v]) => resumo[k] !== v);
}
function aplicar(salvo) {
  const d = lerArquivo(JSON.stringify(salvo ?? { versao: 6 })); // conta sem progresso é um jogo novo
  if (d) trazer(d);
}
async function baixar(s) {
  const r = await api('jogo/abrir', {});
  if (s !== sessao) return;
  const d = conferir(r);
  await mexer(() => {
    if (s !== sessao) return;
    const f = fila(), andou = !calado && f.n !== null && d.n > f.n;
    notar(f);
    if (f.ops.length) return;
    outra = calado = false;
    if (baixarJa === 'sempre' || d.n !== f.n) aplicar(d.salvo);
    if (andou && !avisoDepois) avisoDepois = TEXTOS.outro;
    f.n = d.n;
    importavel = d.importacao_disponivel;
    baixarJa = null;
    gravar();
    ui.renovarTitulo();
  });
}

// Manda os atos e espera os resultados. Se o servidor recusar ou a conta for usada em outro lugar, a promessa não volta: a cena sai pelo aviso.
export function pedir(...atos) {
  const s = sessao, ops = atos.map(([ato, dados]) => montarOp(ato, dados)), w = { ids: ops.map((o) => o.id), gravado: false };
  return new Promise((ok) => {
    w.ok = ok;
    esperando.push(w);
    ui.bloquear(true);
    porNaFila(meu, ops).then(() => {
      w.gravado = true;
      if (s !== sessao) return;
      acordar();
      rodar();
    });
  });
}

function sincronizar(modo) {
  if (!meu) return Promise.resolve();
  conferirSessao = true;
  if (baixarJa !== 'sempre') baixarJa = modo;
  if (modo === 'sempre') ui.bloquear(true);
  acordar();
  return rodar();
}

// ---- entrar e sair ----
function virar() { // a sessão da página muda: o que foi pedido antes não vale mais
  sessao++;
  voos.forEach((c) => c.abort());
  rodando = null;
  acordar();
}
function ligar(quem) {
  virar();
  meu = quem;
  reler();
  vista = fila().ver;
  outra = alheio = false;
  if (est.dono !== quem) { gancho.largar(); est.dono = quem; gravar(); }
  gancho.conta = true;
  gancho.ato = anotar;
  continuar();
}
function esquecerEspera() {
  esperando.length = 0;
  minhas.clear();
  termosNovos = null;
  ui.semTermos();
  [conferirSessao, baixarJa, importavel, perguntando, avisoDepois, continuando, semSessao, calado] = [false, null, false, false, null, false, false, false];
}
// Só mexe nesta aba; quem grava que a conta saiu é quem chama.
function desligar() {
  virar();
  meu = null;
  gancho.conta = false;
  gancho.ato = null;
  gancho.largar();
  continuar();
  esquecerEspera();
  ui.semAviso();
  ui.bloquear(false);
  ui.paraTitulo();
}
// Outra aba do mesmo navegador mexeu na conta.
function acompanhar() {
  if (!meu || semDisco) return;
  reler();
  const d = est, quem = typeof d.apelido === 'string' ? d.apelido : null;
  if (quem !== meu) {
    if (!quem) { saiuPorFora(); return; }
    esquecerEspera();
    ligar(quem);
    ui.semAviso();
    ui.bloquear(false);
    ui.paraTitulo();
    sincronizar('sempre');
    return;
  }
  const f = d.filas[meu];
  if (f && (f.ops.length || (f.ver ?? 0) !== vista || esperando.length)) rodar();
}

// A conta saiu sem ser por um botão desta aba (outra aba, ou o armazenamento apagado).
function saiuPorFora() {
  if (!meu) return;
  desligar();
  cuidarPendente();
}

// ---- a sessão que ficou por encerrar ----
// Só dentro da trava da sessão: assim um sair atrasado nunca derruba a sessão de quem entrou depois.
async function fecharPendente() {
  if (!pendente()) return { ok: true };
  const r = await api('conta/sair', {});
  if (!r.ok && r.status !== 401) return r;
  await mexer(() => { delete est.encerrar; gravar(); });
  return { ok: true };
}
let tentativa = null, intervalo = NOVA_TENTATIVA;
function cuidarPendente() {
  clearTimeout(tentativa);
  if (!pendente()) { intervalo = NOVA_TENTATIVA; return; }
  comTrava(TRAVA_SESSAO, PRAZO_SESSAO, fecharPendente).catch(() => ({ ok: false })).then((r) => {
    if (r.ok) { intervalo = NOVA_TENTATIVA; return; }
    clearTimeout(tentativa);
    tentativa = setTimeout(cuidarPendente, intervalo); // espaçando: 4 s, 8 s, até um minuto
    intervalo = Math.min(intervalo * 2, ESPERA_MAXIMA);
  });
}

export function entrar(email, senha) {
  const s = sessao;
  return comTrava(TRAVA_SESSAO, PRAZO_SESSAO, async () => {
    if (s !== sessao) return VELHA;
    const antiga = await fecharPendente(); // primeiro a que ficou: sem encerrá-la, não entra
    if (!antiga.ok) return antiga;
    const r = await api('conta/entrar', { email, senha });
    if (s !== sessao) return VELHA;
    if (!r.ok) return r;
    const quem = r.dados.apelido;
    await mexer(() => {
      if (s !== sessao) return;
      est.apelido = quem;
      delete est.encerrar;
      fila(quem);
      gravar();
    });
    if (s !== sessao) return VELHA;
    if (meu && meu !== quem) { // outra conta: quem esperava era da anterior
      esquecerEspera();
      ui.bloquear(false);
      ui.paraTitulo();
    }
    semSessao = perguntando = false;
    calado = true;
    ligar(quem);
    ui.semAviso();
    ui.renovarTitulo();
    sincronizar('sempre');
    return r;
  });
}
// Com rede, a conta só se desliga no aparelho depois de o servidor encerrar a sessão (ou dizer que ela já não existe). Sem rede,
// desliga na hora e fica gravado que falta encerrar; a fila daquele apelido fica guardada até ele entrar de novo.
export async function sair() {
  const s = sessao;
  if (!meu) return VELHA;
  if (fila().ops.length) { // antes de sair, manda o que falta
    saindo = true;
    if (semRede) acordar();
    // passado o prazo, sai assim mesmo: o que não foi confirmado fica na fila, e o reenvio repete o `n` e o `id`
    try { await Promise.race([rodar(), new Promise((ok) => setTimeout(ok, PRAZO_SAIR))]); } finally { saindo = false; }
  }
  if (s !== sessao) return VELHA;
  const r = await comTrava(TRAVA_SESSAO, PRAZO_SESSAO, async () => {
    if (s !== sessao) return VELHA;
    reler();
    if (s !== sessao || (!semDisco && est.apelido !== meu)) return VELHA; // outra aba já saiu ou trocou
    let resposta = null;
    try { resposta = await api('conta/sair', {}, PRAZO_SAIR); } catch (e) { if (!(e instanceof SemRede)) throw e; }
    if (s !== sessao) return VELHA;
    if (resposta && !resposta.ok && resposta.status !== 401) return { ok: false, detalhe: resposta.detalhe ?? TEXTOS.fora };
    await mexer(() => {
      if (s !== sessao) return;
      est.apelido = null;
      if (resposta) delete est.encerrar; else est.encerrar = true;
      gravar();
    });
    if (s !== sessao) return VELHA;
    desligar();
    return { ok: true };
  });
  if (r.ok) cuidarPendente();
  else if (!r.velha) rodar(); // recusada: a conta segue aberta, e o motor retoma o que tinha ficado para depois
  return r;
}
export function apagar(senha) {
  const s = sessao, quem = meu;
  return comTrava(TRAVA_SESSAO, PRAZO_SESSAO, async () => {
    if (s !== sessao) return VELHA;
    const r = await api('conta/apagar', { senha });
    if (s !== sessao) return VELHA;
    if (r.ok) {
      await mexer(() => {
        delete est.filas[quem];
        delete est.dono;
        est.apelido = null;
        gravar();
      });
      if (s === sessao) desligar();
    } else if (r.status === 401) pedirEntrada();
    return r;
  });
}

// ---- trocar a senha e aceitar os termos novos ----
export async function trocarSenha(atual, nova) {
  const s = sessao, r = await api('conta/senha', { atual, nova });
  if (s !== sessao) return VELHA;
  if (r.status === 401) { ui.fechar(); pedirEntrada(); return VELHA; }
  return r;
}
export async function aceitarTermos() {
  const s = sessao, r = await api('conta/aceitar', { termos: termosNovos });
  if (s !== sessao) return VELHA;
  if (r.status === 401) { ui.semTermos(); pedirEntrada(); return VELHA; }
  if (r.ok) { termosNovos = null; ui.semTermos(); }
  else conferirSessao = true; // a versão pode ter mudado
  rodar();
  return r;
}

// ---- o progresso deste aparelho, uma vez só ----
export async function levar() {
  const s = sessao, salvo = gancho.doAparelho(), r = await api('salvo', { salvo });
  if (s !== sessao) return VELHA;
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
export async function doZero() {
  const s = sessao;
  if (!meu) return VELHA;
  // outra aba ou outro aparelho pode ter levado o progresso com a pergunta aberta: aí "do zero" o apagaria
  const r = await api('jogo/abrir', {});
  if (s !== sessao) return VELHA;
  if (!r.ok) { if (r.status === 401) pedirEntrada(); return r; }
  importavel = perguntando = false;
  ui.bloquear(true);
  if (r.dados.importacao_disponivel) comecarNovo(); // o primeiro ato gasta a importação
  else baixarJa = 'sempre';
  rodar();
  return { ok: true };
}

// ---- lutas ----
// Antes de abrir a cena: o servidor confere a luta e, nas soltas, sorteia o elite.
async function prepararLuta(cena, dados) {
  const s = dados.solta, retomada = !!jogo.luta;
  let luta;
  // `etapa`: o jogo antigo não conhece as etapas depois da 24, leria como 0 e ganharia a luta de lá vencendo a primeira (regras.mjs)
  const historia = { tipo: 'historia', etapa: jogo.etapa };
  if (cena === 'Tatico') luta = dados.defesa ? { tipo: 'defesa', regiao: dados.defesa, ...(dados.torres && { torres: dados.torres }) } : dados.chefe ? { tipo: 'torre' } : historia;
  else if (!s) luta = historia;
  else if (s.bando) luta = { tipo: 'bando', cidade: dados.cidade, n: dados.n, ...(dados.onde && { onde: dados.onde }) };
  else if (s.capitao) luta = { tipo: 'capitao', ...(s.capitao.n !== undefined ? { n: s.capitao.n } : { id: s.capitao.id }) };
  // `novos`: este jogo conhece os monstros da Montanha, da Arcana e do Vulcão; sem a marca o servidor manda os de antes (regras.mjs)
  else if (s.emboscada) luta = retomada ? { tipo: 'emboscada', novos: true } : { tipo: 'emboscada', regiao: s.doMapa, monstros: s.inimigos, novos: true };
  else luta = { tipo: 'solta', n: dados.n, novos: true, ...(s.feridos && { feridos: true }) };
  if (!s || s.bando || s.capitao) { // sem sorteio: o capitão é o que o servidor já tem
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
  const conferirAoVoltar = () => { acompanhar(); cuidarPendente(); if (meu && !ui.lutando()) sincronizar('mudou'); };
  window.addEventListener('online', () => { acordar(); conferirAoVoltar(); });
  window.addEventListener('offline', conferirAoVoltar);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) conferirAoVoltar(); });
  window.addEventListener('storage', (e) => { if (e.key === ESTADO || e.key === null) { acompanhar(); cuidarPendente(); } });
  window.addEventListener('pagehide', () => porGravar.forEach((gravarJa) => gravarJa()));
  cuidarPendente();
  sincronizar('sempre');
}
if (meu) ligar(meu);
