import { Boot } from './common.js';
import { Menu } from './menu.js';
import { Acao } from './acao.js';
import { Turnos } from './turnos.js';
import { Tatico } from './tatico.js';
import { Plataforma } from './plataforma.js';

window.jogo = new Phaser.Game({
  type: Phaser.AUTO,
  parent: 'jogo',
  width: 1280,
  height: 720,
  backgroundColor: '#0b0d14',
  scale: { mode: Phaser.Scale.FIT, autoCenter: Phaser.Scale.CENTER_BOTH },
  physics: { default: 'arcade', arcade: { gravity: { y: 0 }, debug: false } },
  input: { activePointers: 4 },
  scene: [Boot, Menu, Acao, Turnos, Tatico, Plataforma],
});
