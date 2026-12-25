// Luta em turnos: ao lado do golpe anunciado, o dano médio que o alvo levaria agora. Vermelho quando derruba.
import { GOLPES, danoEm, ataqueDe } from './dados.js';
import { COR } from './cores.js';
import { prepara } from './monstros.js';
import { texto } from './interface.js';

// `livres`: quantos heróis o monstro pode atingir (com um só, o engolir vira martelo, como em turnos.js).
// `antes`: o golpe que sai primeiro na mesma vez; no mesmo herói, o chicote já derrubou a defesa e o ácido já abriu a guarda.
export function danoPrevisto(e, golpe, livres, antes = null) {
  const cfg = GOLPES[golpe.id === 'engolir' && livres < 2 ? 'martelo' : golpe.id];
  const alvo = { ...golpe.alvo }, mesmo = antes?.alvo === golpe.alvo;
  if (golpe.id === 'chicote' || (mesmo && antes.id === 'chicote')) alvo.defendendo = false; // o chicote derruba a defesa antes
  if (mesmo && antes.id === 'acido' && !alvo.defendendo) alvo.acido = true;
  return danoEm(alvo, Math.max(1, Math.round(ataqueDe(e) * cfg.mult))) * (cfg.golpes ?? 1); // as mesmas contas de `rolar` no sorteio do meio
}

// `x` e `y`: os mesmos dos ícones do golpe, em `avisos`.
export function mostrarPrevisto(scene, e, golpe, x, y) {
  const livres = golpe?.alvo ? scene.livres() : [];
  if (!golpe?.alvo || !livres.includes(golpe.alvo)) { e.previsto?.setVisible(false); return; }
  e.previsto ??= texto(scene, 0, 0, '', 26).setDepth(5002);
  const dano = danoPrevisto(e, golpe, livres.length), cor = dano >= golpe.alvo.vida ? '#ff5a4a' : COR.osso;
  e.previsto.setVisible(true).setText(String(dano));
  if (e.previsto.style.color !== cor) e.previsto.setColor(cor);
  // depois do retrato; se passaria da borda com a câmera perto, vai para cima dele
  const meio = x + 188 + e.previsto.width / 2;
  if (meio + e.previsto.width / 2 > 1190) e.previsto.setPosition(x + 158, y - 42);
  else e.previsto.setPosition(meio, y);
}

// O segundo golpe da vez, menor: ícone, retrato e dano, à direita do primeiro. Sem espaço até a borda, vai para baixo do nome.
// Com os golpes anunciados acima da cabeça (`e.acima`), vai à direita do nome, por cima do primeiro.
export function mostrarSeguinte(scene, sinais, e, golpe, antes, x) {
  e.rosto2 ??= scene.add.image(0, 0, 'retrato-warrior').setDepth(5002);
  e.previsto2 ??= texto(scene, 0, 0, '', 21).setOrigin(0, 0.5).setDepth(5002);
  const livres = golpe?.alvo ? scene.livres() : [], mira = !!golpe?.alvo && livres.includes(golpe.alvo);
  e.rosto2.setVisible(mira); e.previsto2.setVisible(mira);
  if (!golpe) return;
  const largo = e.previsto?.visible ? e.previsto.width : 0, ao = x + 192 + largo, cabe = ao + 100 < 1194;
  const x0 = e.acima ? e.aviso.x + e.aviso.displayWidth + 4 : cabe ? ao : x + 66, y = e.acima ? e.aviso.y : cabe ? e.casa.y - 50 : e.aviso.y + e.aviso.height / 2 + 15;
  sinais.por(golpe.id === 'chicote' && (e.base ?? e.tex) === 'blue-slime' ? 'chicote-azul' : golpe.id, x0 + 18, y, 34);
  if (!mira) return;
  // o que só se prepara nesta vez não soma com o de antes: o golpe dele cai na seguinte
  const dano = danoPrevisto(e, golpe, livres.length, antes), soma = dano + (!prepara(golpe) && antes.alvo === golpe.alvo ? danoPrevisto(e, antes, livres.length) : 0), cor = soma >= golpe.alvo.vida ? '#ff5a4a' : COR.osso;
  e.rosto2.setPosition(x0 + 53, y).setTexture(`retrato-${golpe.alvo.cls}`).setDisplaySize(32, 32);
  e.previsto2.setPosition(x0 + 73, y).setText(String(dano));
  if (e.previsto2.style.color !== cor) e.previsto2.setColor(cor);
}
