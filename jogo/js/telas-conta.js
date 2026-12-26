// As telas da conta e do ranking. São em HTML, por cima do jogo, para o teclado do celular e o gerenciador de senhas funcionarem.
// Tudo o que vem do servidor (apelido dos outros inclusive) entra como texto, nunca como HTML.
import { HEROIS } from './dados.js';
import { ui, api, apelido, entrar, sair, apagar, levar, doZero, iniciar, cobrarEntrada, pedirEntrada, trocarSenha, aceitarTermos, SemRede, TEXTOS } from './conta.js';

const UFS = ['AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT', 'MS', 'MG', 'PA', 'PB', 'PR', 'PE', 'PI', 'RJ', 'RN', 'RS', 'RO', 'RR', 'SC', 'SP', 'SE', 'TO'];
const TERMOS = '1'; // a versão que o servidor aceita (contas.py)

function el(tag, attrs = {}, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v !== false && v !== undefined) e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...filhos.filter((f) => f !== null && f !== undefined && f !== false));
  return e;
}
const botaoHtml = (rotulo, onclick, classe = '') => el('button', { type: 'button', class: classe, onclick }, rotulo);
const enviar = (rotulo, classe = 'principal') => el('button', { type: 'submit', class: classe }, rotulo);
const campo = (rotulo, attrs) => el('label', {}, el('span', {}, rotulo), el('input', { required: false, ...attrs }));

let phaser = null, tela = null, recado = null, trava = null, termos = null, mostrando = '';

// Uma camada sobre o jogo, do tamanho do que está visível (com o teclado aberto, a parte de cima).
function camada(classe) {
  const c = el('div', { class: `conta ${classe}` });
  for (const t of ['pointerdown', 'pointerup', 'mousedown', 'mouseup', 'touchstart', 'touchend', 'keydown', 'keyup']) c.addEventListener(t, (e) => e.stopPropagation());
  c.addEventListener('focusin', (e) => setTimeout(() => e.target.scrollIntoView?.({ block: 'center' }), 350));
  const medir = () => {
    const v = window.visualViewport;
    if (v) Object.assign(c.style, { top: `${v.offsetTop}px`, left: `${v.offsetLeft}px`, width: `${v.width}px`, height: `${v.height}px` });
  };
  window.visualViewport?.addEventListener('resize', medir);
  window.visualViewport?.addEventListener('scroll', medir);
  document.body.append(c);
  medir();
  return c;
}

export function fechar() { tela?.remove(); tela = null; }
function abrir(...conteudo) {
  fechar();
  tela = camada('tela');
  tela.append(el('div', { class: 'quadro' }, ...conteudo));
  return tela;
}
const erro = () => el('p', { class: 'erro', role: 'alert' });

// Faz o pedido com o botão travado e escreve o que o servidor recusar. `feito` recebe a resposta que deu certo.
async function tentar(form, saida, pedido, feito) {
  const botoes = [...form.querySelectorAll('button')];
  if (botoes.some((b) => b.disabled)) return;
  botoes.forEach((b) => { b.disabled = true; });
  saida.textContent = '';
  try {
    const r = await pedido();
    if (r?.velha) return;
    if (!r || r.ok) feito(r);
    else saida.textContent = r.detalhe ?? (r.status === 429 ? 'Muitas tentativas. Espere alguns minutos.' : 'Pedido inválido');
  } catch (e) {
    if (!(e instanceof SemRede)) console.error(e);
    saida.textContent = apelido() ? TEXTOS.fora : 'Sem conexão';
  }
  botoes.forEach((b) => { b.disabled = false; });
}
function formulario(aoEnviar, ...campos) {
  const saida = erro(), f = el('form', { novalidate: true, onsubmit: (e) => { e.preventDefault(); aoEnviar(f, saida); } }, ...campos, saida);
  return f;
}

const elo = (href, texto) => el('a', { href, target: '_blank', rel: 'noopener' }, texto);
const caixaDosTermos = (marca) => el('label', { class: 'caixa' }, marca, el('span', {}, 'Li e aceito os ', elo('../termos.html', 'Termos de uso'), ' e a ', elo('../privacidade.html', 'Política de privacidade'), '.'));

