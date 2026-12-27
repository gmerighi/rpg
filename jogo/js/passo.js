// O andar de 12 quadros do Guerreiro e da Maga, feito por código com as peças da pose parada: pernas com quadril, joelho e tornozelo,
// braços ao contrário das pernas, o corpo que sobe e desce. O quadro sai da distância andada, e não do relógio, para o pé não escorregar.
// Medidas em px da arte, a partir dos pés (x para a frente, y negativo para cima), tiradas da pose idle-1.
export const PASSOS = 12;
const APOIO = 5 / 12; // parte do ciclo em que cada pé fica no chão
// passada: quanto o pé corre no chão, por apoio. `perto` é a perna da esquerda da tela, desenhada na frente.
const RIG = {
  warrior: {
    passada: 54, sobe: 10, joelhoAbre: 7, corpo: 3, partida: 3,
    eixo: -6, // as duas pernas andam em volta do mesmo ponto: os dois contatos abrem igual e não se cruzam
    perto: { quadril: [-19, -82], joelho: [-23, -50], tornozelo: [-28, -23], coxa: [[-31, -80], [-7, -80], [-8, -68], [-13, -54], [-33, -54], [-32, -74]] },
    longe: { quadril: [7, -82], joelho: [11, -50], tornozelo: [15, -25], coxa: [[-7, -80], [20, -80], [22, -62], [21, -50], [3, -50], [-3, -66]] },
    divisa: -6, cintura: -69, virilha: [-7, -60, 1, -44],
    // a túnica e a coxa que a espada tapava na pose
    saia: [[-22, -102], [26, -102], [26, -86], [21, -78], [8, -73], [-8, -74], [-22, -78]], quadrilTapado: -62,
    // o flanco por trás do braço da arma, para o fundo não aparecer quando o braço balança
    axila: [[-36, -130], [-28, -136], [-18, -148], [-12, -136], [-18, -74], [-27, -78], [-35, -88], [-35, -104], [-32, -112]],
    braco: { ombro: [-36, -143], fica: -132, forma: [[-60, -150], [-34, -150], [-29, -124], [-30, -104], [-29, -96], [-28, -74], [-60, -74]] },
  },
  mage: {
    passada: 46, sobe: 9, joelhoAbre: 3, corpo: 2.5, partida: 9, eixo: -8,
    perto: { quadril: [-20, -48], joelho: [-27, -32], tornozelo: [-33, -18], canela: true },
    longe: { quadril: [5, -48], joelho: [9, -32], tornozelo: [11, -18], baixa: 2, canela: true },
    divisa: -12,
    maoLivre: { em: [-38, -80], raio: 30, vai: 6 }, maoArma: { em: [40, -113], raio: 24, vai: 2.5 }, barra: 4.5, ergue: 5, // a barra sobe um pouco ao andar, e as botas aparecem
    vao: [[-24, -46], [12, -46], [12, -22], [6, -17], [-8, -15], [-24, -20]], // o que a bota tapava na barra
  },
};
export const andaPorPasso = (cls) => cls in RIG;
const nome = (cls, i) => `${cls}-passo-${i}`;
// No mapa o herói é pequeno e anda rápido: o ciclo tem um mínimo em px de tela (2,5 por segundo com quem anda a 241 px/s),
// e o pé escorrega um pouco. Na vila, na cidade e na luta o quadro segue a distância.
export const CICLO_NO_MAPA = 97;
export const quadrosPasso = (cls) => Array.from({ length: PASSOS }, (_, i) => ({ key: nome(cls, i) }));
export function prepararPasso(textures, cls, w, h) { for (const { key } of quadrosPasso(cls)) textures.createCanvas(key, w, h); }

const tela = (w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h });
const ctx = (c) => c.getContext('2d', { willReadFrequently: true });
const suave = (t) => t * t * (3 - 2 * t);
const preso = (t) => Math.min(1, Math.max(0, t));
const contorno = (g, pontos, w, h) => { pontos.forEach(([x, y], i) => g[i ? 'lineTo' : 'moveTo'](w / 2 + x, h + y)); g.closePath(); }; // sem começar outro traçado
const poligono = (g, pontos, w, h) => { g.beginPath(); contorno(g, pontos, w, h); };

