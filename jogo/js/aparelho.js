// Ajustes ao aparelho: caber na parte visível da tela e guardar o jogo para abrir sem internet.
import { VERSAO } from './versao.js';

// No iPhone as barras do Safari ficam por cima da página: a altura vem do que está visível de fato, e não da janela.
// `estilo.css` já limita a 100svh (a tela com todas as barras) e desconta a borda de baixo; aqui só encolhe mais, se preciso.
export function caberNaTela(jogo) {
  const caixa = document.getElementById('jogo'), v = window.visualViewport;
  const ajustar = () => {
    if (v && v.scale > 1.01) return; // página ampliada com os dedos: não é a tela que mudou
    caixa.style.maxHeight = v ? `${Math.floor(v.height)}px` : '';
    window.scrollTo(0, 0);
    jogo.scale.getParentBounds(); // sem isto o Phaser usaria a medida antiga
    jogo.scale.refresh();
  };
  v?.addEventListener('resize', ajustar);
  // ao virar, o iPhone só informa a medida certa um pouco depois
  window.addEventListener('orientationchange', () => { [100, 400, 1000].forEach((ms) => setTimeout(ajustar, ms)); });
  document.addEventListener('fullscreenchange', () => setTimeout(ajustar, 300));
  ajustar();
}

// Chamado com tudo carregado: entrega ao sw.js a lista do que o jogo usou, para ele guardar.
export async function guardarParaOffline() {
  if (!('serviceWorker' in navigator)) return;
  try {
    await navigator.serviceWorker.register('sw.js');
    const { active } = await navigator.serviceWorker.ready;
    const usados = performance.getEntriesByType('resource').map((r) => r.name).filter((u) => u.startsWith(location.origin));
    active.postMessage({ versao: VERSAO, lista: [...new Set([location.origin + location.pathname, ...usados])] });
  } catch { /* sem armazenamento: o jogo segue, só não abre sem internet */ }
}
