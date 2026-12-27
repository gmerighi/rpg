import { L, A } from './cores.js';
import { caberNaTela, atualizarAoVoltar } from './aparelho.js';
import { Carga } from './cenas/carga.js';
import { Titulo, Intro, Dialogo, Grupo } from './cenas/telas.js';
import { Resultado } from './cenas/resultado.js';
import { Mochila } from './cenas/mochila.js';
import { Livro } from './cenas/livro.js';
import { Mapa } from './cenas/mapa.js';
import { Vila } from './cenas/vila.js';
import { Cidade } from './cenas/cidade.js';
import { Loja } from './cenas/loja.js';
import { Magias } from './cenas/magias.js';
import { Turnos } from './cenas/turnos.js';
import { Tatico } from './cenas/tatico.js';
import { Volumes } from './volumes.js';
import { iniciarConta } from './telas-conta.js';

performance.setResourceTimingBufferSize?.(4000); // a lista do que guardar para abrir sem internet sai daí, e o padrão corta em 250
window.jogo = new Phaser.Game({
  type: Phaser.AUTO, parent: 'jogo', width: L, height: A, backgroundColor: '#0a0708',
  scale: { mode: Phaser.Scale.FIT, autoCenter: Phaser.Scale.CENTER_BOTH },
  loader: { imageLoadType: 'HTMLImageElement' }, // o padrão usa blob:, que a política de segurança do site bloqueia
  scene: [Carga, Titulo, Intro, Mapa, Vila, Cidade, Loja, Turnos, Tatico, Resultado, Grupo, Mochila, Magias, Livro, Dialogo, Volumes],
});
window.jogo.events.once(Phaser.Core.Events.READY, () => { caberNaTela(window.jogo); atualizarAoVoltar(window.jogo); iniciarConta(window.jogo); });