// Recolhe, enquanto o herói é montado, a célula da pose parada de cada grupo de peças (e a do corpo em walk-1, de onde vem o braço).
export function recolherPasso(cls, w, h, celula) {
  if (!andaPorPasso(cls)) return null;
  const grupos = {};
  const em = (g) => (grupos[g] ??= tela(w, h));
  const copiar = (g, im, i) => { const [x, y] = celula(i); ctx(em(g)).drawImage(im, Math.round(x - w / 2), Math.round(y - h), w, h, 0, 0, w, h); };
  return {
    w, h, em,
    peca(lugar, im) {
      copiar(lugar === 'pernas' || lugar === 'pes' ? 'pernas' : lugar, im, 0);
      if (lugar === 'corpo' || lugar === 'maos') copiar(`${lugar}Andando`, im, 2);
    },
  };
}

// Inteira uma peça dentro da `forma`: o que a arte não tem (tapado pela arma ou pela túnica) é copiado do ponto pintado mais próximo.
// Antes, come a beira do corte, que guarda o contorno da arma que passava ali.
function inteirar(c, forma, { come = 2, descendo = false, sombra = 1 } = {}) {
  const { width: w, height: h } = c, m = tela(w, h), mg = ctx(m);
  poligono(mg, forma, w, h); mg.fill();
  const dentro = mg.getImageData(0, 0, w, h).data, g = ctx(c), im = g.getImageData(0, 0, w, h), d = im.data;
  const em = (i) => dentro[i * 4 + 3] > 127;
  for (let volta = 0; volta < come; volta++) {
    const beira = [];
    for (let i = w; i < w * h - w; i++) if (em(i) && d[i * 4 + 3] && [i - 1, i + 1, i - w, i + w].some((j) => em(j) && d[j * 4 + 3] < 40)) beira.push(i);
    for (const i of beira) d[i * 4 + 3] = 0;
  }
  let borda = [];
  for (let i = 0; i < w * h; i++) if (em(i) && d[i * 4 + 3] > 230 && d[i * 4] + d[i * 4 + 1] + d[i * 4 + 2] > 130) borda.push(i);
  if (descendo) { // o pano continua para baixo como num espelho do que está acima, sem virar risco
    const novos = [];
    for (let x = 0; x < w; x++) {
      for (let y = 1, fim = -1; y < h; y++) {
        const i = y * w + x;
        if (d[i * 4 + 3] > 230) { fim = -1; continue; }
        if (fim < 0) fim = d[(i - w) * 4 + 3] > 230 ? y : h;
        const de = (2 * fim - y - 1) * w + x;
        if (em(i) && fim < h && d[de * 4 + 3] > 230) novos.push([i * 4, d.slice(de * 4, de * 4 + 4)]);
      }
    }
    for (const [o, cor] of novos) d.set(cor, o);
  }
  const feito = new Uint8Array(w * h), semente = borda;
  for (const i of borda) feito[i] = 1;
  while (borda.length) {
    const prox = [];
    for (const i of borda) {
      for (const j of [i + w, i - w, i - 1, i + 1]) {
        if (feito[j] || !em(j)) continue;
        feito[j] = 1;
        if (d[j * 4 + 3] <= 230) {
          d.set(d.subarray(i * 4, i * 4 + 4), j * 4);
          if (borda === semente) { // o que estava tapado fica na sombra, e o metal claro escurece mais
            const f = d[j * 4] + d[j * 4 + 1] + d[j * 4 + 2] > 300 ? sombra * 0.65 : sombra;
            for (let n = 0; n < 3; n++) d[j * 4 + n] *= f;
          }
        }
        prox.push(j);
      }
    }
    borda = prox;
  }
  // contorno escuro na beira do que ficou
  for (let i = w; i < w * h - w; i++) if (em(i) && d[i * 4 + 3] > 200 && [i - 1, i + 1, i + w].some((j) => d[j * 4 + 3] < 40)) d.set([34, 24, 22, 255], i * 4);
  g.putImageData(im, 0, 0);
  m.width = m.height = 0;
}

