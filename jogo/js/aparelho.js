// Ajustes ao aparelho: caber na parte visível da tela e guardar o jogo para abrir sem internet.
import { VERSAO } from './versao.js';
import { jogo as salvo, salvar } from './progresso.js';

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
        if (passeio) { salvo.mapa = [Math.round(passeio.x), Math.round(passeio.y)]; salvar(); }
        location.reload();
      }
    } catch { /* sem internet: segue na versão aberta */ }
    vendo = false;
  };
  document.addEventListener('visibilitychange', conferir);
  window.addEventListener('pageshow', (e) => { if (e.persisted) conferir(); });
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
