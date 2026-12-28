// Caixa de mensagem: vai para o e-mail do dono do jogo, pelo serviço em servidor/main.py.
(() => {
  const f = document.querySelector('.recado'), { mensagem, email, site } = f.elements, botao = f.querySelector('button'), retorno = f.querySelector('.retorno');
  const dizer = (texto, campo) => {
    retorno.textContent = texto; retorno.classList.toggle('erro', !!campo);
    for (const c of [mensagem, email]) c.setAttribute('aria-invalid', String(c === campo));
  };
  f.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!mensagem.value.trim()) { dizer('Escreva a mensagem', mensagem); mensagem.focus(); return; }
    if (!email.checkValidity()) { dizer('E-mail inválido', email); email.focus(); return; }
    botao.disabled = true;
    dizer('');
    try {
      const r = await fetch('api/mensagem', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mensagem: mensagem.value, email: email.value, site: site.value }) });
      if (r.ok) { f.reset(); dizer('Mensagem enviada.'); } else if (r.status === 422) dizer('E-mail inválido', email); else dizer('Não foi possível enviar. Tente de novo.', true);
    } catch { dizer('Sem conexão. Tente de novo.', true); }
    botao.disabled = false;
  });
})();
