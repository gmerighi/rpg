/* Trilha sonora: três camadas em laço, no mesmo compasso, misturadas conforme a cena na tela. */
(() => {
  const botao = document.querySelector('.som'), Contexto = window.AudioContext || window.webkitAudioContext;
  if (!botao || !Contexto) return;
  botao.hidden = false;
  const LACO = 48, SOBRA = .25, VOLUME = .55, CAMADAS = ['misterio', 'tensao', 'forja'];
  // volume de cada camada por cena; k vai de 0 a 1 ao longo dela
  const CENAS = {
    abertura: k => [1, .25 + k * .4, 0], forjas: k => [1, .1 + k * .2, 0], herois: () => [1, 0, 0], personagens: () => [.95, .2, 0],
    drops: k => [.85, .25 + k * .45, 0], fases: k => [.9, .35 + k * .6, 0], ceifador: k => [.55, 1 + k * .1, 0], final: () => [0, 0, 1.1],
  };
  let ctx, geral, ganhos, ligado = false, carregando = false;
  const secoes = Object.keys(CENAS).map(id => document.getElementById(id)).filter(Boolean);

  const misturar = (tempo = 1.1) => {
    if (!ganhos) return;
    const meio = innerHeight / 2, atual = secoes.findLast(s => s.getBoundingClientRect().top <= meio) || secoes[0], r = atual.getBoundingClientRect();
    const alvo = CENAS[atual.id](Math.min(1, Math.max(0, (meio - r.top) / r.height)));
    ganhos.forEach((g, i) => g.gain.setTargetAtTime(alvo[i], ctx.currentTime, tempo));
  };
  const carregar = async () => {
    const sons = await Promise.all(CAMADAS.map(async n => {
      const r = await fetch(`som/${n}.mp3`); if (!r.ok) throw new Error(`${n}: ${r.status}`);
      const dados = await r.arrayBuffer(); return new Promise((ok, erro) => ctx.decodeAudioData(dados, ok, erro));
    }));
    const inicio = ctx.currentTime + .1;
    ganhos = sons.map(som => {
      const f = ctx.createBufferSource(), g = ctx.createGain(); g.gain.value = 0;
      f.buffer = som; f.loop = true; f.loopStart = SOBRA; f.loopEnd = SOBRA + LACO; f.connect(g).connect(geral); f.start(inicio, SOBRA); return g;
    });
  };
  const volume = (v, tempo) => geral.gain.setTargetAtTime(v, ctx.currentTime, tempo);
  const mostrar = () => botao.setAttribute('aria-pressed', ligado);

  botao.addEventListener('click', async () => {
    if (carregando) return;
    botao.classList.add('usado'); ligado = !ligado; mostrar();
    if (!ligado) { volume(0, .25); setTimeout(() => { if (!ligado) ctx.suspend(); }, 1200); return; }
    if (!ctx) { ctx = new Contexto(); geral = ctx.createGain(); geral.gain.value = 0; geral.connect(ctx.destination); }
    ctx.resume();   // dentro do clique, como o iPhone exige
    if (!ganhos) {
      carregando = true; botao.setAttribute('aria-busy', 'true');
      try { await carregar(); } catch (e) { console.error('Trilha não carregou:', e); ligado = false; mostrar(); }
      carregando = false; botao.removeAttribute('aria-busy');
      if (!ligado) return;
    }
    misturar(.05); volume(VOLUME, .8);
  });
  let espera = 0;
  addEventListener('scroll', () => { if (ligado && !espera) espera = setTimeout(() => { espera = 0; misturar(); }, 150); }, { passive: true });
  // sai da aba ou toca um vídeo da página, a música para; volta, ela continua
  const videos = [...document.querySelectorAll('video')], tocando = () => videos.some(v => !v.paused && !v.ended);
  const conferir = () => { if (ligado && ctx) document.hidden || tocando() ? ctx.suspend() : ctx.resume(); };
  document.addEventListener('visibilitychange', conferir);
  videos.forEach(v => {
    v.addEventListener('play', () => { videos.forEach(o => { if (o !== v) o.pause(); }); conferir(); });
    v.addEventListener('pause', conferir); v.addEventListener('ended', conferir);
  });
})();