// ---- criar, entrar, esqueci ----
export function criarConta() {
  const email = campo('E-mail', { type: 'email', name: 'email', autocomplete: 'email', autocapitalize: 'none', maxlength: 254 });
  const senha = campo('Senha', { type: 'password', name: 'senha', autocomplete: 'new-password', maxlength: 128 });
  const nome = campo('Apelido', { type: 'text', name: 'apelido', autocomplete: 'nickname', autocapitalize: 'none', autocorrect: 'off', spellcheck: 'false', maxlength: 16 });
  const idade = el('input', { type: 'checkbox', name: 'idade' }), termos = el('input', { type: 'checkbox', name: 'termos' });
  const valor = (c) => c.querySelector('input').value;
  abrir(el('h2', {}, 'Criar conta'), formulario((f, saida) => {
    if (!termos.checked) { saida.textContent = 'Aceite os termos atuais'; return; }
    tentar(f, saida, () => api('conta/criar', { email: valor(email), senha: valor(senha), apelido: valor(nome), termos: TERMOS, maior_de_13: idade.checked }),
      () => abrir(el('h2', {}, 'Criar conta'), el('p', { class: 'recado' }, 'Enviamos um link para o seu e-mail. Abra-o para confirmar a conta.'), el('div', { class: 'linha' }, botaoHtml('Voltar', fechar))));
  }, el('div', { class: 'campos' }, email, senha, nome),
  el('label', { class: 'caixa' }, idade, el('span', {}, 'Tenho 13 anos ou mais.')),
  caixaDosTermos(termos),
  el('div', { class: 'linha' }, enviar('Criar conta'), botaoHtml('Voltar', fechar))));
}

export function telaEntrar() {
  const voltar = () => { fechar(); cobrarEntrada(); };
  const email = campo('E-mail', { type: 'email', name: 'email', autocomplete: 'username', autocapitalize: 'none', maxlength: 254 });
  const senha = campo('Senha', { type: 'password', name: 'senha', autocomplete: 'current-password', maxlength: 128 });
  const valor = (c) => c.querySelector('input').value;
  abrir(el('h2', {}, 'Entrar'), formulario((f, saida) => tentar(f, saida, () => entrar(valor(email), valor(senha)), fechar),
    el('div', { class: 'campos' }, email, senha),
    el('div', { class: 'linha' }, enviar('Entrar'),
      botaoHtml('Esqueci a senha', (e) => {
        const f = e.target.closest('form'), saida = f.querySelector('.erro');
        tentar(f, saida, () => api('conta/esqueci', { email: valor(email) }),
          () => abrir(el('h2', {}, 'Esqueci a senha'), el('p', { class: 'recado' }, 'Se houver uma conta com esse e-mail, o link chega em alguns minutos.'), el('div', { class: 'linha' }, botaoHtml('Voltar', voltar))));
      }),
      botaoHtml('Voltar', voltar))));
}