// Pinta por trás da peça, dentro da `forma`, uma sombra lisa na cor média do que há ao lado.
function sombrear(c, forma) {
  const { width: w, height: h } = c, g = ctx(c), xs = forma.map(([x]) => x), ys = forma.map(([, y]) => y);
  const d = g.getImageData(w / 2 + Math.max(...xs), h + Math.min(...ys), 8, Math.max(...ys) - Math.min(...ys)).data, soma = [0, 0, 0];
  let n = 0;
  for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 230) { n++; for (let k = 0; k < 3; k++) soma[k] += d[i + k]; }
  g.save();
  g.globalCompositeOperation = 'destination-over';
  g.fillStyle = `rgb(${soma.map((v) => Math.round(v / (n || 1) * 0.6)).join()})`;
  poligono(g, forma, w, h); g.fill();
  g.restore();
}

// Apaga fiapos: manchas soltas pequenas e, abaixo de `ate`, riscos com menos de 4 px de largura.
function catar(c, ate = c.height, deitados = false, menor = 40) {
  const { width: w, height: h } = c, g = ctx(c), im = g.getImageData(0, 0, w, h), d = im.data, visto = new Uint8Array(w * h);
  for (let y = ate; y < h; y++) {
    for (let x = 0, ini = 0; x <= w; x++) {
      if (x < w && d[(y * w + x) * 4 + 3] > 20) continue;
      if (x > ini && x - ini < 4) for (let k = ini; k < x; k++) d[(y * w + k) * 4 + 3] = 0;
      ini = x + 1;
    }
  }
  if (deitados) {
    for (let x = 0; x < w; x++) {
      for (let y = 0, ini = 0; y <= h; y++) {
        if (y < h && d[(y * w + x) * 4 + 3] > 20) continue;
        if (y > ini && y - ini < 4) for (let k = ini; k < y; k++) d[(k * w + x) * 4 + 3] = 0;
        ini = y + 1;
      }
    }
  }
  for (let s = 0; s < w * h; s++) {
    if (visto[s] || d[s * 4 + 3] <= 20) continue;
    const mancha = [s];
    visto[s] = 1;
    for (let n = 0; n < mancha.length; n++) {
      for (const j of [mancha[n] - 1, mancha[n] + 1, mancha[n] - w, mancha[n] + w]) if (j >= 0 && j < w * h && !visto[j] && d[j * 4 + 3] > 20) { visto[j] = 1; mancha.push(j); }
    }
    if (mancha.length < menor) for (const i of mancha) d[i * 4 + 3] = 0;
  }
  g.putImageData(im, 0, 0);
}

function metade(fonte, divisa, esquerda) {
  const c = tela(fonte.width, fonte.height), g = ctx(c), x = fonte.width / 2 + divisa;
  g.beginPath(); g.rect(esquerda ? 0 : x, 0, esquerda ? x : fonte.width - x, fonte.height); g.clip();
  g.drawImage(fonte, 0, 0);
  return c;
}

// Canela escura por trás da bota de quem usa manto, para o pé nunca aparecer solto.
function canela(c, p) {
  const g = ctx(c), X = (v) => c.width / 2 + v, Y = (v) => c.height + v;
  g.globalCompositeOperation = 'destination-over';
  g.lineCap = 'round';
  for (const [cor, larg] of [['#2b201c', 11], ['#140e0c', 15]]) {
    g.strokeStyle = cor; g.lineWidth = larg;
    g.beginPath(); g.moveTo(X(p.quadril[0]), Y(p.quadril[1])); g.lineTo(X(p.joelho[0]), Y(p.joelho[1])); g.lineTo(X(p.tornozelo[0]), Y(p.tornozelo[1])); g.stroke();
  }
  g.globalCompositeOperation = 'source-over';
}

// O meio da sola, em x: é ele que anda no chão, para qualquer bota abrir o passo por igual.
function sola(px) {
  const { width: w, data } = px, [, , , fim] = caixa(px, 0);
  let soma = 0, n = 0;
  for (let y = fim - 15; y <= fim; y++) for (let x = 0; x < w; x++) if (data[(y * w + x) * 4 + 3] > 128) { soma += x; n++; }
  return soma / n - w / 2;
}

// Retângulo do que está pintado: fora dele não há o que mover.
function caixa({ width: w, height: h, data }, folga = 30) {
  let x0 = w, y0 = h, x1 = 0, y1 = 0;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (data[(y * w + x) * 4 + 3]) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = y; }
  return [Math.max(0, x0 - folga), Math.max(0, y0 - folga), Math.min(w, x1 + folga), Math.min(h, y1 + folga)];
}

