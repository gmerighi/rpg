/* A Última Forja: listas da página (personagens, drops, fases) e o carrossel de fotos. Textos e nomes vêm de historia.md. */
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const novo = (tag, attrs = {}, ...filhos) => {
    const e = document.createElement(tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    e.append(...filhos); return e;
  };
  const imagem = (nome, attrs = {}) => novo('img', { alt: '', decoding: 'async', loading: 'lazy', src: `img/${nome}.webp`, ...attrs });

  /* ---------- carrossel: a rolagem lateral é do navegador; as setas e os pontos só levam até a foto ---------- */
  const fotos = $('.fotos'), figuras = [...fotos.children], [antes, depois] = ['.antes', '.depois'].map(s => $(s)), pontos = $('.pontos');
  let atual = 0;
  const ir = n => fotos.scrollTo({ left: figuras[Math.max(0, Math.min(figuras.length - 1, n))].offsetLeft - figuras[0].offsetLeft });
  const marcas = figuras.map((f, i) => { const b = novo('button', { type: 'button', 'aria-label': $('figcaption', f).textContent }); b.addEventListener('click', () => ir(i)); pontos.append(b); return b; });
  const marcar = () => {
    const passo = figuras[1].offsetLeft - figuras[0].offsetLeft; atual = Math.min(figuras.length - 1, Math.round(fotos.scrollLeft / passo));
    marcas.forEach((b, i) => i === atual ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current'));
    antes.disabled = atual === 0; depois.disabled = atual === figuras.length - 1;
  };
  antes.hidden = depois.hidden = false;
  antes.addEventListener('click', () => ir(atual - 1)); depois.addEventListener('click', () => ir(atual + 1));
  fotos.addEventListener('scroll', marcar, { passive: true }); addEventListener('resize', marcar); marcar();

  /* ---------- personagens: folha de quadros por herói; o movimento toca quando a pessoa escolhe ---------- */
  const HEROIS = [
    // nome, folha, fundo, total de quadros, quadros de andar
    ['Guerreiro', 'warrior', 'batalha-4', 11, [1, 0, 2, 0]], ['Mago', 'mage', 'batalha-5', 12, [2, 1, 3, 1]],
    ['Ladino', 'rogue', 'batalha-2', 11, [1, 2]], ['Anão', 'dwarf', 'batalha-3', 11, [1, 0, 2, 0]],
    ['Sacerdotisa', 'priestess', 'batalha-1', 12, [2, 1, 3, 1]], ['Necromante', 'necromancer', 'batalha-6', 12, [2, 1, 3, 1]],
  ];
  for (const [nome, id, fundo, n, andar] of HEROIS) {
    const g = n - 8, corpo = novo('div', { class: 'boneco', role: 'img', 'aria-label': nome });
    const MOV = { // quadros e duração de cada um, em segundos
      Parado: [[0], [0]], Andando: [Array(3).fill(andar).flat(), Array(andar.length * 3).fill(.17)],
      Atacando: [[0, 1, 2, 3, 4, 5].map(i => g + i), [.16, .2, .24, .08, .3, .3]], Defendendo: [[n - 2, n - 1], [.2, 1.2]],
    };
    let relogio = 0;
    const quadro = i => { corpo.style.backgroundPosition = `${i / (n - 1) * 100}% 0`; };
    const tocar = mov => {
      clearTimeout(relogio);
      botoes.forEach(b => b.setAttribute('aria-pressed', b.textContent === mov));
      const [qs, ds] = MOV[mov];
      const passo = i => { if (i === qs.length) return tocar('Parado'); quadro(qs[i]); if (ds[i]) relogio = setTimeout(passo, ds[i] * 1000, i + 1); };
      passo(0);
    };
    const botoes = Object.keys(MOV).map(m => { const b = novo('button', { type: 'button' }, m); b.addEventListener('click', () => tocar(m)); return b; });
    corpo.style.backgroundSize = `${n * 100}% 100%`;
    const painel = novo('article', { class: 'painel' }, imagem(fundo, { class: 'fundo' }), novo('h3', {}, nome), corpo, novo('div', { class: 'movs' }, ...botoes));
    $('.paineis').append(painel); tocar('Parado');
    new IntersectionObserver((e, o) => { if (e.some(x => x.isIntersecting)) { corpo.style.backgroundImage = `url(img/quadros-${id}.webp)`; o.disconnect(); } }, { rootMargin: '600px' }).observe(painel);
  }

  /* ---------- drops: sete níveis, uma arma por herói; os dois heróis novos têm arma até o nível 10 ---------- */
  const NIVEIS = [[1, '#8a6a4a55'], [5, '#c8d0dc44'], [10, '#7fd8a066'], [15, '#5cc8ffaa'], [20, '#ff8a2aaa'], [25, '#52e0d0aa'], [30, '#ffe08acc']];
  const NOME_ARMA = { warrior: 'Espada', mage: 'Cajado', rogue: 'Arco', dwarf: 'Martelo', priestess: 'Cetro', necromancer: 'Lanterna' };
  for (const [n, cor] of NIVEIS) {
    const armas = Object.keys(NOME_ARMA).filter(h => n <= 10 || !['priestess', 'necromancer'].includes(h));
    const linha = novo('li', { class: 'nivel' }, novo('h3', {}, `Nível ${n}`),
      novo('div', { class: armas.length === 4 ? 'armas quatro' : 'armas' }, ...armas.map(h => imagem(`arma-${h}-nivel-${String(n).padStart(2, '0')}`, { alt: `${NOME_ARMA[h]} de nível ${n}` }))));
    linha.style.setProperty('--cor', cor); $('.niveis').append(linha);
  }

  /* ---------- fases ---------- */
  const FASES = [
    // nome, arte de fundo, chefe, inimigos menores, ponto da arte no centro, tinta do fundo
    ['A noite sem fogo', 'batalha-1', 'red-slime', ['green-slime', 'blue-slime'], .42, '#2f3d86'],
    ['A estrada da floresta', 'batalha-1', 'goblin-mage', ['goblin-scout', 'hopper-goblin'], .7, '#c08d68'],
    ['Os mortos acordam', 'batalha-2', 'two-handed-skeleton', ['skeleton-warrior'], .4, '#6674ad'],
    ['O templo enterrado', 'batalha-2', 'skeleton-mage', ['skeleton-warrior'], .3, '#4f8577'],
    ['Os guardiões de pedra', 'batalha-3', 'iron-golem', ['stone-golem', 'moss-golem'], .42, '#fff'],
    ['O exército na mina', 'batalha-3', 'orc-shaman', ['orc-warrior', 'orc-berserker'], .7, '#d09478'],
    ['O inverno sem fim', 'batalha-4', 'glacier-golem', ['ghost-wraith', 'ice-elemental'], .5, '#a9b9e6'],
    ['A cidade que se rendeu', 'batalha-5', 'dark-paladin', ['dark-knight'], .5, '#e2d3f5'],
    ['O caminho de lava', 'batalha-6', 'magma-elemental', ['fire-elemental', 'blue-flame-elemental'], .35, '#fff'],
    ['A última forja', 'cidade-6', 'death-reaper', [], .4, '#e8c9bd'],
  ];
  FASES.forEach(([nome, fundo, chefe, menores, fx, tinta], i) => {
    const arte = imagem(fundo, { class: 'fundo' }); arte.style.objectPosition = `${fx * 100}% 50%`;
    const fase = novo('li', { class: 'fase' }, arte, ...menores.map(m => imagem(m, { class: 'menor' })), imagem(chefe, { class: 'chefe' }),
      novo('div', { class: 'titulo' }, novo('p', {}, `Fase ${i + 1}`), novo('h3', {}, nome)));
    fase.style.setProperty('--tinta', tinta); $('.trilho').append(fase);
  });
})();
