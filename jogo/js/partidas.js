// Conta as lutas sem identificar ninguém: avisa o servidor no começo, a cada 30 segundos e no fim.
// Os códigos são sorteados e só existem enquanto a página está aberta. Se o aviso falhar, o jogo segue igual.
const LIGADO = globalThis.location?.hostname === 'forja.glamos.online' && location.pathname.startsWith('/jogar');
const codigo = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, '0')).join('');
const visita = codigo();
let atual = null, relogio = 0;

function avisar() {
  fetch('/api/partida', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(atual), keepalive: true }).catch(() => {});
}
export function comecarLuta(modo) {
  if (!LIGADO) return;
  clearInterval(relogio);
  atual = { id: codigo(), visita, modo };
  avisar();
  relogio = setInterval(() => { if (!document.hidden) avisar(); }, 30000);
}
// Fora das lutas (vila e mapa): conta como tempo de jogo, e não como luta.
export function explorar() { if (atual?.modo !== 'explorar') comecarLuta('explorar'); }
export function terminarLuta(fim) {
  if (!atual) return;
  clearInterval(relogio);
  atual.fim = fim;
  avisar();
  atual = null;
}
// De volta ao título: quem deixou o jogo aberto ali não está jogando.
export function parar() { clearInterval(relogio); atual = null; }
