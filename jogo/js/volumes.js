// Painel do som, aberto pelo botão (som.js) por cima da cena, que fica parada enquanto isso: liga e desliga, música e efeitos.
import { L, A, COR } from './cores.js';
import { painel } from './interface.js';
import { chapa } from './chapas.js';
import { NIVEIS, mudo, volumes, porVolume, alternarSom, desenharFalante, tocar } from './som.js';

const notas = (g) => g.fillStyle(COR.ouroN, 1).fillEllipse(-13, 16, 17, 13).fillEllipse(17, 10, 17, 13).fillRect(-8, -18, 4, 34).fillRect(22, -24, 4, 34)
  .fillPoints([{ x: -8, y: -18 }, { x: 26, y: -24 }, { x: 26, y: -15 }, { x: -8, y: -9 }], true);

export class Volumes extends Phaser.Scene {
  constructor() { super('Volumes'); }
  create({ de }) {
    const fechar = () => { this.scene.resume(de); this.scene.stop(); };
    const veu = this.add.rectangle(0, 0, L, A, COR.noite, 0.6).setOrigin(0).setInteractive();
    let desceu = false; // o dedo que abriu o painel ainda está na tela: só fecha o toque que começou aqui fora
    veu.on('pointerdown', () => { desceu = true; });
    veu.on('pointerup', () => { if (desceu) fechar(); });
    painel(this, L / 2, A / 2, 560, 400).setInteractive(); // tocar no painel não fecha

    const casa = (x, y, w, h, cb) => this.add.image(x, y, chapa(this, w, h, 'comum')).setInteractive({ useHandCursor: true }).on('pointerdown', cb);
    casa(860, 220, 60, 60, () => {}).on('pointerup', fechar);
    this.add.graphics().lineStyle(5, COR.ouroN, 1).lineBetween(848, 208, 872, 232).lineBetween(872, 208, 848, 232);
    casa(L / 2, 240, 150, 70, () => { alternarSom(this); desenhar(); tocar(this, 'toque', 0.35); });
    const falante = this.add.graphics().setPosition(L / 2, 240).setScale(1.5);

    const barras = this.add.graphics();
    notas(this.add.graphics().setPosition(440, 350));
    desenharFalante(this.add.graphics().setPosition(440, 460).setScale(1.5), false);
    const linhas = [['musica', 350], ['efeitos', 460]];
    for (const [qual, y] of linhas) for (let n = 1; n <= NIVEIS; n++) {
      this.add.zone(470 + n * 68, y, 68, 90).setInteractive({ useHandCursor: true }).on('pointerdown', () => {
        porVolume(qual, n === 1 && volumes[qual] === 1 ? 0 : n); // tocar de novo na primeira zera
        desenhar();
        tocar(this, 'toque', 0.6);
      });
    }
    const desenhar = () => {
      desenharFalante(falante, mudo);
      barras.clear();
      for (const [qual, y] of linhas) for (let n = 1; n <= NIVEIS; n++) {
        const alt = 20 + n * 10, x = 444 + n * 68;
        barras.fillStyle(n <= volumes[qual] ? COR.ouroN : 0x4d3d33, mudo ? 0.4 : 1).fillRect(x, y + 34 - alt, 52, alt);
        barras.lineStyle(3, COR.noite, 1).strokeRect(x, y + 34 - alt, 52, alt);
      }
    };
    desenhar();
  }
}