// Desenha em `para` a imagem `px` deslocada ponto a ponto: `de(x, y, p)` escreve em `p` de onde vem o ponto (x, y).
function mover(px, para, de, [ex, ey, dx, dy] = caixa(px)) {
  const { width: w, height: h, data: s } = px, fora = para.createImageData(w, h), d = fora.data, q = [0, 0];
  for (let y = ey; y < dy; y++) {
    for (let x = ex; x < dx; x++) {
      de(x, y, q);
      const x0 = Math.floor(q[0]), y0 = Math.floor(q[1]), fx = q[0] - x0, fy = q[1] - y0;
      if (x0 < -1 || y0 < -1 || x0 >= w || y0 >= h) continue;
      let r = 0, g = 0, b = 0, a = 0;
      for (let n = 0; n < 4; n++) {
        const cx = x0 + (n & 1), cy = y0 + (n >> 1);
        if (cx < 0 || cy < 0 || cx >= w || cy >= h) continue;
        const o = (cy * w + cx) * 4, peso = ((n & 1) ? fx : 1 - fx) * ((n >> 1) ? fy : 1 - fy) * s[o + 3];
        if (!peso) continue;
        r += s[o] * peso; g += s[o + 1] * peso; b += s[o + 2] * peso; a += peso;
      }
      if (a < 1) continue;
      const o = (y * w + x) * 4;
      d[o] = r / a; d[o + 1] = g / a; d[o + 2] = b / a; d[o + 3] = a;
    }
  }
  para.putImageData(fora, 0, 0);
}

// Onde está um pé na fase `q` do ciclo dele: no chão, correndo para trás junto com o caminho; no ar, voltando para a frente.
export function pe(rig, q) {
  const S = rig.passada;
  if (q < APOIO) return { x: S / 2 - S * q / APOIO, alto: 0, ar: 0 };
  const u = (q - APOIO) / (1 - APOIO);
  // sai do chão e chega a ele já andando para trás, sem estalo
  const m = -S / APOIO * (1 - APOIO), u2 = u * u, u3 = u2 * u;
  const x = (2 * u3 - 3 * u2 + 1) * (-S / 2) + (u3 - 2 * u2 + u) * m * 0.5 + (-2 * u3 + 3 * u2) * (S / 2) + (u3 - u2) * m * 0.5;
  return { x, alto: rig.sobe * Math.sin(Math.PI * Math.pow(u, 0.8)), ar: Math.sin(Math.PI * u) };
}
// Distância, em px da arte, de um ciclo inteiro (duas passadas).
export const ciclo = (cls) => RIG[cls].passada / APOIO;

function perna({ px, limite, meio }, para, rig, p, { x, alto, ar }, sobeCorpo) {
  const { width: w, height: h } = px, [hx, hy] = p.quadril, [, ky] = p.joelho, [ax, ay] = p.tornozelo;
  const dQx = rig.eixo - hx, dAx = rig.eixo + x - meio, dKx = (dQx + dAx) / 2 + rig.joelhoAbre * ar, dAy = (p.baixa ?? 0) - alto, dKy = -alto * 0.45 + sobeCorpo * 0.5;
  const gira = 0.35 * ar * (x < 0 ? 1 : -0.6); // calcanhar sobe no impulso e a ponta sobe antes de pisar
  const Y = [hy + h, ky + h, ay + h], DY = [sobeCorpo, dKy, dAy], DX = [dQx, dKx, dAx];
  const entre = (v, y) => (y <= Y[0] ? v[0] : y >= Y[2] ? v[2] : y < Y[1] ? v[0] + (v[1] - v[0]) * (y - Y[0]) / (Y[1] - Y[0]) : v[1] + (v[2] - v[1]) * (y - Y[1]) / (Y[2] - Y[1]));
  const cx = w / 2 + ax + dAx, cy = h + ay + dAy, co = Math.cos(gira), se = Math.sin(gira);
  mover(px, para, (X, Yt, q) => {
    let sy = Yt - entre(DY, Yt);
    sy = Yt - entre(DY, sy); sy = Yt - entre(DY, sy);
    let sx = X - entre(DX, sy);
    if (gira && Yt > cy - 8) { // a bota gira em volta do tornozelo
      const peso = preso((Yt - cy + 8) / 8), rx = X - cx, ry = Yt - cy;
      sx += (rx * co + ry * se - rx) * peso; sy += (-rx * se + ry * co - ry) * peso;
    }
    q[0] = sx; q[1] = sy;
  }, limite);
}

