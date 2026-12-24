/* A Última Forja: a rolagem conta a história. Textos e nomes vêm de historia.md. */
(() => {
  const FASES = [
    // nome, arte de fundo, chefe, inimigos menores, ganha brasa, ponto da arte no centro, tinta do fundo
    ['A noite sem fogo', 'batalha-1', 'red-slime', ['green-slime', 'blue-slime'], 0, .42, '#2f3d86'],
    ['A estrada da floresta', 'batalha-1', 'goblin-mage', ['goblin-scout', 'hopper-goblin'], 1, .7, '#c08d68'],
    ['Os mortos acordam', 'batalha-2', 'two-handed-skeleton', ['skeleton-warrior'], 0, .4, '#6674ad'],
    ['O templo enterrado', 'batalha-2', 'skeleton-mage', ['skeleton-warrior'], 1, .3, '#4f8577'],
    ['Os guardiões de pedra', 'batalha-3', 'iron-golem', ['stone-golem', 'moss-golem'], 0, .42, '#fff'],
    ['O exército na mina', 'batalha-3', 'orc-shaman', ['orc-warrior', 'orc-berserker'], 1, .7, '#d09478'],
    ['O inverno sem fim', 'batalha-4', 'glacier-golem', ['ghost-wraith', 'ice-elemental'], 1, .5, '#a9b9e6'],
    ['A cidade que se rendeu', 'batalha-5', 'dark-paladin', ['dark-knight'], 1, .5, '#e2d3f5'],
    ['O caminho de lava', 'batalha-6', 'magma-elemental', ['fire-elemental', 'blue-flame-elemental'], 0, .35, '#fff'],
    ['A última forja', 'cidade-6', null, [], 1, .4, '#e8c9bd'],
  ];
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const raiz = document.documentElement, animado = raiz.classList.contains('anim') && window.gsap;
  if (!animado) raiz.classList.remove('anim');

  const novo = (tag, attrs = {}, ...filhos) => {
    const e = document.createElement(tag);
    for (const k in attrs) k === 'style' ? e.style.cssText = attrs[k] : e.setAttribute(k, attrs[k]);
    e.append(...filhos); return e;
  };
  const imagem = (nome, classe) => {
    const i = novo('img', { alt: '', decoding: 'async', class: classe });
    if (animado) i.dataset.src = `img/${nome}.webp`; else { i.loading = 'lazy'; i.src = `img/${nome}.webp`; }
    return i;
  };

  /* ---------- personagens: folha de quadros por herói, com os movimentos ---------- */
  const HEROIS = [
    // nome, folha, fundo, total de quadros, quadros de andar
    ['Guerreiro', 'warrior', 'batalha-4', 11, [1, 0, 2, 0]], ['Mago', 'mage', 'batalha-5', 12, [2, 1, 3, 1]],
    ['Ladino', 'rogue', 'batalha-2', 11, [1, 2]], ['Anão', 'dwarf', 'batalha-3', 11, [1, 0, 2, 0]],
  ];
  const bonecos = HEROIS.map(([nome, id, fundo, n, andar]) => {
    const g = n - 8, corpo = novo('div', { class: 'boneco', role: 'img', 'aria-label': nome }), arte = novo('img', { class: 'fundo', alt: '', loading: 'lazy', src: `img/${fundo}.webp` });
    corpo.style.backgroundSize = `${n * 100}% 100%`;
    const MOV = { // quadros e duração de cada um, em segundos
      Parado: [[0], [2]], Andando: [Array(4).fill(andar).flat(), Array(andar.length * 4).fill(.17)],
      Atacando: [[0, 1, 2, 3, 4, 5].map(i => g + i), [.16, .2, .24, .08, .3, .3]], Defendendo: [[n - 2, n - 1], [.2, 1.2]],
    };
    const b = { corpo, arte, MOV, q: 0, t: 0, nome: 'Parado', preso: false, fixo: 0,
      quadro(i) { corpo.style.backgroundPosition = `${i / (n - 1) * 100}% 0`; },
      tocar(mov) { b.nome = mov; b.q = 0; b.t = 0; b.quadro(MOV[mov][0][0]); botoes.forEach(x => x.setAttribute('aria-pressed', x.textContent === mov)); } };
    const botoes = Object.keys(MOV).map(m => { const x = novo('button', { type: 'button', 'aria-pressed': 'false' }, m); x.addEventListener('click', () => { b.preso = true; b.tocar(m); if (!animado) b.quadro(MOV[m][0][m === 'Atacando' ? 3 : MOV[m][0].length - 1]); }); return x; });
    const painel = novo('article', { class: 'painel' }, arte, novo('h3', {}, nome), corpo, novo('div', { class: 'movs' }, ...botoes));
    $('.paineis').append(painel); b.tocar('Parado');
    new IntersectionObserver((e, o) => { if (e[0].isIntersecting) { corpo.style.backgroundImage = `url(img/quadros-${id}.webp)`; o.disconnect(); } }, { rootMargin: '120%' }).observe(painel);
    new IntersectionObserver(e => { b.visivel = e[0].isIntersecting; }).observe(painel);
    return b;
  });

  /* ---------- drops: sete níveis, uma arma por herói ---------- */
  const NIVEIS = [[1, '#8a6a4a55'], [5, '#c8d0dc44'], [10, '#7fd8a066'], [15, '#5cc8ffaa'], [20, '#ff8a2aaa'], [25, '#52e0d0aa'], [30, '#ffe08acc']];
  const NOME_ARMA = { warrior: 'Espada', mage: 'Cajado', rogue: 'Arco', dwarf: 'Martelo' };
  NIVEIS.forEach(([n, cor]) => $('.niveis').append(novo('li', { class: 'nivel', style: `--cor:${cor}` }, novo('p', {}, `Nível ${n}`),
    novo('div', { class: 'armas' }, ...Object.keys(NOME_ARMA).map(h => novo('img', { alt: `${NOME_ARMA[h]} de nível ${n}`, width: 500, height: 500, loading: 'lazy', src: `img/arma-${h}-nivel-${String(n).padStart(2, '0')}.webp` }))))));

  const trilho = $('.trilho');
  FASES.forEach(([nome, fundo, chefe, menores, , fx, tinta], i) => {
    trilho.append(novo('li', { class: 'fase' },
      novo('div', { class: 'cena', style: `--fx:${fx};--tinta:${tinta}` }, imagem(fundo, '')),
      ...menores.map(m => imagem(m, 'menor')), ...(chefe ? [imagem(chefe, 'chefe')] : []),
      novo('div', { class: 'titulo' }, novo('p', {}, `Fase ${i + 1}`), novo('h3', {}, nome))));
  });
  if (!animado) return;

  /* ---------- fogo: um único canvas para a página toda ---------- */
  const tela = $('#fogo'), c = tela.getContext('2d');
  let L, A, esc;
  const medir = () => { esc = Math.min(devicePixelRatio || 1, 1.25); L = innerWidth; A = innerHeight; tela.width = L * esc; tela.height = A * esc; };
  medir(); addEventListener('resize', medir);
  const mancha = (r, g, b) => {
    const t = document.createElement('canvas'); t.width = t.height = 64; const x = t.getContext('2d'), d = x.createRadialGradient(32, 32, 0, 32, 32, 32);
    d.addColorStop(0, `rgba(${r},${g},${b},1)`); d.addColorStop(.35, `rgba(${r},${g},${b},.42)`); d.addColorStop(1, `rgba(${r},${g},${b},0)`);
    x.fillStyle = d; x.fillRect(0, 0, 64, 64); return t;
  };
  const CORES = [mancha(255, 224, 150), mancha(255, 150, 50), mancha(255, 84, 18), mancha(190, 34, 6)], ROXO = mancha(176, 107, 255);
  // chama: posição em fração da tela, tamanho em fração da menor medida; ar: fagulhas soltas
  const chama = { x: .5, y: .86, tam: 0, ar: .5 };
  const linguas = [], soltas = [];
  const estourar = (x, y, n, forca = 1, cor) => {
    for (let i = 0; i < n; i++) { const a = Math.random() * 6.283, v = (80 + Math.random() * 460) * forca; soltas.push({ x: x * L, y: y * A, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 90, t: 0, d: .7 + Math.random() * 1.3, r: 2 + Math.random() * 5, cor }); }
  };
  let antes = 0;
  const quadro = (seg) => {
    const dt = Math.min(.05, seg - antes); antes = seg;
    c.setTransform(esc, 0, 0, esc, 0, 0); c.clearRect(0, 0, L, A); c.globalCompositeOperation = 'lighter';
    const S = Math.min(L, A) * chama.tam, cx = chama.x * L, cy = chama.y * A;
    if (S > 3) {
      for (let i = 0; i < 3 && linguas.length < 110; i++) linguas.push({ l: Math.random() * 2 - 1, t: 0, d: .45 + Math.random() * .55, f: Math.random() * 6 });
      c.globalAlpha = .3 + .05 * Math.sin(seg * 13); c.drawImage(CORES[2], cx - S * 1.5, cy - S * 1.9, S * 3, S * 3);
    }
    for (let i = linguas.length; i--;) {
      const p = linguas[i]; p.t += dt; const k = p.t / p.d;
      if (k >= 1 || S <= 3) { linguas.splice(i, 1); continue; }
      const r = S * .34 * (1 - k) ** .7 * Math.min(1, k * 7 + .3), x = cx + S * (.27 * p.l * (1 - k) + .07 * Math.sin(seg * 7 + p.f + k * 5) * k), y = cy - S * k ** .85 * (1.15 - .4 * Math.abs(p.l));
      c.globalAlpha = .27 * (1 - k * .55); c.drawImage(CORES[Math.min(3, k * 4 | 0)], x - r * .8, y - r * 1.35, r * 1.6, r * 2.7);
    }
    if (Math.random() < chama.ar * dt * 26) soltas.push({ x: Math.random() * L, y: A + 8, vx: (Math.random() - .5) * 40, vy: -50 - Math.random() * 110, t: 0, d: 4 + Math.random() * 5, r: 1.5 + Math.random() * 3, ar: 1 });
    for (let i = soltas.length; i--;) {
      const p = soltas[i]; p.t += dt; const k = p.t / p.d;
      if (k >= 1) { soltas.splice(i, 1); continue; }
      if (p.ar) p.vx += Math.sin(seg * 1.7 + p.d * 9) * 26 * dt; else { p.vx *= 1 - 1.7 * dt; p.vy = p.vy * (1 - 1.7 * dt) - 30 * dt; }
      p.x += p.vx * dt; p.y += p.vy * dt; const r = p.r * 2.6 * (1 - k * .5);
      c.globalAlpha = Math.min(1, k * 8) * (1 - k); c.drawImage(p.cor || CORES[k < .4 ? 1 : 2], p.x - r, p.y - r, r * 2, r * 2);
    }
    c.globalAlpha = 1;
  };
  gsap.ticker.add(quadro);

  /* ---------- cenas ---------- */
  gsap.registerPlugin(ScrollTrigger, SplitText);
  ScrollTrigger.config({ ignoreMobileResize: true });
  const emPe = innerWidth < innerHeight;
  const cena = (id, extra = {}) => gsap.timeline({ defaults: { ease: 'none' }, scrollTrigger: { trigger: id, start: 'top top', end: 'bottom bottom', scrub: .6, ...extra } });
  // dispara uma vez a cada passagem para a frente, em um ponto da rolagem
  const aoPassar = (alvo, onde, fn) => ScrollTrigger.create({ trigger: alvo, start: onde, onEnter: fn });
  const ponto = (id, k) => () => { const e = $(id); return e.offsetTop + (e.offsetHeight - innerHeight) * k; };

  // abertura: a chama nasce, o título aparece, a foice corta a tela
  // tela deitada e baixa (celular): a chama sai de cima dos botões
  const chamaX = innerHeight > 520 ? .515 : Math.min(.88, Math.max(.515, ($('.capa .botao:last-child').getBoundingClientRect().right + innerHeight * .28) / innerWidth));
  Object.assign(chama, emPe ? { x: .24, y: .5 } : { x: chamaX, y: .93 });
  gsap.to(chama, { tam: emPe ? .3 : .36, duration: 1.4, ease: 'power2.out' });
  const letras = SplitText.create('.capa h1', { type: 'chars', aria: 'auto' });
  gsap.from(letras.chars, { yPercent: 60, opacity: 0, rotateX: -70, duration: .9, stagger: .04, ease: 'back.out(1.6)', delay: .15 });
  gsap.from('.capa p, .capa .botao', { y: 24, opacity: 0, duration: .7, stagger: .12, delay: .7, ease: 'power2.out' });
  gsap.from('.vilao', { xPercent: 18, duration: 1.6, ease: 'power3.out' });
  gsap.to('.vilao', { y: -14, duration: 2.8, yoyo: true, repeat: -1, ease: 'sine.inOut' });
  cena('#abertura')
    .to('.capa', { opacity: 0, y: -60, duration: .16 }, .06)
    .set('.golpe', { opacity: 1 }, .24)
    .fromTo('.golpe', { clipPath: 'inset(-20% 100% -20% 0%)' }, { clipPath: 'inset(-20% 0% -20% 0%)', duration: .07, ease: 'power2.in' }, .24)
    .to(chama, { tam: 0, ar: .15, duration: .05 }, .3)
    .to('.golpe', { opacity: 0, duration: .1 }, .34)
    .to('.cima', { yPercent: -78, xPercent: 7, rotate: -4, duration: .36, ease: 'power2.in' }, .34)
    .to('.baixo', { yPercent: 78, xPercent: -7, rotate: -4, duration: .36, ease: 'power2.in' }, .34)
    .from('.fala-corte', { scale: .82, opacity: 0, duration: .28, ease: 'power2.out' }, .38)
    .to('.fala-corte', { opacity: 0, scale: 1.08, duration: .12 }, .88);
  aoPassar('#abertura', ponto('#abertura', .3), () => { const { x, y } = emPe ? { x: .24, y: .42 } : { x: chamaX, y: .8 }; estourar(x, y, 90, 1.5); estourar(x, y, 26, 1.2, ROXO); });

  // forjas: a câmera entra em cada cidade e a luz morre
  const cidades = $$('.cidade'), tf = cena('#forjas');
  cidades.forEach((e, i) => {
    const arte = $('.cena', e), org = `${getComputedStyle(e).getPropertyValue('--fx') * 100}% ${getComputedStyle(e).getPropertyValue('--fy') * 100}%`;
    gsap.set(arte, { transformOrigin: org });
    if (i) tf.fromTo(e, { opacity: 0 }, { opacity: 1, duration: .22 }, i - .12);
    tf.fromTo(arte, { scale: 1 }, { scale: 1.42, duration: 1.12 }, i - .12)
      .fromTo($('.brilho', e), { scale: 1, opacity: 1 }, { scale: 0, opacity: 0, duration: .2, ease: 'power3.in' }, i + .4)
      .fromTo(e, { '--noite-cidade': 0 }, { '--noite-cidade': .84, duration: .22 }, i + .5);
    ScrollTrigger.create({ trigger: '#forjas', start: ponto('#forjas', (i + .58) / 5.05), onEnter: () => estourar(.5, .5, 26, .6) });
  });
  tf.from('#forjas .fala', { opacity: 0, y: 40, duration: .3 }, .1).from('#forjas .fala span', { opacity: 0, duration: .3 }, 1.1)
    .to('#forjas .fala', { opacity: 0, duration: .15 }, 4.8).to(cidades[4], { opacity: 0, duration: .2 }, 4.85);

  // heróis: a última brasa segue o mouse (ou a rolagem, no toque) e revela quem está no escuro
  const luz = $('.luz'), brasa = { x: .5, y: .5, r: 0 }, comMouse = matchMedia('(hover: hover) and (pointer: fine)').matches;
  let naCena = false;
  const seguirX = gsap.quickTo(brasa, 'x', { duration: .5, ease: 'power3' }), seguirY = gsap.quickTo(brasa, 'y', { duration: .5, ease: 'power3' });
  if (comMouse) addEventListener('pointermove', e => { if (naCena) { seguirX(e.clientX / L); seguirY(e.clientY / A); } }, { passive: true });
  gsap.ticker.add(() => {
    if (!naCena) return;
    luz.style.setProperty('--lx', brasa.x * 100 + '%'); luz.style.setProperty('--ly', brasa.y * 100 + '%'); luz.style.setProperty('--r', brasa.r + 'vmax');
    chama.x = brasa.x; chama.y = brasa.y + chama.tam * .3;
  });
  luz.style.setProperty('--r', '0vmax');
  ScrollTrigger.create({ trigger: '#herois', start: 'top 60%', end: 'bottom 60%', onToggle: s => { naCena = s.isActive; if (naCena) gsap.to(chama, { tam: .13, duration: .6, overwrite: 'auto' }); else gsap.to(chama, { tam: 0, duration: .4, overwrite: 'auto' }); } });
  const th = cena('#herois', { start: 'top 60%' });
  th.to(brasa, { r: 24, duration: .2 }, .05)
    .from('.sombra img', { yPercent: 26, opacity: 0, duration: .22, stagger: .05, ease: 'power2.out' }, .1)
    .from('.luz .grupo img', { yPercent: 26, opacity: 0, duration: .22, stagger: .05, ease: 'power2.out' }, .1)
    .fromTo('#herois .fala-1', { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: .1 }, .22)
    .to('#herois .fala-1', { opacity: 0, y: -30, duration: .06 }, .58)
    .fromTo('#herois .fala-2', { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: .1 }, .64)
    .to(brasa, { r: 170, duration: .3, ease: 'power2.in' }, .6)
    .to({}, { duration: .06 }, .94);
  if (!comMouse) th.to(brasa, { x: .2, duration: .16, ease: 'sine.inOut' }, .12).to(brasa, { x: .82, duration: .28, ease: 'sine.inOut' }, .28).to(brasa, { x: .5, duration: .12, ease: 'sine.inOut' }, .56);

  // personagens: cada um percorre os movimentos sozinho, até a pessoa escolher um
  const ORDEM = ['Parado', 'Andando', 'Atacando', 'Defendendo'];
  bonecos.forEach((b, i) => { b.t = -i * .5; });
  gsap.ticker.add((seg, ms) => bonecos.forEach(b => {
    if (!b.visivel) return;
    const [qs, ds] = b.MOV[b.nome], dt = Math.min(.05, ms / 1000); b.t += dt; b.fixo += dt;
    if (b.t >= ds[b.q]) {
      b.t = 0; b.q++;
      if (b.q >= qs.length) { if (b.preso) b.q = 0; else return b.tocar(ORDEM[(ORDEM.indexOf(b.nome) + 1) % 4]); }
      b.quadro(qs[b.q]);
      if (b.nome === 'Atacando' && b.q === 3) b.tranco = 1;
    }
    const anda = b.nome === 'Andando';
    if (anda) { b.ando = (b.ando || 0) - 46 * dt * (b.volta || 1); if (Math.abs(b.ando) > 150) b.volta = b.ando < 0 ? -1 : 1; }
    b.tranco = Math.max(0, (b.tranco || 0) - dt * 3.2);
    b.arte.style.transform = `translateX(${(b.ando || 0) + Math.sin(b.tranco * 26) * b.tranco * 12}px)`;
    b.corpo.style.transform = anda ? `translateY(${-Math.abs(Math.sin(b.fixo * 9.2)) * 7}px)` : `scaleY(${1 + Math.sin(b.fixo * 2.6) * .008})`;
  }));
  gsap.from('.painel', { yPercent: 14, opacity: 0, duration: .7, stagger: .1, ease: 'power3.out', scrollTrigger: { trigger: '.paineis', start: 'top 80%' } });

  // drops: a cada trecho de rolagem, as quatro armas do nível seguinte caem no chão
  const niveis = $$('.nivel'), cores = [null, null, null, mancha(92, 200, 255), null, mancha(82, 224, 208), null]; let nivel = -1;
  const largar = n => {
    if (n === nivel) return; const sai = niveis[nivel], entra = niveis[n]; nivel = n;
    niveis.forEach(e => { if (e !== entra && e !== sai) gsap.set(e, { autoAlpha: 0 }); });
    if (sai) gsap.to(sai, { autoAlpha: 0, duration: .16, overwrite: true });
    if (!entra) return;
    const armas = $$('img', entra);
    gsap.to(entra, { autoAlpha: 1, duration: .1, overwrite: true });
    gsap.fromTo($('p', entra), { scale: 1.5, opacity: 0, transformOrigin: '100% 50%' }, { scale: 1, opacity: 1, duration: .35, ease: 'back.out(2)', overwrite: true });
    armas.forEach((a, i) => {
      gsap.fromTo(a, { y: -A * .9, rotate: i % 2 ? 50 : -50 }, { y: 0, duration: .75, delay: i * .07, ease: 'bounce.out', overwrite: true });
      gsap.to(a, { rotate: 0, duration: .55, delay: i * .07, ease: 'power2.out' });
      gsap.delayedCall(.27 + i * .07, () => { if (nivel !== n) return; const r = a.getBoundingClientRect(), pai = a.parentElement.getBoundingClientRect(); estourar((r.left + r.width / 2) / L, (pai.bottom - (innerWidth < innerHeight && i < 2 ? pai.height / 2 : 0)) / A, 8 + n * 5, .35 + n * .09, cores[n]); });
    });
  };
  ScrollTrigger.create({ trigger: '#drops', start: 'top 35%', end: 'bottom bottom', onUpdate: s => largar(Math.min(6, s.progress * 7 | 0)), onEnter: s => largar(Math.min(6, s.progress * 7 | 0)), onLeaveBack: () => largar(-1) });

  // fases: o mapa anda de lado e cada chefe entra em cena
  const paineis = $$('.fase'), total = FASES.filter(f => f[4]).length, placar = $('.brasas');
  const NS = 'http://www.w3.org/2000/svg';
  for (let i = 0; i < total; i++) {
    const s = document.createElementNS(NS, 'svg'), p = document.createElementNS(NS, 'path'); s.setAttribute('viewBox', '0 0 24 30');
    p.setAttribute('d', 'M12 1c1 5 8 9 8 17a8 8 0 0 1-16 1c0-4 2-6 4-9 1 2 1 3 2 4 2-4 3-8 2-13z'); s.append(p); placar.append(s);
  }
  const icones = $$('svg', placar);
  const carregar = ate => paineis.slice(0, ate).forEach(p => $$('img[data-src]', p).forEach(i => { i.src = i.dataset.src; delete i.dataset.src; i.decode().catch(() => {}); }));
  ScrollTrigger.create({ trigger: '#forjas', start: 'center center', onEnter: () => carregar(3) });
  ScrollTrigger.create({ trigger: '#herois', start: 'top bottom', onEnter: () => carregar(6) });
  const andar = gsap.to(trilho, { x: () => -(paineis.length - 1) * innerWidth, ease: 'none', scrollTrigger: {
    trigger: '#fases', start: 'top top', end: 'bottom bottom', scrub: .6, invalidateOnRefresh: true,
    onUpdate: s => carregar(Math.ceil(s.progress * 9) + 3), onEnter: () => carregar(4),
  } });
  let brasaN = 0;
  paineis.forEach((p, i) => {
    const eixo = (start, end) => ({ containerAnimation: andar, trigger: p, start, end, scrub: true });
    gsap.fromTo($('.cena', p), { x: () => i ? -innerWidth * .28 : 0 }, { x: () => innerWidth * .28, ease: 'none', scrollTrigger: { ...eixo(i ? 'left right' : 'left left', 'right left'), invalidateOnRefresh: true } });
    const chefe = $('.chefe', p), menores = $$('.menor', p), tit = $('.titulo', p);
    if (i) {
      if (chefe) gsap.from(chefe, { x: () => innerWidth * .3, scale: .72, transformOrigin: '50% 100%', ease: 'power1.out', scrollTrigger: eixo('left 85%', 'left 12%') });
      if (menores.length) gsap.from(menores, { yPercent: 70, opacity: 0, duration: .5, stagger: .12, ease: 'back.out(1.7)', scrollTrigger: { containerAnimation: andar, trigger: p, start: 'left 45%', toggleActions: 'play none none reverse' } });
      const t = SplitText.create($('h3', p), { type: 'words', aria: 'auto' });
      gsap.from([$('p', tit), ...t.words], { y: 46, opacity: 0, duration: .55, stagger: .07, ease: 'power3.out', scrollTrigger: { containerAnimation: andar, trigger: p, start: 'left 55%', toggleActions: 'play none none reverse' } });
    }
    if (chefe) gsap.to(chefe, { skewX: 1.6, duration: 1.3 + (i % 3) * .2, yoyo: true, repeat: -1, ease: 'sine.inOut' });
    menores.forEach((m, k) => gsap.to(m, { rotate: k ? 2 : -2, transformOrigin: '50% 100%', duration: 1 + k * .25, yoyo: true, repeat: -1, ease: 'sine.inOut' }));
    if (FASES[i][4]) {
      const ic = icones[brasaN++];
      ScrollTrigger.create({ containerAnimation: andar, trigger: p, start: i === 9 ? 'left 4%' : 'left -25%',
        onEnter: () => { ic.classList.add('acesa'); const r = ic.getBoundingClientRect(); estourar((r.left + r.width / 2) / L, (r.top + r.height / 2) / A, 34, .55); gsap.fromTo(ic, { scale: 1.9 }, { scale: 1, duration: .6, ease: 'back.out(2)' }); },
        onLeaveBack: () => ic.classList.remove('acesa') });
    }
  });

  // ceifador: primeiro só os olhos
  cena('#ceifador', { start: 'top 40%' })
    .fromTo('.olho', { scaleY: 0, opacity: 0 }, { scaleY: 1, opacity: 1, duration: .14, ease: 'power2.out' }, .16)
    .fromTo('#ceifador .fala', { opacity: 0 }, { opacity: 1, duration: .1 }, .3)
    .fromTo('#ceifador .fala span', { opacity: 0 }, { opacity: 1, duration: .1 }, .46)
    .fromTo('.vulto img', { filter: 'brightness(0)' }, { filter: 'brightness(1)', duration: .3 }, .5)
    .fromTo('.vulto', { scale: .82, transformOrigin: '58% 20%' }, { scale: 1.12, duration: 1 }, 0)
    .to(chama, { ar: 0, duration: .1 }, 0);
  gsap.to('.olho', { filter: 'brightness(.35)', duration: .11, repeat: -1, yoyo: true, repeatDelay: 2.7, ease: 'none' });

  // jogo: as fotos sobem quando a seção chega
  $$('.fotos figure').forEach(f => gsap.from(f, { y: 60, opacity: 0, duration: .7, ease: 'power3.out', scrollTrigger: { trigger: f, start: 'top 88%' } }));

  // final: a forja reacende
  ScrollTrigger.create({ trigger: '#final', start: 'top 35%',
    onEnter: () => { estourar(.5, .82, 120, 1.5); },
    onLeaveBack: () => gsap.to(chama, { tam: 0, ar: 0, duration: .3, overwrite: 'auto' }) });
  ScrollTrigger.create({ trigger: '#final', start: 'top 35%', end: 'max', onUpdate: posicionar, onEnter: () => { posicionar(); gsap.to(chama, { tam: emPe ? .34 : .25, ar: 1, duration: .9, ease: 'back.out(1.5)', overwrite: 'auto' }); } });
  function posicionar() { const r = $('.roda').getBoundingClientRect(); chama.x = .5; chama.y = (r.bottom - r.height * .04) / A; }
  gsap.from('.chamado > *', { y: 50, opacity: 0, duration: .8, stagger: .12, ease: 'power3.out', scrollTrigger: { trigger: '#final', start: 'top 45%', toggleActions: 'play none none reverse' } });
  gsap.from('.roda img', { yPercent: 40, opacity: 0, duration: .7, stagger: .1, ease: 'back.out(1.5)', scrollTrigger: { trigger: '#final', start: 'top 35%', toggleActions: 'play none none reverse' } });

  document.fonts.ready.then(() => ScrollTrigger.refresh());
})();
