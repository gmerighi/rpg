// Ajustes ao aparelho: caber na parte visível da tela e guardar o jogo para abrir sem internet.
import { VERSAO } from './versao.js';
import { gancho } from './progresso.js';

// No iPhone as barras do Safari ficam por cima da página: a altura vem do que está visível de fato, e não da janela.
// `estilo.css` já limita a 100svh (a tela com todas as barras) e desconta a borda de baixo; aqui só encolhe mais, se preciso.
// Ao voltar para o app, o iPhone às vezes informa altura zero, e não avisa quando ela volta: medida assim não vale.
const MINIMO = 150;
export function caberNaTela(jogo) {
  const caixa = document.getElementById('jogo'), v = window.visualViewport;
  const altura = () => {
    const h = [v?.height, window.innerHeight, document.documentElement.clientHeight].find((n) => n >= MINIMO);
    if (h) return Math.floor(h);
    const { width: a, height: b } = window.screen; // no iPhone, a medida da tela não muda ao virar
    return caixa.clientWidth > Math.min(a, b) ? Math.min(a, b) : Math.max(a, b);
  };
  const ajustar = () => {
    if (document.hidden || (v && v.scale > 1.01)) return; // escondida, ou ampliada com os dedos: não é a tela que mudou
    const h = altura();
    caixa.style.maxHeight = v ? `${h}px` : '';
    caixa.style.height = '';
    if (caixa.clientHeight < MINIMO) caixa.style.height = `${h}px`; // o svh do estilo.css também pode vir zerado
    window.scrollTo(0, 0);
    jogo.scale.getParentBounds(); // sem isto o Phaser usaria a medida antiga
    jogo.scale.refresh();
  };
  const jaJa = () => [0, 100, 400, 1000, 2500].forEach((ms) => setTimeout(ajustar, ms)); // a medida certa chega um pouco depois
  // fora do lugar: a caixa sem altura, ou o desenho saindo por cima
  const torta = () => caixa.clientHeight < MINIMO || jogo.canvas.getBoundingClientRect().top < -2;
  v?.addEventListener('resize', ajustar);
  window.addEventListener('orientationchange', jaJa);
  window.addEventListener('pageshow', jaJa);
  window.addEventListener('focus', jaJa);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) jaJa(); });
  document.addEventListener('fullscreenchange', () => setTimeout(ajustar, 300));
  setInterval(() => { if (!document.hidden && torta()) ajustar(); }, 1500);
  ajustar();
}

// Safari do iPhone fora do app instalado: é onde o guia da tela de início aparece. Os outros navegadores de lá não mandam "Version/".
export const podeInstalar = () => /iPhone/.test(navigator.userAgent) && /Version\/[\d.]+.*Safari\//.test(navigator.userAgent)
  && !navigator.standalone && !matchMedia('(display-mode: standalone), (display-mode: fullscreen)').matches;

// A versão que está no servidor. Dá erro sem internet.
export async function versaoNoAr() {
  const r = await fetch('js/versao.js?agora', { cache: 'no-store' }), v = r.ok && (await r.text()).match(/VERSAO = '([\d.]+)'/)?.[1]; // o sw.js não guarda este endereço
  if (!v) throw new Error('versão não encontrada');
  return v;
}

// Quem volta ao jogo que ficou aberto pega a versão nova na hora. Só na tela inicial e no mapa, onde nada se perde;
// no meio de uma luta, conversa ou loja, fica para a próxima volta. Sem internet, ou com a mesma versão, nada acontece.
export function atualizarAoVoltar(jogo) {
  const parado = () => {
    const [cena, outra] = jogo.scene.getScenes(true);
    return !!cena && !outra && !cena.saindo && (cena.scene.key === 'Titulo' || (cena.scene.key === 'Mapa' && !cena.camada));
  };
  let vendo = false;
  const conferir = async () => {
    if (document.hidden || vendo || !parado()) return;
    vendo = true;
    try {
      const nova = await versaoNoAr();
      if (nova !== VERSAO && parado()) {
        const { passeio } = jogo.scene.getScenes(true)[0];
        if (passeio) gancho.mover([Math.round(passeio.x), Math.round(passeio.y)]);
        location.reload();
      }
    } catch { /* sem internet: segue na versão aberta */ }
    vendo = false;
  };
  document.addEventListener('visibilitychange', conferir);
  window.addEventListener('pageshow', (e) => { if (e.persisted) conferir(); });
}

// Chamado com tudo carregado: entrega ao sw.js a lista do que o jogo usou, para ele guardar.
// `parcial`: ainda vem mais (vestido.js), então nada do que já estava guardado sai.
export async function guardarParaOffline(parcial = false) {
  if (!('serviceWorker' in navigator)) return;
  try {
    await navigator.serviceWorker.register('sw.js');
    const { active } = await navigator.serviceWorker.ready;
    const usados = performance.getEntriesByType('resource').map((r) => r.name).filter((u) => u.startsWith(location.origin));
    active.postMessage({ versao: VERSAO, parcial, lista: [...new Set([location.origin + location.pathname, ...usados])] });
  } catch { /* sem armazenamento: o jogo segue, só não abre sem internet */ }
}
