// Movimento de quem está parado: o peito respira, a cabeça acompanha, a roupa balança e o cristal do cajado pulsa, com os pés firmes.
// Sai da própria arte, deformada por código em `QUADROS` texturas; vale para qualquer roupa, pose segurada ou monstro.
export const QUADROS = 14, TAXA = 8;
// `desce`: px que os ombros baixam ao soltar o ar; `peito`: quanto ele alarga; `tomba`: px do balanço no alto; `pano`: px do balanço da barra;
// `gosma`: ondula o corpo inteiro; `brilho`: cor que pulsa. Medidas para arte de 200 px de altura.
const JEITO = {
  warrior: { desce: 4.16, peito: 0.029, tomba: 1.56, pano: 2.08 }, paladin: { desce: 4.16, peito: 0.029, tomba: 1.56, pano: 2.08 }, mage: { desce: 3.64, peito: 0.023, tomba: 1.82, pano: 4.68, brilho: 'azul' },
  rogue: { desce: 3.9, peito: 0.026, tomba: 2.21, pano: 2.08 }, dwarf: { desce: 4.42, peito: 0.039, tomba: 1.3, pano: 1.82 }, priestess: { desce: 3.64, peito: 0.023, tomba: 1.82, pano: 3.9 },
  necromancer: { desce: 3.64, peito: 0.023, tomba: 1.82, pano: 3.9, brilho: 'azul' },
  'goblin-scout': { desce: 5.72, peito: 0.039, tomba: 3.12, pano: 3.12 }, 'hopper-goblin': { desce: 6.5, peito: 0.039, tomba: 3.38, pano: 2.86 },
  'goblin-mage': { desce: 5.2, peito: 0.036, tomba: 2.6, pano: 5.2, brilho: 'fogo' },
  'skeleton-warrior': { desce: 4.6, peito: 0.012, tomba: 2.9, pano: 2.6 }, 'temple-guard': { desce: 4.2, peito: 0.012, tomba: 2.3, pano: 2.6 },
  'two-handed-skeleton': { desce: 3.8, peito: 0.012, tomba: 2, pano: 2.3 }, 'skeleton-mage': { desce: 4.4, peito: 0.015, tomba: 2.4, pano: 5.2, brilho: 'azul' },
  'orc-warrior': { desce: 4.4, peito: 0.034, tomba: 2, pano: 2.2 }, 'orc-berserker': { desce: 5, peito: 0.042, tomba: 2.6, pano: 2.4 },
  'stone-golem': { desce: 3.4, peito: 0.016, tomba: 1.2, pano: 0 }, 'moss-golem': { desce: 3.6, peito: 0.018, tomba: 1.4, pano: 1.6 },
  'iron-golem': { desce: 3, peito: 0.012, tomba: 1, pano: 0 }, 'glacial-golem': { desce: 3, peito: 0.012, tomba: 1, pano: 0 }, 'orc-shaman': { desce: 4.4, peito: 0.024, tomba: 2, pano: 4.6, brilho: 'verde' },
  // o Espectro e o Espreitador flutuam: o pano balança muito e o corpo quase não pesa nos pés
  'ghost-wraith': { desce: 6, peito: 0.012, tomba: 3, pano: 7.5, brilho: 'azul' }, 'shadow-stalker': { desce: 5.4, peito: 0.015, tomba: 3, pano: 6.5 },
  'ice-elemental': { desce: 3.4, peito: 0.016, tomba: 1.2, pano: 0 }, 'dark-knight': { desce: 3.6, peito: 0.018, tomba: 1.4, pano: 2.8 },
  'fire-elemental': { desce: 4.2, peito: 0.03, tomba: 2.2, pano: 3.4, brilho: 'fogo' }, 'blue-flame-elemental': { desce: 4.2, peito: 0.03, tomba: 2.2, pano: 3.4, brilho: 'azul' },
  'green-slime': { gosma: 4.5 }, 'blue-slime': { gosma: 4 }, 'red-slime': { gosma: 3.6 },
};
const suave = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const morro = (centro, largura, x) => Math.max(0, 1 - ((x - centro) / largura) ** 2);
const BRILHA = { azul: (r, g, b) => b > 140 && b > r + 35 && g > 90, verde: (r, g, b) => g > 190 && g > b + 40 && g > r + 25, fogo: (r, g, b) => r > 190 && r > b + 50 && g > 70 && g < r - 20 };

