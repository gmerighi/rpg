import { Carga, L, A } from './base.js';
import { Titulo, Intro, Dialogo, Resultado, Grupo } from './telas.js';
import { Mapa } from './mapa.js';
import { Vila } from './vila.js';
import { Turnos } from './turnos.js';
import { Tatico } from './tatico.js';

window.jogo = new Phaser.Game({
  type: Phaser.AUTO, parent: 'jogo', width: L, height: A, backgroundColor: '#0a0708',
  scale: { mode: Phaser.Scale.FIT, autoCenter: Phaser.Scale.CENTER_BOTH },
  loader: { imageLoadType: 'HTMLImageElement' }, // o padrão usa blob:, que a política de segurança do site bloqueia
  scene: [Carga, Titulo, Intro, Mapa, Vila, Turnos, Tatico, Resultado, Grupo, Dialogo],
});
