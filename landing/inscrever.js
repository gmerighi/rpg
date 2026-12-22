// Inscrição nas novidades: envia o e-mail para o serviço em servidor/main.py.
(() => {
  const f = document.querySelector('.inscrever'), campo = f.elements.email, botao = f.querySelector('button'), retorno = f.querySelector('.retorno');
  const dizer = (texto, erro) => { retorno.textContent = texto; retorno.classList.toggle('erro', !!erro); campo.setAttribute('aria-invalid', String(!!erro)); };
  f.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!campo.value.trim() || !campo.checkValidity()) { dizer('E-mail inválido', true); campo.focus(); return; }
    botao.disabled = true;
    dizer('');
    try {
      const r = await fetch('api/inscrever', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email: campo.value, site: f.elements.site.value }) });
      if (r.ok) { f.reset(); dizer('Abra o e-mail que enviamos para confirmar.'); } else dizer(r.status === 422 ? 'E-mail inválido' : 'Não foi possível inscrever. Tente de novo.', true);
    } catch { dizer('Sem conexão. Tente de novo.', true); }
    botao.disabled = false;
  });
})();