// Desenha em `para` (canvas do mesmo tamanho) o quadro `i` de `px`, os pontos da arte original.
function deformar(px, w, h, j, i, para) {
  const fora = para.createImageData(w, h), s = px.data, d = fora.data, t = (i / QUADROS) * Math.PI * 2, k = h / 200, solta = (1 - Math.cos(t)) / 2, meio = w / 2;
  for (let y = 0; y < h; y++) {
    const alto = 1 - y / h; // 0 nos pés, 1 no alto
    let dy = 0, lado = 0, abre = 0, barra = 0;
    if (j.gosma) {
      lado = j.gosma * k * alto * Math.sin(t - alto * 3);
      dy = j.gosma * 0.7 * k * alto * solta;
      abre = -0.03 * solta * morro(0.3, 0.4, alto);
    } else {
      dy = j.desce * k * suave(0.12, 0.6, alto) * solta;
      lado = j.tomba * k * suave(0.1, 1, alto) * Math.sin(t + 0.6);
      abre = -j.peito * (1 - solta) * morro(0.55, 0.22, alto);
      barra = j.pano * k * morro(0.26, 0.2, alto);
    }
    for (let x = 0; x < w; x++) {
      const borda = (x - meio) / meio;
      const sx = x - lado + (x - meio) * abre - barra * Math.abs(borda) * Math.sin(t - alto * 7 + borda * 1.5), sy = y - dy;
      const x0 = Math.floor(sx), y0 = Math.floor(sy), fx = sx - x0, fy = sy - y0;
      let r = 0, g = 0, b = 0, a = 0;
      for (let n = 0; n < 4; n++) { // mistura dos quatro pontos vizinhos, pesada pela opacidade para não sujar a borda
        const cx = x0 + (n & 1), cy = y0 + (n >> 1);
        if (cx < 0 || cy < 0 || cx >= w || cy >= h) continue;
        const o = (cy * w + cx) * 4, p = ((n & 1) ? fx : 1 - fx) * ((n >> 1) ? fy : 1 - fy) * s[o + 3];
        r += s[o] * p; g += s[o + 1] * p; b += s[o + 2] * p; a += p;
      }
      if (a < 1) continue;
      r /= a; g /= a; b /= a;
      if (j.brilho && alto > 0.5 && BRILHA[j.brilho](r, g, b)) { const luz = 0.34 * (1 + Math.sin(t * 2)) / 2; r += (255 - r) * luz; g += (255 - g) * luz; b += (255 - b) * luz; }
      const o = (y * w + x) * 4;
      d[o] = r; d[o + 1] = g; d[o + 2] = b; d[o + 3] = a;
    }
  }
  para.putImageData(fora, 0, 0);
}

const nome = (chave, i) => `${chave}-parado-${i}`;
// Refaz (ou cria) os quadros da textura `chave`, que é de `quem` (herói ou monstro).
export function fazerParado(textures, chave, quem) {
  const im = textures.get(chave).getSourceImage(), { width: w, height: h } = im, c = document.createElement('canvas');
  c.width = w; c.height = h;
  const g = c.getContext('2d', { willReadFrequently: true });
  g.drawImage(im, 0, 0);
  const px = g.getImageData(0, 0, w, h);
  for (let i = 0; i < QUADROS; i++) {
    const t = textures.exists(nome(chave, i)) ? textures.get(nome(chave, i)) : textures.createCanvas(nome(chave, i), w, h);
    deformar(px, w, h, JEITO[quem], i, t.getContext());
    t.refresh();
  }
  c.width = c.height = 0;
}
export const quadrosParado = (chave) => Array.from({ length: QUADROS }, (_, i) => ({ key: nome(chave, i) }));
// Põe o monstro para se mexer na pose em que está; os quadros são feitos na primeira vez.
export function mexerParado(spr, chave, quem) {
  const { textures, anims } = spr.scene;
  if (!anims.exists(`${chave}-parado`)) {
    fazerParado(textures, chave, quem);
    anims.create({ key: `${chave}-parado`, frames: quadrosParado(chave), frameRate: TAXA, repeat: -1 });
  }
  spr.play({ key: `${chave}-parado`, startFrame: Math.floor(Math.random() * QUADROS) });
}
