// Ícones das lutas: partes do corpo, tipos de dano, golpes anunciados, estados e botões do leque.
// As artes saem de ferramentas/icones_luta.py (img/icones) e de ferramentas/pecas.py (img/pecas).
import { INIMIGOS, PARTES } from './dados.js';
import { VERSAO } from './versao.js';

const DA_ARTE = ['corte', 'impacto', 'perfuracao', 'fogo', 'acido', 'chicote', 'chicote-azul', 'martelo', 'engolir', 'fusao', 'facada', 'duplo', 'salto', 'adaga', 'espadada', 'escudo', 'montante', 'varrida', 'levantar', 'barreira', 'machadada', 'grito', 'machados', 'soco', 'tremor', 'cipo', 'musgo', 'espectral', 'sugar', 'geada', 'congelar', 'quebra', 'rasgo', 'sombra', 'labareda', 'explosao', 'chama-azul', 'avivar', 'montante-dark-knight', 'selo-sombra', 'selo-avivar'];
const DESENHADOS = ['roubo', 'atordoado', 'alvo', 'defender', 'voltar', 'muralha', 'provocar', 'golpe-de-luz', 'guardar', 'escudada', 'clarao'];
const COM_PARTES = Object.keys(INIMIGOS).filter((m) => INIMIGOS[m].fracos && !INIMIGOS[m].base); // só quem luta em turnos mostra as partes
export function carregarIcones(scene) {
  const pedir = (id, arq) => scene.load.image(`luta-${id}`, `img/${arq}.webp?v=${VERSAO}`);
  for (const id of [...DA_ARTE, ...COM_PARTES.flatMap((m) => Object.keys(PARTES).map((p) => `${p}-${m}`))]) pedir(id, `icones/${id}`);
  for (const id of DESENHADOS) pedir(id, `pecas/icone-${id}`);
}
// `pocao-*`: a arte da própria poção (itens), usada também pelas magias de cura e de MP
export const textura = (id) => (id === 'pocao' ? 'pocao-vida' : id.startsWith('pocao-') || id.startsWith('runa-') ? id : `luta-${id}`);

// Muda a arte e o lugar de uma imagem; `lado`: quanto o maior lado dela ocupa.
export function porIcone(im, id, x, y, lado) {
  im.setTexture(textura(id));
  return im.setPosition(x, y).setScale(lado / Math.max(im.width, im.height));
}
export const icone = (scene, id, x, y, lado) => porIcone(scene.add.image(0, 0, textura(id)), id, x, y, lado);

// Ícones refeitos a cada quadro: `limpar` no começo, `por` em cada um. As imagens são reaproveitadas.
export function iconesDoQuadro(scene, fundura) {
  const lista = [];
  let n = 0;
  return {
    limpar() { n = 0; for (const im of lista) im.setVisible(false); },
    por(...onde) { porIcone(lista[n] ??= scene.add.image(0, 0, textura(onde[0])).setDepth(fundura), ...onde).setVisible(true); n++; },
  };
}
