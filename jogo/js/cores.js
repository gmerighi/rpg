// Medidas da tela e cores, sem depender de mais nada.
export const L = 1280, A = 720;
export const COR = { noite: 0x0a0708, carvao: 0x1a1113, osso: '#f0e4cf', ouro: '#f2c46b', brasa: 0xff7a2a, ouroN: 0xf2c46b };
// Barras: [corpo, brilho de cima]
export const BARRA = { heroi: [0x4fae4a, 0x8ee07a], inimigo: [0xc93a35, 0xff7d68], xp: [0xf0691c, 0xffc061], mp: [0x2f7fd6, 0x8fd0ff] };
// Raridade do item: cor do filete quantos losangos leva e as cores da fumaça.
export const RARIDADE = {
  comum: { cor: '#9a939f', corN: 0x9a939f, marcas: 1, fumaca: [0xb9b2bd, 0x6f6874] }, raro: { cor: '#4fa3ea', corN: 0x4fa3ea, marcas: 2, fumaca: [0x8fd0ff, 0x2f7fd6] },
  epico: { cor: '#b06bff', corN: 0xb06bff, marcas: 3, fumaca: [0xd9a8ff, 0x7a35d6] }, lendario: { cor: '#ff8a2a', corN: 0xff8a2a, marcas: 4, fumaca: [0xffd27a, 0xe2521a] },
};
