// Guia para pôr o jogo na tela de início do iPhone, onde ele abre sem as barras do Safari.
import { L, A, COR } from './cores.js';
import { texto, painel } from './interface.js';
import { chapa } from './chapas.js';
import { tocar } from './som.js';

// Os dois desenhos do Safari, num quadrado de 100 x 100 em volta de (0, 0).
function compartilhar(g) {
  g.lineStyle(7, COR.ouroN, 1).beginPath().moveTo(-16, -14).lineTo(-32, -14).lineTo(-32, 46).lineTo(32, 46).lineTo(32, -14).lineTo(16, -14).strokePath();
  g.lineBetween(0, 14, 0, -44).beginPath().moveTo(-17, -28).lineTo(0, -46).lineTo(17, -28).strokePath();
}
const adicionar = (g) => g.lineStyle(7, COR.ouroN, 1).strokeRoundedRect(-44, -44, 88, 88, 16).lineBetween(0, -22, 0, 22).lineBetween(-22, 0, 22, 0);

export function botaoInstalar(scene, x = 50, y = 50) {
  const f = scene.add.image(x, y, chapa(scene, 60, 60, 'comum')).setDepth(7000), g = scene.add.graphics().setPosition(x, y).setScale(0.4).setDepth(7001);
  compartilhar(g);
  f.setInteractive({ useHandCursor: true }).on('pointerup', () => { tocar(scene, 'toque', 0.35); abrir(scene); });
  return f;
}

// Os dois passos, da esquerda para a direita. Um toque em qualquer lugar fecha.
function abrir(scene) {
  const ct = scene.add.container(0, 0).setDepth(9000);
  const veu = scene.add.rectangle(0, 0, L, A, COR.noite, 0.82).setOrigin(0).setInteractive(); // segura o toque
  const passo = (x, desenho, nome) => {
    const g = scene.add.graphics().setPosition(x, 320);
    desenho(g);
    return [g, texto(scene, x, 440, nome, 34)];
  };
  const seta = scene.add.graphics().lineStyle(8, COR.ouroN, 1).lineBetween(520, 320, 610, 320).beginPath().moveTo(585, 296).lineTo(612, 320).lineTo(585, 344).strokePath();
  ct.add([veu, painel(scene, L / 2, A / 2, 960, 320), ...passo(360, compartilhar, 'Compartilhar'), seta, ...passo(860, adicionar, 'Adicionar à Tela de Início')]);
  let desceu = false;
  veu.on('pointerdown', (p, lx, ly, ev) => { ev.stopPropagation(); desceu = true; });
  veu.on('pointerup', () => { if (desceu) ct.destroy(); });
}