// ---- a conta ----
export async function telaConta() {
  const saida = erro(), corpo = el('div', {});
  abrir(el('h2', {}, apelido() ?? ''), corpo, saida, el('div', { class: 'linha' }, botaoHtml('Voltar', fechar)));
  const minha = tela;
  let eu, lista;
  try { [eu, lista] = await Promise.all([api('conta'), api('ranking')]); } catch { saida.textContent = TEXTOS.fora; return; }
  if (tela !== minha) return;
  if (eu.status === 401) { fechar(); pedirEntrada(); return; }
  if (!eu.ok) { saida.textContent = eu.detalhe ?? ''; return; }
  const meu = lista.dados?.eu ?? { ligado: false, uf: null };
  const ligado = el('input', { type: 'checkbox', name: 'ranking', role: 'switch' });
  ligado.checked = meu.ligado;
  const uf = el('select', { name: 'uf' }, el('option', { value: '' }, ''), ...UFS.map((s) => el('option', { value: s }, s)));
  uf.value = meu.uf ?? '';
  let antes = meu.ligado;
  const gravarRanking = async () => {
    saida.textContent = '';
    ligado.disabled = uf.disabled = true;
    try {
      const r = await (ligado.checked ? api('ranking/entrar', { uf: uf.value || null }) : api('ranking/sair', {}));
      if (r.ok) antes = ligado.checked;
      else { ligado.checked = antes; saida.textContent = r.detalhe ?? ''; }
    } catch { ligado.checked = antes; saida.textContent = TEXTOS.fora; }
    ligado.disabled = uf.disabled = false;
  };
  ligado.addEventListener('change', gravarRanking);
  uf.addEventListener('change', () => { if (ligado.checked) gravarRanking(); });
  const sairDaqui = async (e) => {
    e.target.disabled = true;
    saida.textContent = '';
    const r = await sair();
    if (r.ok) fechar();
    else if (!r.velha) { saida.textContent = r.detalhe; e.target.disabled = false; }
  };
  corpo.append(el('p', { class: 'email' }, eu.dados.email),
    el('label', { class: 'caixa' }, ligado, el('span', {}, 'Aparecer no ranking')),
    el('label', {}, el('span', {}, 'Estado (opcional)'), uf),
    el('div', { class: 'linha juntos' },
      el('a', { class: 'botao', href: '/api/conta/dados', download: 'forja-meus-dados.json' }, 'Baixar meus dados'),
      botaoHtml('Trocar senha', () => telaSenha(eu.dados.email)), botaoHtml('Sair', sairDaqui), botaoHtml('Apagar conta', telaApagar, 'perigo')));
}

function telaSenha(email) {
  const atual = campo('Senha atual', { type: 'password', name: 'atual', autocomplete: 'current-password', maxlength: 128 });
  const nova = campo('Nova senha', { type: 'password', name: 'nova', autocomplete: 'new-password', maxlength: 128 });
  const quem = el('input', { type: 'email', autocomplete: 'username', value: email, readonly: true, hidden: true }); // para o gerenciador de senhas saber de quem é
  const valor = (c) => c.querySelector('input').value;
  abrir(el('h2', {}, 'Trocar senha'), formulario((f, saida) => tentar(f, saida, () => trocarSenha(valor(atual), valor(nova)),
    () => abrir(el('h2', {}, 'Trocar senha'), el('p', { class: 'recado' }, 'Senha trocada'), el('div', { class: 'linha' }, botaoHtml('Voltar', telaConta, 'principal')))),
  quem, el('div', { class: 'campos' }, atual, nova), el('div', { class: 'linha' }, enviar('Salvar'), botaoHtml('Voltar', telaConta))));
}

function telaApagar() {
  const senha = campo('Senha', { type: 'password', name: 'senha', autocomplete: 'current-password', maxlength: 128 });
  abrir(el('p', { class: 'recado' }, 'Apagar a conta e todo o progresso? Não dá para desfazer.'),
    formulario((f, saida) => tentar(f, saida, () => apagar(senha.querySelector('input').value), fechar),
      senha, el('div', { class: 'linha' }, enviar('Apagar', 'perigo'), botaoHtml('Voltar', telaConta, 'principal'))));
}

// ---- ranking ----
export async function telaRanking() {
  const corpo = el('div', { class: 'rolavel' }), saida = erro();
  abrir(el('div', { class: 'cabeca' }, el('h2', {}, 'Ranking'), botaoHtml('Voltar', fechar)), corpo, saida);
  tela.classList.add('larga');
  const minha = tela;
  let r;
  try { r = await api('ranking'); } catch { saida.textContent = 'Sem conexão'; return; }
  if (tela !== minha) return;
  if (!r.ok) { saida.textContent = r.detalhe ?? ''; return; }
  const { ranking, eu } = r.dados, meu = apelido();
  const linha = (posicao, nome, uf, heroi, brasas, xp, classe) => el('tr', { class: classe }, ...[posicao, nome, uf, heroi, brasas, xp].map((v) => el('td', {}, String(v ?? ''))));
  const linhas = ranking.map((x) => linha(x.posicao, x.apelido === meu ? 'Você' : x.apelido, x.uf,
    Object.hasOwn(HEROIS, x.heroi) ? `${HEROIS[x.heroi].nome} · Nível ${x.nivel}` : '', x.brasas, x.xp, x.apelido === meu ? 'eu' : undefined));
  if (eu?.posicao > ranking.length) linhas.push(linha(eu.posicao, 'Você', eu.uf, '', '', eu.xp, 'eu'));
  corpo.append(el('table', {}, el('thead', {}, el('tr', {}, ...['Posição', 'Apelido', 'Estado', 'Herói', 'Brasas', 'XP'].map((t) => el('th', {}, t)))), el('tbody', {}, ...linhas)));
}

