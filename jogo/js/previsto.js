// Luta em turnos: ao lado do golpe anunciado, o dano médio que o alvo levaria agora. Vermelho quando derruba.
import { GOLPES, danoEm, ataqueDe, quemLeva } from './dados.js';
import { COR } from './cores.js';
import { prepara } from './monstros.js';
import { texto } from './interface.js';

// `livres`: quantos heróis o monstro pode atingir (com um só, o engolir vira martelo, como em turnos.js).
// `antes`: os golpes que saem primeiro na mesma vez; no mesmo herói, o chicote já derrubou a defesa e o ácido já abriu a guarda.
export function danoPrevisto(e, golpe, livres, antes = []) {
  const cfg = GOLPES[golpe.id === 'engolir' && livres < 2 ? 'martelo' : golpe.id];
  const alvo = { ...golpe.alvo };
  if (cfg.quebraDefesa) alvo.defendendo = false; // o Chicote e o Quebra-escudo derrubam a defesa antes
  for (const { id } of antes.filter((a) => a.alvo === golpe.alvo)) {
    if (GOLPES[id].quebraDefesa) alvo.defendendo = false;
    if (id === 'acido' && !alvo.defendendo) alvo.acido = true;
  }
  const [quem, k] = quemLeva(golpe.alvo); // Guardar: o número é o que o Paladino leva
  return danoEm(quem === golpe.alvo ? alvo : quem, Math.max(1, Math.round(ataqueDe(e) * cfg.mult)) * k, cfg) * (cfg.golpes ?? 1); // as mesmas contas de `rolar` no sorteio do meio
}

// `x` e `y`: os mesmos dos ícones do golpe, em `avisos`.
// O desenho do golpe anunciado: o mesmo nome de golpe muda de ícone conforme quem bate.
export const iconeDoGolpe = (e, id) => (id === 'chicote' && (e.base ?? e.tex) === 'blue-slime' ? 'chicote-azul' : id === 'montante' && e.tex === 'dark-knight' ? 'montante-dark-knight' : id);
export function mostrarPrevisto(scene, e, golpe, x, y) {
  const livres = golpe?.alvo ? scene.livres() : [];
  if (!golpe?.alvo || !livres.includes(golpe.alvo)) { e.previsto?.setVisible(false); return; }
  e.previsto ??= texto(scene, 0, 0, '', 26).setDepth(5002);
  const dano = danoPrevisto(e, golpe, livres.length), cor = dano >= quemLeva(golpe.alvo)[0].vida ? '#ff5a4a' : COR.osso;
  e.previsto.setVisible(true).setText(String(dano));
  if (e.previsto.style.color !== cor) e.previsto.setColor(cor);
  // depois do retrato; se passaria da borda com a câmera perto, vai para cima dele
  const meio = x + 188 + e.previsto.width / 2;
  if (meio + e.previsto.width / 2 > 1190) e.previsto.setPosition(x + 158, y - 42);
  else e.previsto.setPosition(meio, y);
}

// O maior `x` com que os outros golpes ainda cabem ao lado do primeiro, sem contar a largura do dano dele.
export const ATE_ONDE_CABE = 901;
// O que o dano dos golpes menores pede a mais de lado: até 28 px (dois dígitos) ele cabe no limite acima; com três, o anúncio chega a diferença para a esquerda.
export const sobraDoDano = (e) => Math.max(0, ...(e.menores ?? []).map((m) => (m.dano.visible ? Math.ceil(m.dano.width) - 28 : 0)));
// Os outros golpes da vez, menores: ícone, retrato e dano, à direita do primeiro. Sem espaço até a borda, vão para baixo do nome.
// Com os golpes anunciados acima da cabeça (`e.acima`), o segundo vai à direita do nome, por cima do primeiro. O terceiro fica embaixo do segundo.
export function mostrarSeguintes(scene, sinais, e, primeiro, x) {
  const golpes = primeiro ? [primeiro, ...e.depois] : [], livres = primeiro ? scene.livres() : [];
  e.menores ??= [0, 1].map(() => ({ rosto: scene.add.image(0, 0, 'retrato-warrior').setDepth(5002), dano: texto(scene, 0, 0, '', 21).setOrigin(0, 0.5).setDepth(5002) }));
  const largo = e.previsto?.visible ? e.previsto.width : 0, ao = x + 192 + largo, cabe = x <= ATE_ONDE_CABE - largo - sobraDoDano(e);
  e.menores.forEach(({ rosto, dano: conta }, k) => {
    const golpe = golpes[k + 1], mira = !!golpe?.alvo && livres.includes(golpe.alvo);
    rosto.setVisible(mira); conta.setVisible(mira);
    if (!golpe) return;
    const x0 = e.acima ? e.aviso.x + e.aviso.displayWidth + 4 : cabe ? ao : x + 66 + k * 20; // embaixo, o terceiro sai de cima do nome do monstro
    const y = (e.acima ? e.aviso.y : cabe ? e.casa.y - (golpes.length > 2 ? 42 : 50) : e.aviso.y + e.aviso.displayHeight / 2 + 15) + k * 32;
    sinais.por(iconeDoGolpe(e, golpe.id), x0 + 18, y, 34);
    if (!mira) return;
    // o que só se prepara nesta vez não soma com os de antes: o golpe dele cai na seguinte. Soma por quem leva: o golpe guardado cai no Paladino
    const antes = golpes.slice(0, k + 1), dano = danoPrevisto(e, golpe, livres.length, antes);
    const soma = dano + (prepara(golpe) ? 0 : antes.reduce((n, g, i) => n + (g.alvo && quemLeva(g.alvo)[0] === quemLeva(golpe.alvo)[0] ? danoPrevisto(e, g, livres.length, antes.slice(0, i)) : 0), 0));
    rosto.setPosition(x0 + 53, y).setTexture(`retrato-${quemLeva(golpe.alvo)[0].cls}`).setDisplaySize(32, 32);
    conta.setPosition(x0 + 73, y).setText(String(dano));
    const cor = soma >= quemLeva(golpe.alvo)[0].vida ? '#ff5a4a' : COR.osso;
    if (conta.style.color !== cor) conta.setColor(cor);
  });
}
