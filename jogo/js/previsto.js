// Luta em turnos: ao lado do golpe anunciado, o dano médio que o alvo levaria agora. Vermelho quando derruba.
import { GOLPES, danoEm } from './dados.js';
import { COR } from './cores.js';
import { texto } from './interface.js';

// `livres`: quantos heróis o monstro pode atingir (com um só, o engolir vira martelo, como em turnos.js).
export function danoPrevisto(e, golpe, livres) {
  const cfg = GOLPES[golpe.id === 'engolir' && livres < 2 ? 'martelo' : golpe.id];
  const alvo = golpe.id === 'chicote' ? { ...golpe.alvo, defendendo: false } : golpe.alvo; // o chicote derruba a defesa antes
  return danoEm(alvo, Math.max(1, Math.round(e.atk * cfg.mult))) * (cfg.golpes ?? 1); // as mesmas contas de `rolar` no sorteio do meio
}

// `x`: o mesmo ponto de partida dos ícones do golpe, em `avisos`.
export function mostrarPrevisto(scene, e, golpe, x) {
  const livres = golpe?.alvo ? scene.livres() : [];
  if (!golpe?.alvo || !livres.includes(golpe.alvo)) { e.previsto?.setVisible(false); return; }
  e.previsto ??= texto(scene, 0, 0, '', 26).setDepth(5002);
  const dano = danoPrevisto(e, golpe, livres.length), cor = dano >= golpe.alvo.vida ? '#ff5a4a' : COR.osso;
  e.previsto.setVisible(true).setText(String(dano));
  if (e.previsto.style.color !== cor) e.previsto.setColor(cor);
  // depois do retrato; se passaria da borda com a câmera perto, vai para cima dele
  const meio = x + 188 + e.previsto.width / 2;
  if (meio + e.previsto.width / 2 > 1190) e.previsto.setPosition(x + 158, e.casa.y - 94);
  else e.previsto.setPosition(meio, e.casa.y - 52);
}