// ---- o que o motor da conta mostra ----
function tirarRecado() { recado?.remove(); recado = null; mostrando = ''; }
Object.assign(ui, {
  // segura o toque enquanto se espera o servidor, sem escrever nada
  bloquear(v) {
    if (v && !trava) trava = camada('trava');
    else if (!v && trava) { trava.remove(); trava = null; }
  },
  aviso(texto, botoes) {
    const chave = `${texto}|${botoes.map(([r]) => r)}`;
    if (chave === mostrando) return;
    tirarRecado();
    document.activeElement?.blur?.();
    mostrando = chave;
    recado = camada('recado-cheio');
    recado.append(el('div', { class: 'quadro', role: 'alertdialog' }, el('p', { class: 'recado' }, texto),
      el('div', { class: 'linha' }, ...botoes.map(([rotulo, cb], i) => botaoHtml(rotulo, cb, i ? '' : 'principal')))));
  },
  semAviso: tirarRecado,
  fechar,
  // termos novos: uma camada própria, que ir ao título ou fechar outra tela não tira
  termos() {
    if (termos) return;
    fechar();
    const marca = el('input', { type: 'checkbox', name: 'termos' });
    const aceitar = formulario((f, saida) => {
      if (!marca.checked) { saida.textContent = 'Aceite os termos atuais'; return; }
      tentar(f, saida, aceitarTermos, () => {});
    }, caixaDosTermos(marca), el('div', { class: 'linha' }, enviar('Continuar'), botaoHtml('Sair', async () => {
      const saida = aceitar.querySelector('.erro'), r = await sair();
      if (!r.ok && !r.velha) saida.textContent = r.detalhe;
    })));
    termos = camada('tela');
    termos.append(el('div', { class: 'quadro' }, el('h2', {}, 'Os termos mudaram'), aceitar));
  },
  semTermos() { termos?.remove(); termos = null; },
  levar() {
    const saida = erro();
    const pedir = async (e) => {
      const f = e.target.closest('.quadro');
      tentar(f, saida, levar, fechar);
    };
    abrir(el('p', { class: 'recado' }, 'Levar o progresso deste aparelho para a conta?'), el('p', {}, 'Só dá para fazer isto uma vez.'), saida,
      el('div', { class: 'linha' }, botaoHtml('Levar', pedir, 'principal'), botaoHtml('Começar do zero', (e) => tentar(e.target.closest('.quadro'), saida, doZero, fechar))));
  },
  entrar: () => { tirarRecado(); telaEntrar(); },
  lutando() {
    const s = phaser?.scene.getScenes(true)[0];
    return !!s && ['Turnos', 'Tatico'].includes(s.scene.key) && !s.fim;
  },
  paraTitulo() {
    fechar();
    if (!phaser?.scene.isActive('Carga')) {
      for (const s of phaser.scene.getScenes(false)) if (phaser.scene.isActive(s.scene.key) || phaser.scene.isPaused(s.scene.key)) phaser.scene.stop(s.scene.key);
      // um quadro depois: parar e abrir na mesma volta deixa a cena sem câmera
      setTimeout(() => phaser.scene.start('Titulo', {}), 80);
    }
  },
  // outra aba mudou o jogo: a cena aberta está velha
  mudouFora() {
    if (phaser?.scene.isActive('Titulo')) this.renovarTitulo();
    else this.paraTitulo();
  },
  renovarTitulo() {
    if (phaser?.scene.isActive('Titulo')) phaser.scene.getScene('Titulo').scene.restart();
  },
});

export function iniciarConta(jogoPhaser) {
  phaser = jogoPhaser;
  iniciar();
}