// Refaz os 12 quadros com as peças recolhidas.
export function fazerPasso(textures, cls, r) {
  const rig = RIG[cls], { w, h } = r;
  const torso = r.em('corpo'), pernas = r.em('pernas'), cabeca = r.em('cabeca'), maos = r.em('maos'), apoio = r.em('apoio'), arma = r.em('punho');
  const X = (v) => w / 2 + v, Y = (v) => h + v;
  if (rig.cintura) ctx(torso).clearRect(0, Y(rig.cintura), w, -rig.cintura); // restos de perna que vieram na folha do corpo
  if (rig.saia) { // o que passa da barra (sobra do corte da arma) sai, e o que falta é inteirado
    const g = ctx(torso);
    g.save(); g.beginPath(); g.rect(0, Y(-92), w, h); contorno(g, rig.saia, w, h); g.clip('evenodd'); g.clearRect(X(-24), Y(-92), w, h); g.restore();
    inteirar(torso, rig.saia, { come: 4, descendo: true });
    // o contorno da barra, num traço só
    g.save(); g.globalCompositeOperation = 'source-atop'; g.strokeStyle = 'rgb(34, 24, 22)'; g.lineWidth = 3;
    g.beginPath(); for (const [x, y] of rig.saia.slice(2)) g.lineTo(X(x), Y(y)); g.stroke(); g.restore();
  }
  if (rig.vao) sombrear(torso, rig.vao);
  if (rig.virilha) { const [x0, y0, x1, y1] = rig.virilha; ctx(pernas).clearRect(X(x0), Y(y0), x1 - x0, y1 - y0); } // fiapos entre as pernas
  catar(torso, rig.barra ? h - 30 : h);
  const pes = [['longe', false], ['perto', true]].map(([k, esquerda]) => {
    const p = rig[k], c = metade(pernas, rig.divisa, esquerda);
    if (p.coxa) { ctx(c).clearRect(0, 0, w, Y(rig.quadrilTapado)); inteirar(c, p.coxa, { sombra: 0.94 }); catar(c); }
    if (p.canela) { catar(c, c.height, true); canela(c, p); }
    const px = ctx(c).getImageData(0, 0, w, h);
    c.width = c.height = 0;
    return { p, px, limite: caixa(px, 64), meio: sola(px), fase: esquerda ? 0 : 0.5 };
  });
  // o braço da arma sai do corpo, com a mão e a arma, e gira no ombro
  let braco = null, livre = null;
  if (rig.braco) {
    const { forma, fica } = rig.braco, tronco = tela(w, h);
    braco = tela(w, h); livre = tela(w, h);
    const bg = ctx(braco);
    // do corpo só vem o braço de cima; antebraço e mão são da peça das mãos
    bg.save(); poligono(bg, forma, w, h); bg.clip(); bg.drawImage(torso, 0, 0); bg.clearRect(0, Y(-96), w, 96); bg.restore();
    bg.drawImage(metade(maos, 0, true), 0, 0);
    catar(braco, h, false, 160);
    bg.drawImage(arma, 0, 0);
    const tg = ctx(tronco);
    tg.drawImage(torso, 0, 0);
    tg.save(); poligono(tg, forma, w, h); tg.clip(); tg.clearRect(0, Y(fica), w, h); tg.restore();
    ctx(torso).clearRect(0, 0, w, h); ctx(torso).drawImage(tronco, 0, 0);
    if (rig.axila) sombrear(torso, rig.axila);
    ctx(livre).drawImage(metade(maos, 0, false), 0, 0);
    ctx(livre).drawImage(apoio, 0, 0);
  }
  const corpo = tela(w, h);
  ctx(corpo).drawImage(torso, 0, 0);
  const pxCorpo = rig.maoLivre ? ctx(corpo).getImageData(0, 0, w, h) : null;
  const tmp = tela(w, h), tg = ctx(tmp);
  // quanto cada ponto do manto acompanha a barra e cada mão: calculado uma vez só
  const manto = pxCorpo && caixa(pxCorpo, 16);
  let pesos = null;
  if (manto) {
    const { maoLivre: ml, maoArma: ma } = rig, perto = (m, x, y) => suave(preso(1.5 - 1.5 * Math.hypot(x - X(m.em[0]), y - Y(m.em[1])) / m.raio));
    pesos = new Float32Array(w * h * 3);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) pesos.set([suave(preso((y - (h - 80)) / 55)), perto(ml, x, y), perto(ma, x, y)], (y * w + x) * 3);
  }

  for (let i = 0; i < PASSOS; i++) {
    const fase = i / PASSOS, t = textures.get(nome(cls, i)), g = t.getContext();
    const sobe = rig.corpo * Math.cos(4 * Math.PI * fase); // baixo no contato, alto na passagem
    const vai = Math.cos(2 * Math.PI * (fase + 0.04)); // +1: perna de perto na frente; o braço do mesmo lado vai atrás
    g.clearRect(0, 0, w, h);
    for (const arte of pes) {
      perna(arte, tg, rig, arte.p, pe(rig, (fase + arte.fase) % 1), sobe);
      g.drawImage(tmp, 0, 0);
    }
    const tronco = (im, dx, dy, ang = 0, em = [0, -82]) => {
      g.save();
      g.translate(X(em[0]) + dx, Y(em[1]) + dy); g.rotate(ang); g.translate(-X(em[0]), -Y(em[1]));
      g.drawImage(im, 0, 0);
      g.restore();
    };
    if (braco) {
      tronco(corpo, 0, sobe, 0.025);
      tronco(cabeca, 1.5, sobe * 0.6);
      tronco(livre, 3.5 * vai, sobe);
      tronco(braco, 0, sobe, 0.11 * vai, rig.braco.ombro);
    } else {
      // o manto: as mãos balançam e a barra vai atrás, atrasada
      const { maoLivre: ml, maoArma: ma, barra } = rig, onda = barra * Math.sin(4 * Math.PI * fase - 1.4) - 2;
      mover(pxCorpo, tg, (x, y, q) => {
        const n = (y * w + x) * 3, chao = pesos[n];
        q[0] = x - chao * onda + pesos[n + 1] * ml.vai * vai - pesos[n + 2] * ma.vai * vai;
        q[1] = y + chao * rig.ergue - sobe * (1 - chao * 0.6);
      }, manto);
      g.drawImage(tmp, 0, 0);
      tronco(cabeca, 1, sobe * 0.6);
      tronco(maos, 0, sobe);
      g.drawImage(arma, ma.vai * vai, sobe);
      g.drawImage(apoio, -ml.vai * vai, sobe);
    }
    t.refresh();
  }
  for (const c of [corpo, tmp, braco, livre]) if (c) c.width = c.height = 0;
}

