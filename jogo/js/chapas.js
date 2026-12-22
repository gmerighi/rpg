// Chapas de ferro da interface: desenhadas uma vez em canvas e guardadas como textura, por tipo e tamanho.
// Cantos cortados, filete de metal e corpo em degradê. A brasa fica só para a ação principal.
const FILETE = { ouro: ['#ffe3a0', '#c98f45', '#7d4c1c'], aco: ['#a39aa6', '#675f6d', '#3a343f'], fraco: ['#6d5a45', '#4d3d33', '#33272a'] };
const TIPOS = {
  comum: { corpo: ['#49343c', '#2a1c22'], filete: 'ouro' },
  'comum-sobre': { corpo: ['#5d434c', '#36242b'], filete: 'ouro' },
  'comum-baixo': { corpo: ['#1f1419', '#35242a'], filete: 'ouro' },
  principal: { corpo: ['#e2722a', '#97340f'], filete: 'ouro', brasa: 0.55 },
  'principal-sobre': { corpo: ['#f58a3a', '#ac3f13'], filete: 'ouro', brasa: 0.8 },
  'principal-baixo': { corpo: ['#8f3210', '#c4541a'], filete: 'ouro', brasa: 0.3 },
  perigo: { corpo: ['#a3303a', '#5a141f'], filete: 'ouro' },
  'perigo-sobre': { corpo: ['#bd3f49', '#701a27'], filete: 'ouro' },
  'perigo-baixo': { corpo: ['#4b1019', '#7f2430'], filete: 'ouro' },
  desligado: { corpo: ['#2c2428', '#1d1619'], filete: 'fraco' },
  painel: { corpo: ['rgba(38,25,30,.95)', 'rgba(18,11,14,.95)'], filete: 'ouro', rebites: true },
  casa: { corpo: ['#150d11', '#281b21'], filete: 'fraco', funda: true },
  'casa-cheia': { corpo: ['#1f1419', '#38262d'], filete: 'aco', funda: true },
  aba: { corpo: ['#2b1d23', '#1a1115'], filete: 'fraco' },
  'aba-ativa': { corpo: ['#5a4038', '#2f1f22'], filete: 'ouro' },
};
const SOBRA = 6; // folga em volta, para a sombra caber

function contorno(g, x, y, w, h, c) {
  g.beginPath();
  g.moveTo(x + c, y); g.lineTo(x + w - c, y); g.lineTo(x + w, y + c); g.lineTo(x + w, y + h - c);
  g.lineTo(x + w - c, y + h); g.lineTo(x + c, y + h); g.lineTo(x, y + h - c); g.lineTo(x, y + c);
  g.closePath();
}
function vertical(g, y, h, cores) {
  const d = g.createLinearGradient(0, y, 0, y + h);
  cores.forEach((c, i) => d.addColorStop(i / (cores.length - 1), c));
  return d;
}

export function chapa(scene, w, h, tipo, borda = null) {
  const nome = `chapa-${tipo}-${w}x${h}${borda ?? ''}`;
  if (scene.textures.exists(nome)) return nome;
  const t = TIPOS[tipo], tex = scene.textures.createCanvas(nome, w + SOBRA * 2, h + SOBRA * 2), g = tex.getContext();
  const c = Math.min(14, Math.round(Math.min(w, h) * 0.17)), x = SOBRA, y = SOBRA;
  contorno(g, x - 2, y - 1, w + 4, h + 5, c + 1); g.fillStyle = 'rgba(10,7,8,.85)'; g.fill(); // sombra dura, como no traço da arte
  contorno(g, x, y, w, h, c); g.fillStyle = borda ?? vertical(g, y, h, FILETE[t.filete]); g.fill();
  const e = borda ? 4 : 3; // espessura do filete
  g.save();
  contorno(g, x + e, y + e, w - e * 2, h - e * 2, c - 1); g.clip();
  g.globalCompositeOperation = 'destination-out'; g.fillStyle = '#000'; g.fillRect(x, y, w, h); // o corpo pode ser translúcido
  g.globalCompositeOperation = 'source-over';
  g.fillStyle = vertical(g, y, h, t.corpo); g.fillRect(x, y, w, h);
  if (t.brasa) {
    const r = g.createRadialGradient(x + w / 2, y + h * 1.1, 0, x + w / 2, y + h * 1.1, w * 0.55);
    r.addColorStop(0, `rgba(255,196,96,${t.brasa})`); r.addColorStop(1, 'rgba(255,122,42,0)');
    g.fillStyle = r; g.fillRect(x, y, w, h);
  }
  g.lineWidth = 2;
  contorno(g, x + e + 1, y + e + 1, w - e * 2 - 2, h - e * 2 - 2, c - 1);
  g.strokeStyle = t.funda ? 'rgba(0,0,0,.6)' : vertical(g, y, h, ['rgba(255,236,200,.3)', 'rgba(255,236,200,.03)', 'rgba(0,0,0,.35)']); g.stroke();
  g.restore();
  if (t.rebites) for (const [px, py] of [[x + 19, y + 19], [x + w - 19, y + 19], [x + 19, y + h - 19], [x + w - 19, y + h - 19]]) {
    g.beginPath(); g.arc(px, py + 1, 6, 0, 7); g.fillStyle = '#0a0708'; g.fill();
    const r = g.createRadialGradient(px - 1.5, py - 1.5, 0, px, py, 5);
    r.addColorStop(0, '#ffe3a0'); r.addColorStop(1, '#8a5a26');
    g.beginPath(); g.arc(px, py, 4.5, 0, 7); g.fillStyle = r; g.fill();
  }
  tex.refresh();
  return nome;
}
