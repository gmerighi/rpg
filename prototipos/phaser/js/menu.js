import { texto, botao } from './common.js';

export class Menu extends Phaser.Scene {
  constructor() { super('Menu'); }
  create() {
    this.add.rectangle(640, 360, 1280, 720, 0x141a30);
    const g = this.add.graphics();
    g.fillStyle(0x1d2548, 1).fillRect(0, 440, 1280, 280);
    texto(this, 640, 110, 'RPG', 72);
    const itens = [['Turnos', 'Turnos'], ['Tático', 'Tatico']];
    itens.forEach(([r, cena], i) => {
      const x = 340 + i * 600, y = 340;
      botao(this, x, y, 520, 130, r, () => this.scene.start(cena), { tam: 44 });
    });
    // heróis em fila na base, só de enfeite
    ['warrior', 'mage', 'rogue', 'dwarf'].forEach((c, i) => {
      const s = this.add.sprite(430 + i * 140, 690, `${c}-idle-1`).setOrigin(0.5, 1);
      s.setScale(110 / s.height).play(`${c}-idle`);
    });
  }
}