// Liga o quadro à distância: enquanto a animação de andar está no sprite, quem manda no quadro é o caminho feito.
export function andarPorDistancia(scene, spr, cls) {
  const chave = `${cls}-walk`, rig = RIG[cls];
  let andando = false, ux = 0, uy = 0, d = 0, assenta = null;
  const passo = () => {
    if (!spr.active) return;
    const anim = spr.anims.currentAnim;
    if (anim?.key !== chave) {
      if (!andando) return;
      andando = false;
      if (anim?.key !== `${cls}-idle`) return;
      // ao parar, junta os pés por um instante antes de voltar a respirar
      spr.anims.pause();
      spr.setTexture(nome(cls, rig.partida));
      assenta = scene.time.delayedCall(70, () => { if (spr.active && spr.anims.currentAnim === anim) spr.anims.resume(); });
      return;
    }
    if (!andando) {
      andando = true;
      assenta?.remove();
      d = rig.partida / PASSOS; // começa na passagem, a pose mais parecida com a de parado
      ux = spr.x; uy = spr.y;
      spr.anims.pause();
    }
    const px = ciclo(cls) * Math.abs(spr.scaleX || 1);
    d += Math.hypot(spr.x - ux, spr.y - uy) / (scene.scene.key === 'Mapa' ? Math.max(px, CICLO_NO_MAPA) : px);
    ux = spr.x; uy = spr.y;
    const i = Math.round(d * PASSOS) % PASSOS;
    if (spr.texture.key !== nome(cls, i)) spr.anims.setCurrentFrame(anim.frames[i]);
  };
  scene.events.on('postupdate', passo);
  const soltar = () => { scene.events.off('postupdate', passo); scene.events.off('shutdown', soltar); };
  scene.events.once('shutdown', soltar);
  spr.once('destroy', soltar);
}
