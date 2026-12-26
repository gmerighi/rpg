// Página dos links de e-mail da conta. A chave vem depois do #, que não chega ao log do servidor, e só vale com o toque no botão,
// porque programas de e-mail abrem os links sozinhos para verificar.
(() => {
  // o que cada link faz: [rota, campo (ou nada), rótulo do botão, o que se diz quando dá certo]. `pedir` não vem de e-mail: é a
  // exclusão pedida sem entrar (#apagar-conta).
  const ACOES = { confirmar: ['api/conta/confirmar', 'Senha', 'Confirmar', 'Conta confirmada'], senha: ['api/conta/nova-senha', 'Nova senha', 'Salvar', 'Senha trocada'],
    apagar: ['api/conta/confirmar-exclusao', null, 'Apagar', 'Conta apagada'],
    pedir: ['api/conta/pedir-exclusao', 'E-mail', 'Enviar link', 'Se houver uma conta com esse e-mail, o link chega em alguns minutos.'] };
  const form = document.querySelector('form'), [titulo, rotulo, campo, botao, retorno, pergunta] = ['h2', 'label', 'input', '.botao', '.retorno', '.pergunta'].map((s) => form.querySelector(s));
  let acao, chave;
  const montar = () => {
    [, acao, chave] = location.hash.match(/^#(confirmar|senha|apagar)=([\w-]{20,100})$/) ?? [];
    if (location.hash === '#apagar-conta') acao = 'pedir';
    form.hidden = !acao;
    if (!acao) return;
    const [, nome, texto] = ACOES[acao];
    rotulo.textContent = nome ?? '';
    titulo.hidden = acao !== 'pedir';
    rotulo.hidden = campo.hidden = !nome;
    botao.hidden = false;
    campo.type = acao === 'pedir' ? 'email' : 'password';
    campo.maxLength = acao === 'pedir' ? 254 : 128;
    campo.value = '';
    campo.autocomplete = { senha: 'new-password', pedir: 'email' }[acao] ?? 'current-password';
    pergunta.hidden = acao !== 'apagar';
    botao.textContent = texto;
    botao.disabled = false;
    dizer('');
  };
  const dizer = (texto, erro = true) => { retorno.textContent = texto; retorno.classList.toggle('erro', erro); };
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const [rota, nome, , pronto] = ACOES[acao], corpo = acao === 'pedir' ? { email: campo.value } : { chave, ...(nome && { senha: campo.value }) };
    botao.disabled = true;
    dizer('');
    try {
      const r = await fetch(rota, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) });
      if (r.ok) {
        if (chave) history.replaceState(null, '', location.pathname); // a chave já foi usada
        pergunta.hidden = rotulo.hidden = campo.hidden = botao.hidden = true;
        dizer(pronto, false);
        return;
      }
      const d = await r.json().catch(() => null);
      dizer(typeof d?.detail === 'string' ? d.detail : r.status === 429 ? 'Muitas tentativas. Espere alguns minutos.' : 'Pedido inválido');
    } catch { dizer('Sem conexão'); }
    botao.disabled = false;
  });
  window.addEventListener('hashchange', montar);
  montar();
})();
