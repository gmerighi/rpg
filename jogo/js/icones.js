// Ícones das lutas desenhados por código: fraquezas, golpes anunciados e estados. `desenhar` serve para o quadro que se refaz a cada passo.
const NOITE = 0x0a0708;
// partes do corpo: a silhueta do slime com o pedaço aceso
function corpo(g, x, y, r, parte) {
  const cor = (p) => (p === parte ? 0xffd76a : 0x5b5563);
  g.fillStyle(NOITE, 1).fillEllipse(x, y + r * 0.12, r * 1.75, r * 1.55);
  g.fillStyle(cor('base'), 1).fillEllipse(x, y + r * 0.45, r * 1.5, r * 0.75);
  g.fillStyle(cor('cabeca'), 1).fillEllipse(x, y - r * 0.18, r * 1.15, r * 0.85);
  g.fillStyle(NOITE, 1).fillCircle(x, y + r * 0.2, r * 0.36).fillStyle(cor('nucleo'), 1).fillCircle(x, y + r * 0.2, r * 0.27);
}
const gota = (g, x, y, r) => g.fillCircle(x, y + r * 0.25, r * 0.6).fillTriangle(x - r * 0.52, y, x + r * 0.52, y, x, y - r * 0.9);
const FORMAS = {
  cabeca: (g, x, y, r) => corpo(g, x, y, r, 'cabeca'),
  nucleo: (g, x, y, r) => corpo(g, x, y, r, 'nucleo'),
  base: (g, x, y, r) => corpo(g, x, y, r, 'base'),
  corte: (g, x, y, r) => {
    g.lineStyle(r * 0.5, NOITE, 1).lineBetween(x - r * 0.7, y + r * 0.7, x + r * 0.7, y - r * 0.7).lineStyle(r * 0.26, 0xdfe6ee, 1).lineBetween(x - r * 0.65, y + r * 0.65, x + r * 0.7, y - r * 0.7);
    g.lineStyle(r * 0.24, 0xf2c46b, 1).lineBetween(x - r * 0.62, y + r * 0.08, x - r * 0.08, y + r * 0.62);
  },
  fogo: (g, x, y, r) => { gota(g.fillStyle(NOITE, 1), x, y, r * 1.15); gota(g.fillStyle(0xff6a1f, 1), x, y, r); gota(g.fillStyle(0xffd76a, 1), x, y + r * 0.3, r * 0.5); },
  perfuracao: (g, x, y, r) => {
    g.lineStyle(r * 0.42, NOITE, 1).lineBetween(x - r * 0.85, y, x + r * 0.5, y).lineStyle(r * 0.2, 0xc79a5f, 1).lineBetween(x - r * 0.8, y, x + r * 0.4, y);
    g.fillStyle(NOITE, 1).fillTriangle(x + r * 0.2, y - r * 0.55, x + r * 0.2, y + r * 0.55, x + r, y).fillStyle(0xdfe6ee, 1).fillTriangle(x + r * 0.3, y - r * 0.36, x + r * 0.3, y + r * 0.36, x + r * 0.86, y);
    g.lineStyle(r * 0.18, 0xff7d68, 1).lineBetween(x - r * 0.9, y - r * 0.4, x - r * 0.5, y).lineBetween(x - r * 0.9, y + r * 0.4, x - r * 0.5, y);
  },
  impacto: (g, x, y, r) => {
    g.lineStyle(r * 0.42, NOITE, 1).lineBetween(x, y - r * 0.2, x, y + r * 0.95).lineStyle(r * 0.22, 0xc79a5f, 1).lineBetween(x, y - r * 0.2, x, y + r * 0.9);
    g.fillStyle(NOITE, 1).fillRect(x - r * 0.9, y - r * 0.9, r * 1.8, r * 0.95).fillStyle(0xa9b2bd, 1).fillRect(x - r * 0.78, y - r * 0.78, r * 1.56, r * 0.7);
  },
  acido: (g, x, y, r) => { gota(g.fillStyle(NOITE, 1), x, y, r * 1.15); gota(g.fillStyle(0x7ddc3c, 1), x, y, r); g.fillStyle(0xe6ffb0, 1).fillCircle(x - r * 0.18, y + r * 0.3, r * 0.17); },
  chicote: (g, x, y, r) => {
    for (const [cor, w] of [[NOITE, 0.62], [0x4fc44a, 0.36]]) g.lineStyle(r * w, cor, 1).beginPath().arc(x, y + r * 0.1, r * 0.62, 0.6, 4.9).strokePath();
    g.fillStyle(0x4fc44a, 1).fillCircle(x + r * 0.2, y - r * 0.52, r * 0.3);
  },
  martelo: (g, x, y, r) => {
    g.lineStyle(r * 0.5, NOITE, 1).lineBetween(x, y - r * 0.2, x, y + r * 0.95).lineStyle(r * 0.3, 0x2f7fd6, 1).lineBetween(x, y - r * 0.2, x, y + r * 0.9);
    g.fillStyle(NOITE, 1).fillEllipse(x, y - r * 0.4, r * 2, r * 1.15).fillStyle(0x4fa3ea, 1).fillEllipse(x, y - r * 0.4, r * 1.75, r * 0.9).fillStyle(0xbfe6ff, 1).fillEllipse(x - r * 0.35, y - r * 0.6, r * 0.55, r * 0.22);
  },
  engolir: (g, x, y, r) => {
    g.fillStyle(NOITE, 1).fillCircle(x, y, r).fillStyle(0x4fa3ea, 1).fillCircle(x, y, r * 0.86).fillStyle(NOITE, 1).fillEllipse(x, y + r * 0.12, r * 1.2, r * 0.95);
    g.fillStyle(0xffffff, 1).fillTriangle(x - r * 0.45, y - r * 0.22, x - r * 0.12, y - r * 0.32, x - r * 0.27, y + r * 0.12).fillTriangle(x + r * 0.45, y - r * 0.22, x + r * 0.12, y - r * 0.32, x + r * 0.27, y + r * 0.12);
  },
  fusao: (g, x, y, r) => {
    g.fillStyle(NOITE, 1).fillCircle(x - r * 0.4, y, r * 0.68).fillCircle(x + r * 0.4, y, r * 0.68);
    g.fillStyle(0x4fc44a, 1).fillCircle(x - r * 0.42, y, r * 0.54).fillStyle(0x4fa3ea, 1).fillCircle(x + r * 0.42, y, r * 0.54).fillStyle(0xeaffff, 1).fillEllipse(x, y, r * 0.3, r * 0.75);
  },
  atordoado: (g, x, y, r) => {
    for (let i = 0; i < 3; i++) { const a = i * 2.1 - 1.57, cx = x + Math.cos(a) * r * 0.5, cy = y + Math.sin(a) * r * 0.5; g.fillStyle(NOITE, 1).fillCircle(cx, cy, r * 0.44).fillStyle(0xffe27a, 1).fillCircle(cx, cy, r * 0.3); }
  },
  defender: (g, x, y, r) => {
    for (const [k, cor] of [[1.15, NOITE], [1, 0xc9d3dc], [0.62, 0x5f7486]]) g.fillStyle(cor, 1).fillPoints([[-0.8, -0.85], [0, -1.05], [0.8, -0.85], [0.72, 0.2], [0, 1.05], [-0.72, 0.2]].map(([a, b]) => ({ x: x + a * r * k, y: y + b * r * k })), true);
  },
  pocao: (g, x, y, r) => {
    g.fillStyle(NOITE, 1).fillCircle(x, y + r * 0.25, r * 0.9).fillRect(x - r * 0.42, y - r * 1.1, r * 0.84, r).fillStyle(0xe6ddd0, 1).fillCircle(x, y + r * 0.25, r * 0.74).fillRect(x - r * 0.26, y - r * 0.95, r * 0.52, r * 0.7);
    g.fillStyle(0xe2473f, 1).fillCircle(x, y + r * 0.32, r * 0.56).fillStyle(0xffb3a6, 1).fillCircle(x - r * 0.2, y + r * 0.12, r * 0.14);
  },
  voltar: (g, x, y, r) => { g.fillStyle(0xf0e4cf, 1).fillTriangle(x - r, y, x, y - r * 0.85, x, y + r * 0.85).fillRect(x - r * 0.1, y - r * 0.28, r * 0.95, r * 0.56); },
  alvo: (g, x, y, r) => { g.lineStyle(r * 0.3, NOITE, 1).lineBetween(x - r * 0.7, y, x + r * 0.5, y).lineStyle(r * 0.18, 0xff7d68, 1).lineBetween(x - r * 0.7, y, x + r * 0.4, y).fillStyle(0xff7d68, 1).fillTriangle(x + r * 0.2, y - r * 0.4, x + r * 0.2, y + r * 0.4, x + r * 0.8, y); },
};
export const desenhar = (g, id, x, y, r) => FORMAS[id](g, x, y, r);
export function icone(scene, id, x, y, r) {
  const g = scene.add.graphics({ x, y });
  desenhar(g, id, 0, 0, r);
  return g;
}
