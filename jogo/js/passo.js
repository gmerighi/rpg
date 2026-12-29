// O andar de 12 quadros dos sete heróis, feito por código com as peças da pose parada: pernas com quadril, joelho e tornozelo,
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
    // o trote (só do Guerreiro): troca a caminhada acima por um passo de corrida leve, montado em `fazerTrote`
    trote: {
      passada: 75, apoio: 0.32, partida: 2, inclina: 0.14, folga: 56, // `folga`: o quadro é mais largo, para a espada caber atrás
      quadril: { perto: [-13, -80], longe: [1, -84] }, chao: { perto: -8, longe: -12 }, coxa: 34, canela: 30, // o quadril de trás sobe com o chão de trás
      ombro: [-37, -140], cotovelo: [-43, -117], mao: [-40, -90], pescoco: [-2, -160],
      corta: [[-70, -150], [-30, -150], [-27, -124], [-30, -104], [-29, -96], [-28, -74], [-70, -74]], // o braço da arma, que sai do tronco
      ombreira: [[-70, -180], [-24, -180], [-24, -134], [-70, -134]], // volta por cima do braço quando a roupa é de armadura
      parado: { perto: [-12, -16, 0], longe: [12, -22, 0] }, // os tornozelos de pé, a partir do quadril
      outro: { // o braço livre
        ombro: [24, -141], cotovelo: [29, -118], mao: [41, -91],
        corta: [[23, -150], [62, -150], [62, -96], [34, -96], [23, -116]], ombreira: [[19, -180], [62, -180], [62, -138], [19, -138]],
        forma: [[17, -144], [30, -150], [40, -140], [47, -118], [50, -108], [30, -108], [19, -122]],
      },
    },
  },
  mage: {
    passada: 46, sobe: 9, joelhoAbre: 3, corpo: 2.5, partida: 9, eixo: -8,
    perto: { quadril: [-20, -48], joelho: [-27, -32], tornozelo: [-33, -18], canela: true },
    longe: { quadril: [5, -48], joelho: [9, -32], tornozelo: [11, -18], baixa: 2, canela: true },
    divisa: -12,
    maoLivre: { em: [-38, -80], raio: 32, vai: 9 }, maoArma: { em: [40, -113], raio: 26, vai: 4.5, balanca: 0.05 }, barra: 4.5, ergue: 5, // a barra sobe um pouco ao andar, e as botas aparecem
    vao: [[-24, -46], [12, -46], [12, -26], [-24, -26]], // o que a bota tapava na barra
    apara: [[27, -21, 34, -14], [-6, -34, 1, -21]], // sobras do corte do cajado na bota
  },
  rogue: { // passo leve e comprido, o braço da adaga solto
    passada: 56, sobe: 12, joelhoAbre: 7, corpo: 3.5, partida: 3, eixo: -10,
    perto: { quadril: [-24, -80], joelho: [-31, -50], tornozelo: [-38, -24], coxa: [[-37, -80], [-14, -80], [-14, -66], [-20, -54], [-26, -40], [-44, -40], [-40, -62]] },
    longe: { quadril: [2, -80], joelho: [7, -50], tornozelo: [10, -26], coxa: [[-12, -80], [13, -80], [17, -62], [17, -48], [0, -46], [-8, -64]] },
    divisa: -10, virilha: [-17, -58, -5, -40], quadrilTapado: -62,
    vao: [[-22, -100], [8, -100], [9, -76], [-2, -70], [-24, -72]], vaoSombra: 0.5, // o forro na abertura do gibão
    claro: 175, pano: [-57, -36], // a calça tapada se completa com a cor do pano entre a joelheira e a bota
    axila: [[-38, -130], [-30, -136], [-22, -124], [-22, -80], [-40, -74], [-46, -86], [-40, -104]],
    braco: {
      ombro: [-38, -142], fica: -132, ate: -96, aba: -90, leva: 'apoio', // abaixo de `aba` fica a aba do casaco, que não anda com o braço
      angulo: 0.17, forma: [[-70, -148], [-38, -148], [-35, -124], [-38, -106], [-28, -94], [-28, -66], [-70, -66]],
      costas: [[-70, -195], [-36, -195], [-36, -148], [-70, -148]], // a aljava vem na folha da arma e fica presa às costas
    },
  },
  dwarf: { // curto e pesado, com o martelo firme na mão
    passada: 40, sobe: 7, joelhoAbre: 4, corpo: 4, partida: 9, eixo: -5,
    perto: { quadril: [-25, -60], joelho: [-30, -40], tornozelo: [-33, -24], coxa: [[-40, -62], [-13, -62], [-13, -44], [-19, -32], [-42, -32]] },
    longe: { quadril: [15, -60], joelho: [20, -42], tornozelo: [21, -26], coxa: [[4, -62], [28, -62], [33, -46], [32, -34], [8, -34]] },
    divisa: -6, quadrilTapado: -46, claro: 210,
    vao: [[-32, -96], [2, -96], [6, -56], [-4, -40], [-32, -40]], // o que o martelo tapava
    axila: [[-44, -122], [-32, -126], [-22, -110], [-24, -70], [-42, -66], [-46, -92]],
    braco: { ombro: [-44, -130], fica: -116, ate: -96, angulo: 0.05, outraVai: 1.2, forma: [[-85, -124], [-42, -124], [-36, -108], [-36, -96], [-30, -60], [-30, -25], [-85, -25]] },
  },
  paladin: null, // montado abaixo, sobre o do Guerreiro: o mesmo boneco
  priestess: {
    passada: 42, sobe: 9, joelhoAbre: 3, corpo: 2.5, partida: 3, eixo: -10,
    perto: { quadril: [-30, -46], joelho: [-32, -32], tornozelo: [-33, -20], canela: true },
    longe: { quadril: [5, -46], joelho: [7, -32], tornozelo: [8, -20], baixa: 3, canela: true },
    divisa: -12,
    maoLivre: { em: [-40, -88], raio: 30, vai: 6 }, maoArma: { em: [39, -116], raio: 26, vai: 3.5, balanca: 0.04 }, barra: 4.5, ergue: 5,
    vao: [[-28, -48], [14, -48], [14, -30], [-28, -30]],
  },
  necromancer: {
    passada: 42, sobe: 9, joelhoAbre: 3, corpo: 2.5, partida: 9, eixo: -10,
    perto: { quadril: [-30, -46], joelho: [-32, -32], tornozelo: [-33, -19], canela: true },
    longe: { quadril: [5, -46], joelho: [7, -32], tornozelo: [8, -19], baixa: 3, canela: true },
    divisa: -12,
    maoLivre: { em: [-37, -86], raio: 34, vai: 3.5 }, maoArma: { em: [38, -116], raio: 26, vai: 3.5, balanca: 0.03 }, barra: 4.5, ergue: 5,
    vao: [[-26, -50], [14, -50], [14, -32], [2, -28], [-14, -28], [-26, -34]],
    pende: { em: [60, -180], area: [[52, -184], [88, -184], [88, -108], [50, -108]], angulo: 0.09 }, // a lanterna balança no gancho
  },
};
// O Paladino é o boneco do Guerreiro, com duas peças de pano à parte: a capa, atrás das pernas, e a aba da frente, presa ao quadril.
const { saia: _, cintura: __, axila: ___, trote: ____, ...doGuerreiro } = RIG.warrior;
RIG.paladin = {
  ...doGuerreiro,
  aba: [[-30, -102], [30, -102], [25, -90], [19, -76], [13, -68], [10, -58], [2, -49], [-7, -58], [-14, -68], [-26, -74]], // o tabardo, em ponta e curto o bastante para a joelheira aparecer
  axila: [[-36, -130], [-28, -136], [-18, -148], [-12, -136], [-16, -96], [-30, -90], [-36, -104]],
  outraAxila: [[10, -140], [22, -140], [30, -128], [32, -108], [24, -96], [10, -100]], // a mão livre balança e abre uma fresta
  casaco: [[-30, -102], [30, -102], [23, -80], [16, -66], [2, -58], [-14, -62], [-27, -72]], // a roupa 1 é um casaco, sem capa
  capa: {
    // onde a arte mostra a capa: atrás da perna esquerda da tela e uma nesga à direita
    sobras: [[[-72, -94], [-37, -94], [-33, -72], [-22, -50], [-22, -18], [-72, -18]], [[21, -56], [44, -56], [44, -18], [21, -18]]],
    forma: [[-40, -118], [14, -112], [22, -78], [31, -52], [33, -36], [26, -31], [14, -36], [0, -39], [-16, -38], [-30, -34], [-41, -28], [-50, -28], [-57, -35], [-61, -47], [-58, -66], [-52, -88], [-47, -104]],
    balanca: 3,
  },
};
export const andaPorPasso = (cls) => cls in RIG;
const nome = (cls, i) => `${cls}-passo-${i}`;
// No mapa o herói é pequeno e anda rápido: o ciclo tem um mínimo em px de tela (2,5 por segundo com quem anda a 241 px/s),
// e o pé escorrega um pouco. Na vila, na cidade e na luta o quadro segue a distância.
export const CICLO_NO_MAPA = 97;
export const quadrosPasso = (cls) => Array.from({ length: PASSOS }, (_, i) => ({ key: nome(cls, i) }));
// Quem trota tem três quadros a mais, fora da animação: os do caminho entre o parado e o trote, para começar e parar.
const VIRAS = 3;
const vira = (cls, k) => `${cls}-passo-vira-${k}`;
export function prepararPasso(textures, cls, w, h) {
  const t = RIG[cls].trote;
  for (const key of [...quadrosPasso(cls).map((q) => q.key), ...(t ? [1, 2, 3].map((k) => vira(cls, k)) : [])]) textures.createCanvas(key, w + 2 * (t?.folga ?? 0), h);
}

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
  const nivel = {};
  return {
    w, h, em, nivel,
    peca(lugar, im, n) {
      nivel[lugar] = Number(n) || n; // na segunda mão, vem o tipo: 'escudo' ou a arma
      copiar(lugar === 'pernas' || lugar === 'pes' ? 'pernas' : lugar, im, 0);
      if (RIG[cls].trote && (lugar === 'pernas' || lugar === 'pes')) copiar(lugar === 'pes' ? 'botas' : 'calca', im, 0); // separadas: a coxa não leva a bota
      if (lugar === 'corpo' || lugar === 'maos') copiar(`${lugar}Andando`, im, 2);
    },
    soltar() { for (const c of Object.values(grupos)) c.width = c.height = 0; }, // devolve a memória na hora: o Safari demora
  };
}

// Inteira uma peça dentro da `forma`: o que a arte não tem (tapado pela arma ou pela túnica) é copiado do ponto pintado mais próximo.
// Antes, come a beira do corte, que guarda o contorno da arma que passava ali.
function inteirar(c, forma, { come = 2, descendo = false, sombra = 1, claro = 130, cor = null } = {}) {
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
  for (let i = 0; i < w * h; i++) if (em(i) && d[i * 4 + 3] > 230 && d[i * 4] + d[i * 4 + 1] + d[i * 4 + 2] > claro) borda.push(i);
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
          if (cor) d.set([...cor, 255], j * 4);
          else d.set(d.subarray(i * 4, i * 4 + 4), j * 4);
          if (!cor && borda === semente) { // o que estava tapado fica na sombra, e o metal claro escurece mais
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

// A cor do pano entre as alturas `de` e `ate`: o tom do meio dos pontos sem cor viva. Nulo se a roupa não mostra pano ali (o couro é marrom).
function corDoPano(c, [de, ate]) {
  const { data: d } = ctx(c).getImageData(0, c.height + de, c.width, ate - de), tons = [];
  for (let o = 0; o < d.length; o += 4) {
    const alto = Math.max(d[o], d[o + 1], d[o + 2]);
    if (d[o + 3] > 230 && alto > 48 && alto < 140 && alto - Math.min(d[o], d[o + 1], d[o + 2]) < 26) tons.push([d[o], d[o + 1], d[o + 2]]);
  }
  if (tons.length < 60) return null;
  return tons.sort((a, b) => a[0] + a[1] + a[2] - b[0] - b[1] - b[2])[tons.length >> 1];
}

// Pinta por trás da peça, dentro da `forma`, o que há ao lado espelhado e na sombra: fica com o desenho do pano ou da armadura.
function sombrear(c, forma, sombra = 0.68) {
  const { width: w, height: h } = c, m = tela(w, h), mg = ctx(m);
  poligono(mg, forma, w, h); mg.fill();
  const dentro = mg.getImageData(0, 0, w, h).data, g = ctx(c), im = g.getImageData(0, 0, w, h), d = im.data, de = d.slice();
  const cheio = (x, y) => x >= 0 && x < w && de[(y * w + x) * 4 + 3] > 230;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const o = (y * w + x) * 4;
      if (dentro[o + 3] <= 127 || de[o + 3] > 230) continue;
      let lado = 0, k = 1;
      for (; k < 60 && !lado; k++) lado = cheio(x + k, y) ? 1 : cheio(x - k, y) ? -1 : 0;
      if (!lado) continue;
      const borda = x + lado * (k - 1);
      let fonte = borda + lado * (k - 1);
      if (!cheio(fonte, y)) fonte = borda + lado * 2;
      if (!cheio(fonte, y)) fonte = borda;
      const f = (y * w + fonte) * 4, a = de[o + 3] / 255;
      for (let n = 0; n < 3; n++) d[o + n] = de[o + n] * a + de[f + n] * sombra * (1 - a);
      d[o + 3] = 255;
    }
  }
  g.putImageData(im, 0, 0);
  m.width = m.height = 0;
}

// Tira, dentro da `forma`, os pontos escuros da beira do que está pintado.
function roer(c, forma, voltas = 3) {
  const { width: w, height: h } = c, m = tela(w, h), mg = ctx(m);
  poligono(mg, forma, w, h); mg.fill();
  const dentro = mg.getImageData(0, 0, w, h).data, g = ctx(c), im = g.getImageData(0, 0, w, h), d = im.data;
  for (let volta = 0; volta < voltas; volta++) {
    const beira = [];
    for (let i = w; i < w * h - w; i++) if (dentro[i * 4 + 3] > 127 && d[i * 4 + 3] && d[i * 4] + d[i * 4 + 1] + d[i * 4 + 2] < 150 && [i - 1, i + 1, i - w, i + w].some((j) => d[j * 4 + 3] < 40)) beira.push(i);
    for (const i of beira) d[i * 4 + 3] = 0;
  }
  g.putImageData(im, 0, 0);
  m.width = m.height = 0;
}

// A capa: o que a arte mostra dela (`sobras`) e o resto inteirado na cor do pano, na sombra, dentro da `forma`.
function fazerCapa(torso, { sobras, forma }) {
  const { width: w, height: h } = torso, c = tela(w, h), g = ctx(c);
  g.save(); g.beginPath(); for (const s of sobras) contorno(g, s, w, h); g.clip(); g.drawImage(torso, 0, 0); g.restore();
  const cor = corDoMeio(g.getImageData(0, 0, w, h).data);
  if (cor) inteirar(c, forma, { come: 2, claro: 60, cor: cor.map((v) => Math.round(v * 0.78)) });
  return c;
}
function corDoMeio(d) {
  const tons = [];
  for (let o = 0; o < d.length; o += 4) if (d[o + 3] > 230 && d[o] + d[o + 1] + d[o + 2] > 90) tons.push([d[o], d[o + 1], d[o + 2]]);
  return tons.length < 60 ? null : tons.sort((a, b) => a[0] + a[1] + a[2] - b[0] - b[1] - b[2])[tons.length >> 1];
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
export const ciclo = (cls) => { const t = RIG[cls].trote; return t ? t.passada / t.apoio : RIG[cls].passada / APOIO; };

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

// ---- o trote: peças rígidas que giram nas juntas (quadril, joelho, tornozelo, ombro, cotovelo), sem esticar a arte ----
const gira = ([x, y], a) => [x * Math.cos(a) - y * Math.sin(a), x * Math.sin(a) + y * Math.cos(a)];
const soma = (a, b) => [a[0] + b[0], a[1] + b[1]];
const menos = (a, b) => [a[0] - b[0], a[1] - b[1]];

// Curva suave que passa pelos pontos [u, a, b, ...].
function curva(pontos, u) {
  let i = 0;
  while (i < pontos.length - 2 && u > pontos[i + 1][0]) i++;
  const p = pontos[i], q = pontos[i + 1], d = q[0] - p[0], t = (u - p[0]) / d, t2 = t * t, t3 = t2 * t;
  return p.slice(1).map((v, n) => {
    const incl = (j) => { const a = pontos[Math.max(0, j - 1)], b = pontos[Math.min(pontos.length - 1, j + 1)]; return (b[n + 1] - a[n + 1]) / (b[0] - a[0]); };
    return (2 * t3 - 3 * t2 + 1) * v + (t3 - 2 * t2 + t) * d * incl(i) + (-2 * t3 + 3 * t2) * q[n + 1] + (t3 - t2) * d * incl(i + 1);
  });
}

// A altura do quadril na fase `f`: baixo no meio do apoio, alto no ar, duas vezes por ciclo.
const QUADRIL = [[-0.09, -84], [0, -78.5], [0.16, -76], [0.32, -81.5], [0.41, -84], [0.5, -78.5], [0.66, -76]];
export const quadrilTrote = (f) => curva(QUADRIL, ((f % 0.5) + 0.5) % 0.5)[0];
const ESTICADA = 63.6; // do quadril ao tornozelo, a perna quase reta

// Onde está o pé na fase `q` do ciclo dele, a partir do quadril: o tornozelo (x, y) e o giro da bota (positivo: calcanhar para cima).
// No apoio, a ponta do pé (22 à frente e 10 abaixo do tornozelo) corre para trás junto com o caminho, sem escorregar, e o
// calcanhar só sobe quando a perna já não estica mais.
export function peTrote(t, q, chao) {
  const noApoio = (s) => { // s: 0 ao pisar, 1 ao sair
    const x = t.passada * (0.5 - s) + 4, y = quadrilTrote(s * t.apoio) + chao + 8;
    let giro = 0, ponta = gira([-22, -10], 0);
    while (giro < 1.3 && Math.hypot(x + ponta[0], chao + ponta[1] - y) > ESTICADA) ponta = gira([-22, -10], giro += 0.02);
    return [x + ponta[0], chao + ponta[1], giro];
  };
  if (q < t.apoio) return noApoio(q / t.apoio);
  const sai = noApoio(1), pisa = noApoio(0);
  // no ar: o calcanhar sobe atrás, acima do joelho de apoio, o joelho puxa o pé por baixo do corpo e ele estende à frente
  return curva([[0, ...sai], [0.22, -46, chao - 36, 1.4], [0.45, -39, chao - 49, 1.15], [0.62, -20, chao - 47, 0.7], [0.78, 9, chao - 31, 0.1], [0.9, 23, chao - 16, -0.15], [1, ...pisa]], (q - t.apoio) / (1 - t.apoio));
}

// O joelho, dados o quadril e o tornozelo: dobra sempre para a frente.
function joelho(h, a, coxa, canela) {
  const v = menos(a, h), d = Math.min(Math.hypot(...v), coxa + canela - 0.01), u = [v[0] / Math.hypot(...v), v[1] / Math.hypot(...v)];
  const ao = (d * d + coxa * coxa - canela * canela) / (2 * d), fora = Math.sqrt(Math.max(0, coxa * coxa - ao * ao));
  return [h[0] + u[0] * ao + u[1] * fora, h[1] + u[1] * ao - u[0] * fora];
}

// Cópia da peça só com o que está dentro (ou, com `fora`, fora) da forma.
function recorte(c, forma, fora = false) {
  const n = tela(c.width, c.height), g = ctx(n);
  g.beginPath(); if (fora) g.rect(0, 0, c.width, c.height);
  contorno(g, forma, c.width, c.height); g.clip('evenodd'); g.drawImage(c, 0, 0);
  return n;
}
function escurecer(c, quanto) {
  const g = ctx(c);
  g.save(); g.globalCompositeOperation = 'source-atop'; g.fillStyle = `rgba(10, 6, 12, ${quanto})`; g.fillRect(0, 0, c.width, c.height); g.restore();
  return c;
}

// Perna de pano entre duas juntas, de pontas redondas: não abre buraco em nenhum ângulo.
function gomo(g, a, ra, b, rb, cor) {
  const dir = Math.atan2(b[1] - a[1], b[0] - a[0]);
  g.fillStyle = cor;
  g.beginPath(); g.arc(a[0], a[1], ra, dir + Math.PI / 2, dir - Math.PI / 2); g.arc(b[0], b[1], rb, dir - Math.PI / 2, dir + Math.PI / 2); g.closePath(); g.fill();
}

// Prepara as duas pernas: a mesma coxa e a mesma bota, a de perfil, com a de trás na sombra.
function pecasDaPerna(calca, botas, rig, t) {
  const { width: w, height: h } = calca, p = rig.perto;
  // a coxa: o pano inteirado sob a túnica, com a joelheira da roupa
  const coxa = metade(calca, rig.divisa, true);
  ctx(coxa).clearRect(0, 0, w, h + rig.quadrilTapado);
  inteirar(coxa, p.coxa, { sombra: 0.94 }); catar(coxa);
  const pano = corDoMeio(ctx(coxa).getImageData(0, 0, w, h).data) ?? [80, 62, 50];
  // a bota da direita da pose, que já está de perfil
  const bota = metade(botas, rig.divisa, false);
  catar(bota);
  const px = ctx(bota).getImageData(0, 0, w, h), [, , , fim] = caixa(px, 0);
  let soma = 0, n = 0;
  for (let x = 0; x < w; x++) if (px.data[((fim - 22) * w + x) * 4 + 3] > 128) { soma += x; n++; }
  const tornozelo = [n ? soma / n - w / 2 : p.tornozelo[0], fim - h - 10];
  const couro = corDoMeio(px.data) ?? pano;
  return { coxa, bota, pano, couro, tornozelo, joelhoArte: p.joelho };
}

function pernaTrote(g, w, h, a, t, lado, [px, ay, giro], dx) {
  const [hx, hy] = t.quadril[lado.nome];
  const quadril = [hx + dx, hy + lado.sobe], pe = [hx + px, ay], k = joelho(quadril, pe, t.coxa, t.canela);
  const P = ([x, y]) => [w / 2 + x, h + y];
  const cor = (f) => `rgb(${a.pano.map((v) => Math.round(v * f * (1 - lado.sombra))).join(',')})`;
  const canela = Math.atan2(k[0] - pe[0], pe[1] - k[1]); // giro da canela a partir da vertical
  // contorno e pano da coxa e do joelho
  gomo(g, P(quadril), 13, P(k), 11, '#22181a'); gomo(g, P(k), 10, P(pe), 8, '#22181a');
  gomo(g, P(quadril), 11, P(k), 9, cor(1)); gomo(g, P(k), 8, P(pe), 6, cor(0.8));
  // a textura do pano e a joelheira, presas ao joelho e giradas com a coxa
  const giraCoxa = Math.atan2(quadril[0] - k[0], k[1] - quadril[1]) - Math.atan2(t.quadril.perto[0] - a.joelhoArte[0], a.joelhoArte[1] - t.quadril.perto[1]);
  const por = (img, junta, ang, naArte, clip) => {
    g.save();
    g.translate(...P(junta)); g.rotate(ang); g.translate(-w / 2 - naArte[0], -h - naArte[1]);
    if (clip) { g.beginPath(); clip(); g.clip(); }
    g.drawImage(img, 0, 0);
    g.restore();
  };
  g.save(); g.beginPath();
  const paraK = Math.atan2(k[1] - quadril[1], k[0] - quadril[0]), [q0, k0] = [P(quadril), P(k)];
  g.arc(...q0, 11, paraK + Math.PI / 2, paraK - Math.PI / 2); g.arc(...k0, 11, paraK - Math.PI / 2, paraK + Math.PI / 2); g.closePath(); g.clip(); // a arte não passa do contorno da perna
  por(lado.coxa, k, giraCoxa, a.joelhoArte);
  g.restore();
  // o couro por baixo do tornozelo: a cunha entre o cano e o pé, quando os dois giram diferente, não fica furada
  g.fillStyle = `rgb(${a.couro.map((v) => Math.round(v * 0.75 * (1 - lado.sombra))).join(',')})`;
  g.beginPath(); g.arc(...P(pe), 8, 0, 2 * Math.PI); g.fill();
  // o pé e, por cima, o cano da bota: cada um gira no tornozelo, com um disco em comum
  const [ax, ayA] = a.tornozelo, disco = (raio) => { g.moveTo(...P([ax + raio, ayA])); g.arc(...P(a.tornozelo), raio, 0, 2 * Math.PI); };
  por(lado.bota, pe, giro, a.tornozelo, () => { g.rect(0, h + ayA, w, -ayA); disco(11); });
  por(lado.bota, pe, canela, a.tornozelo, () => { g.rect(0, 0, w, h + ayA - 4); disco(8); }); // o cano acaba num disco: os cantos do peito do pé não descem abaixo da sola
}

// Os 12 quadros do trote e o do meio do caminho, com as peças já preparadas por `fazerPasso`.
function fazerTrote(textures, cls, r, rig) {
  const t = rig.trote, o = t.outro, { w, h } = r;
  const torso = r.em('corpo'), maos = r.em('maos'), cabeca = r.em('cabeca'), arma = r.em('punho'), apoio = r.em('apoio'), calca = r.em('calca'), botas = r.em('botas');
  const lixo = [];
  const novo = (c) => { lixo.push(c); return c; };
  const a = pecasDaPerna(calca, botas, rig, t);
  lixo.push(a.coxa, a.bota);
  const lados = {
    perto: { nome: 'perto', coxa: a.coxa, bota: a.bota, sombra: 0 },
    longe: { nome: 'longe', sombra: 0.4, coxa: novo(escurecer(recorte(a.coxa, [[-120, -230], [120, -230], [120, 5], [-120, 5]]), 0.4)), bota: novo(escurecer(recorte(a.bota, [[-120, -230], [120, -230], [120, 5], [-120, 5]]), 0.4)) },
  };
  // os braços: o de cima vem do corpo, o antebraço com a mão vem da peça das mãos
  const braco = novo(recorte(torso, rig.braco.forma));
  ctx(braco).clearRect(0, h - 104, w, 104);
  const esq = novo(metade(maos, 0, true)), dir = novo(metade(maos, 0, false));
  const ate = (x0, x1, y) => [[x0, y], [x1, y], [x1, 0], [x0, 0]];
  const antebraco = novo(recorte(esq, ate(-120, -28, -130)));
  // o traço que sobra do cabo, por cima e à direita da mão
  const limpo = novo(recorte(antebraco, [[-35, -110], [-20, -110], [-20, -80], [-31, -80], [-31, -94], [-35, -98]], true));
  catar(limpo, h, false, 160);
  const livre = novo(recorte(dir, ate(14, 120, -130)));
  catar(livre, h, true, 160);
  const bracoLivre = novo(recorte(torso, o.forma));
  const corDe = (c, senao) => corDoMeio(ctx(c).getImageData(0, 0, w, h).data) ?? senao;
  const manga = corDe(bracoLivre, [90, 75, 60]), pano = corDe(braco, manga);
  // o tronco sem os braços, inteirado onde eles o tapavam
  const tronco = novo(recorte(novo(recorte(torso, t.corta, true)), o.corta, true));
  for (const forma of [rig.axila, rig.outraAxila]) if (forma) sombrear(tronco, forma);
  ctx(tronco).drawImage(recorte(esq, ate(-28, 0, -200)), 0, 0); // o que é do peito e veio nas mãos
  for (const [x0, x1] of [[-70, -27], [20, 70]]) roer(tronco, [[x0, -152], [x1, -152], [x1, -100], [x0, -100]]); // o traço do braço que saiu
  catar(tronco, h, true, 120);
  // a armadura tem ombreira, que fica por cima do braço; a roupa de pano não
  const armadura = r.nivel.corpo > 1;
  const ombreiras = armadura ? [t.ombreira, o.ombreira].map((forma) => novo(recorte(torso, forma))) : [];
  // a arma em duas partes: o pomo, que fica encostado na mão, e o resto, atrás do corpo
  const atrasDaMao = [[-22, -123], [-66, -56], [-116, -89], [-72, -156]];
  const pomo = novo(recorte(arma, atrasDaMao)), lamina = novo(recorte(arma, atrasDaMao, true));
  const escudo = r.nivel.apoio === 'escudo';
  const comprida = r.nivel.punho === 'duas' ? 0.86 : 1; // a arma de duas mãos vai um pouco mais de viés, para caber no quadro

  // Um quadro: `q` diz onde está cada pé e quanto cada parte saiu do lugar.
  const desenhar = (chave, q) => {
    const tex = textures.get(chave), g = tex.getContext();
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, tex.width, h);
    g.setTransform(1, 0, 0, 1, t.folga, 0);
    const P = ([x, y]) => [w / 2 + x, h + y];
    const pivo = [-6, -80], noCorpo = (p, desce = q.desce) => soma(soma(pivo, [0, desce]), gira(menos(p, pivo), q.inclina));
    // a peça gira em `ang` e leva o ponto `naArte` até `em`
    const por = (img, naArte, em, ang, esc = 1, antes = null) => {
      g.save();
      g.translate(...P(em)); g.rotate(ang); g.scale(esc, esc); g.translate(...P(naArte).map((v) => -v));
      antes?.();
      g.drawImage(img, 0, 0);
      g.restore();
    };
    // um braço: ombro, cotovelo dobrado e a mão no fim
    const maoEm = (b, giro, dobra, dx) => {
      const ombro = soma(noCorpo(b.ombro), [dx, 0]), cot = soma(ombro, gira(menos(b.cotovelo, b.ombro), giro));
      return { ombro, cot, mao: soma(cot, gira(menos(b.mao, b.cotovelo), giro + dobra)), giro, ang: giro + dobra };
    };
    // o braço de cima: contorno e pano de pontas redondas, com a arte só dentro dele, e o antebraço cortado no cotovelo
    const desenharBraco = (b, m, arte, frente, cor, sombra, cima = null) => {
      const tom = (f) => `rgb(${cor.map((v) => Math.round(v * f * (1 - sombra))).join(',')})`;
      gomo(g, P(m.ombro), 9, P(m.cot), 8, '#2e201e'); gomo(g, P(m.ombro), 9, P(m.cot), 7, tom(0.9)); // sem traço na ponta do ombro
      const dir = Math.atan2(m.cot[1] - m.ombro[1], m.cot[0] - m.ombro[0]);
      g.save(); g.beginPath();
      g.arc(...P(m.ombro), 9, dir + Math.PI / 2, dir - Math.PI / 2); g.arc(...P(m.cot), 7, dir - Math.PI / 2, dir + Math.PI / 2); g.closePath(); g.clip();
      por(arte, b.ombro, m.ombro, m.giro);
      g.restore();
      cima?.();
      gomo(g, P(m.cot), 7, P(m.mao), 4.2, '#2e201e'); gomo(g, P(m.cot), 6, P(m.mao), 3, tom(0.7));
      const [cx, cy] = b.cotovelo;
      por(frente, b.cotovelo, m.cot, m.ang, 1, () => {
        g.beginPath(); g.rect(0, h + cy - 3, w, -cy + 3); g.moveTo(...P([cx + 8, cy])); g.arc(...P(b.cotovelo), 8, 0, 2 * Math.PI); g.clip();
      });
    };
    const forte = maoEm(t, q.balanco, q.dobra, -q.torce), solto = maoEm(o, q.livre, q.dobraLivre, q.torce);
    // o pomo chega até a mão, com o cabo curto e grosso
    const junto = [11 * q.quanto, 7 * q.quanto], comArma = (img, antes) => por(img, t.mao, forte.mao, q.espada, q.escala * comprida, antes);
    // a arma vai atrás de tudo, para não cobrir as pernas
    comArma(lamina, () => {
      g.lineCap = 'round';
      for (const [cor, larg] of [['#22181a', 11], ['#4a2e22', 7]]) {
        g.strokeStyle = cor; g.lineWidth = larg; g.beginPath(); g.moveTo(...P([-52 + junto[0], -98 + junto[1]])); g.lineTo(...P([-31, -84])); g.stroke();
      }
    });
    desenharBraco(o, solto, bracoLivre, livre, manga, 0.12);
    // a segunda mão vai junto: o escudo quase em pé, a arma apontada para trás
    por(apoio, o.mao, solto.mao, escudo ? -0.2 * q.livre + q.inclina * 0.5 : q.apoioGira, escudo ? 1 : 1 - 0.1 * q.quanto);
    for (const nomeLado of ['longe', 'perto']) {
      const lado = lados[nomeLado], sinal = nomeLado === 'perto' ? 1 : -1;
      lado.sobe = q.desce;
      pernaTrote(g, w, h, a, t, lado, q.pes[nomeLado], sinal * q.pelve);
    }
    por(tronco, pivo, noCorpo(pivo), q.inclina);
    if (armadura) por(ombreiras[1], o.ombro, solto.ombro, q.inclina);
    por(cabeca, t.pescoco, noCorpo(t.pescoco, q.cabeca), q.inclina * 0.2); // a cabeça compensa e segue olhando para a frente
    comArma(pomo, () => g.translate(...junto));
    desenharBraco(t, forte, braco, limpo, pano, 0, armadura ? () => por(ombreiras[0], t.ombro, forte.ombro, q.inclina) : null);
    g.setTransform(1, 0, 0, 1, 0, 0);
    tex.refresh();
  };

  const correndo = (f) => {
    const vai = Math.cos(2 * Math.PI * (f - 0.03)), sobe = (x) => quadrilTrote(x) + 80; // +1: a perna de perto na frente
    return {
      quanto: 1, pes: { perto: peTrote(t, f, t.chao.perto), longe: peTrote(t, (f + 0.5) % 1, t.chao.longe) },
      desce: sobe(f), cabeca: sobe(f - 1 / PASSOS), // a cabeça vai um quadro atrasada
      inclina: t.inclina, torce: 5 * vai, pelve: vai,
      balanco: 0.4 + 0.32 * vai, dobra: -0.5, // o braço da arma balança mais para trás
      livre: 0.16 - 0.55 * vai, dobraLivre: -1.27, // o livre, com o cotovelo dobrado: a mão vai do quadril ao peito
      espada: 1.87 - 0.05 * vai, escala: 0.9, apoioGira: 1.2 - 0.15 * vai,
    };
  };
  for (let i = 0; i < PASSOS; i++) desenhar(nome(cls, i), correndo(i / PASSOS));
  // do parado ao trote: cada parte anda um quarto do caminho por quadro, e a arma passa de viés, sem furar o chão
  for (let k = 1; k <= VIRAS; k++) {
    const q = correndo((t.partida + k - 1) / PASSOS), v = k / (VIRAS + 1);
    for (const n of ['desce', 'cabeca', 'inclina', 'torce', 'pelve', 'balanco', 'dobra', 'livre', 'dobraLivre', 'espada', 'apoioGira', 'quanto']) q[n] *= v;
    q.escala = 1 - 0.1 * v - 0.28 * Math.sin(Math.PI * v);
    for (const n of ['perto', 'longe']) q.pes[n] = q.pes[n].map((x, j) => t.parado[n][j] + (x - t.parado[n][j]) * v);
    desenhar(vira(cls, k), q);
  }
  for (const c of lixo) c.width = c.height = 0;
  r.soltar();
}

// Refaz os 12 quadros com as peças recolhidas.
export function fazerPasso(textures, cls, r) {
  const rig = RIG[cls], { w, h } = r;
  const torso = r.em('corpo'), pernas = r.em('pernas'), cabeca = r.em('cabeca'), maos = r.em('maos'), apoio = r.em('apoio'), arma = r.em('punho');
  const X = (v) => w / 2 + v, Y = (v) => h + v;
  // o Paladino: a capa sai do corpo antes de tudo, para nem o braço nem as pernas a levarem junto
  let capa = null;
  if (rig.capa && r.nivel.corpo > 1) capa = fazerCapa(torso, rig.capa);
  if (rig.aba) {
    const aba = r.nivel.corpo > 1 ? rig.aba : rig.casaco, g = ctx(torso);
    g.save(); g.beginPath(); g.rect(0, Y(-92), w, h); contorno(g, aba, w, h); g.clip('evenodd'); g.clearRect(0, Y(-92), w, h); g.restore();
    roer(torso, aba); // o traço da arma que passava por cima
    sombrear(torso, aba, 0.86);
    g.save(); g.globalCompositeOperation = 'source-atop'; g.strokeStyle = 'rgb(34, 24, 22)'; g.lineWidth = 3;
    g.beginPath(); for (const [x, y] of aba.slice(2)) g.lineTo(X(x), Y(y)); g.stroke(); g.restore();
  }
  if (rig.cintura) ctx(torso).clearRect(0, Y(rig.cintura), w, -rig.cintura); // restos de perna que vieram na folha do corpo
  if (rig.saia) { // o que passa da barra (sobra do corte da arma) sai, e o que falta é inteirado
    const g = ctx(torso);
    g.save(); g.beginPath(); g.rect(0, Y(-92), w, h); contorno(g, rig.saia, w, h); g.clip('evenodd'); g.clearRect(X(-24), Y(-92), w, h); g.restore();
    inteirar(torso, rig.saia, { come: 4, descendo: true });
    // o contorno da barra, num traço só
    g.save(); g.globalCompositeOperation = 'source-atop'; g.strokeStyle = 'rgb(34, 24, 22)'; g.lineWidth = 3;
    g.beginPath(); for (const [x, y] of rig.saia.slice(2)) g.lineTo(X(x), Y(y)); g.stroke(); g.restore();
  }
  if (rig.vao) sombrear(torso, rig.vao, rig.vaoSombra);
  for (const [x0, y0, x1, y1] of rig.apara ?? []) ctx(pernas).clearRect(X(x0), Y(y0), x1 - x0, y1 - y0);
  if (rig.virilha) { const [x0, y0, x1, y1] = rig.virilha; ctx(pernas).clearRect(X(x0), Y(y0), x1 - x0, y1 - y0); } // fiapos entre as pernas
  catar(torso, rig.barra ? h - 30 : h);
  if (rig.trote) { fazerTrote(textures, cls, r, rig); return; }
  const pes = [['longe', false], ['perto', true]].map(([k, esquerda]) => {
    const p = rig[k], c = metade(pernas, rig.divisa, esquerda);
    if (p.coxa) { ctx(c).clearRect(0, 0, w, Y(rig.quadrilTapado)); inteirar(c, p.coxa, { sombra: 0.94, claro: rig.claro, cor: rig.pano && corDoPano(c, rig.pano) }); catar(c); }
    if (p.canela) { catar(c, c.height, true); canela(c, p); }
    const px = ctx(c).getImageData(0, 0, w, h);
    c.width = c.height = 0;
    return { p, px, limite: caixa(px, 64), meio: sola(px), fase: esquerda ? 0 : 0.5 };
  });
  // o braço da arma sai do corpo, com a mão e a arma, e gira no ombro
  let braco = null, livre = null, costas = null;
  if (rig.braco) {
    const { forma, fica, ate = -96, aba, leva, costas: atras } = rig.braco, tronco = tela(w, h);
    let solta = arma, presa = apoio;
    if (atras) { // o que é das costas sai da folha da arma e vai com o tronco
      costas = tela(w, h);
      const cg = ctx(costas);
      cg.save(); poligono(cg, atras, w, h); cg.clip(); cg.drawImage(arma, 0, 0); cg.restore();
      ctx(arma).save(); poligono(ctx(arma), atras, w, h); ctx(arma).clip(); ctx(arma).clearRect(0, 0, w, h); ctx(arma).restore();
    }
    if (leva === 'apoio') [solta, presa] = [apoio, arma];
    braco = tela(w, h); livre = tela(w, h);
    const bg = ctx(braco);
    // do corpo só vem o braço de cima; antebraço e mão são da peça das mãos
    bg.save(); poligono(bg, forma, w, h); bg.clip(); bg.drawImage(torso, 0, 0); bg.clearRect(0, Y(ate), w, -ate); bg.restore();
    bg.drawImage(metade(maos, 0, true), 0, 0);
    catar(braco, h, false, 160);
    bg.drawImage(solta, 0, 0);
    const tg = ctx(tronco);
    tg.drawImage(torso, 0, 0);
    tg.save(); poligono(tg, forma, w, h); tg.clip(); tg.clearRect(0, Y(fica), w, aba ? aba - fica : h); tg.restore();
    ctx(torso).clearRect(0, 0, w, h); ctx(torso).drawImage(tronco, 0, 0);
    for (const forma of [rig.axila, rig.outraAxila]) if (forma) sombrear(torso, forma);
    ctx(livre).drawImage(metade(maos, 0, false), 0, 0);
    ctx(livre).drawImage(presa, 0, 0);
  }
  // no manto, cada mão leva a sua peça junto
  const maoDeFora = rig.maoLivre ? metade(maos, 0, true) : null, maoDaArma = rig.maoLivre ? metade(maos, 0, false) : null;
  // o que pende da arma (a lanterna) sai dela para balançar à parte
  let pendurado = null;
  if (rig.pende) {
    pendurado = tela(w, h);
    const pg = ctx(pendurado), ag = ctx(arma);
    pg.save(); poligono(pg, rig.pende.area, w, h); pg.clip(); pg.drawImage(arma, 0, 0); pg.restore();
    ag.save(); poligono(ag, rig.pende.area, w, h); ag.clip(); ag.clearRect(0, 0, w, h); ag.restore();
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

  const pxCapa = capa && ctx(capa).getImageData(0, 0, w, h), caixaCapa = capa && caixa(pxCapa, 12);
  for (let i = 0; i < PASSOS; i++) {
    const fase = i / PASSOS, t = textures.get(nome(cls, i)), g = t.getContext();
    const sobe = rig.corpo * Math.cos(4 * Math.PI * fase); // baixo no contato, alto na passagem
    const vai = Math.cos(2 * Math.PI * (fase + 0.04)); // +1: perna de perto na frente; o braço do mesmo lado vai atrás
    g.clearRect(0, 0, w, h);
    if (capa) { // presa nos ombros, a barra vai e volta atrasada em relação ao passo
      const onda = rig.capa.balanca * Math.sin(4 * Math.PI * fase - 1.8);
      mover(pxCapa, tg, (x, y, q) => { const peso = suave(preso((y - Y(-110)) / 80)); q[0] = x - onda * peso; q[1] = y - sobe; }, caixaCapa);
      g.drawImage(tmp, 0, 0);
    }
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
      tronco(livre, (rig.braco.outraVai ?? 3.5) * vai, sobe);
      if (costas) tronco(costas, 0, sobe, 0.025);
      tronco(braco, 0, sobe, (rig.braco.angulo ?? 0.11) * vai, rig.braco.ombro);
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
      tronco(maoDeFora, -ml.vai * vai, sobe);
      tronco(maoDaArma, ma.vai * vai, sobe);
      // o cajado balança em volta da mão que o segura
      const ang = (ma.balanca ?? 0) * vai;
      tronco(arma, ma.vai * vai, sobe, ang, ma.em);
      if (pendurado) { // a lanterna vai junto e balança no gancho, atrasada
        g.save();
        g.translate(X(ma.em[0]) + ma.vai * vai, Y(ma.em[1]) + sobe); g.rotate(ang); g.translate(-X(ma.em[0]), -Y(ma.em[1]));
        tronco(pendurado, 0, 0, rig.pende.angulo * Math.sin(2 * Math.PI * fase - 1), rig.pende.em);
        g.restore();
      }
      g.drawImage(apoio, -ml.vai * vai, sobe);
    }
    t.refresh();
  }
  for (const c of [capa, corpo, tmp, braco, livre, costas, maoDeFora, maoDaArma, pendurado]) if (c) c.width = c.height = 0;
  r.soltar();
}

// Liga o quadro à distância: enquanto a animação de andar está no sprite, quem manda no quadro é o caminho feito.
export function andarPorDistancia(scene, spr, cls) {
  const chave = `${cls}-walk`, rig = RIG[cls], partida = (rig.trote ?? rig).partida;
  let andando = false, ux = 0, uy = 0, d = 0, d0 = 0, assenta = null;
  const passo = () => {
    if (!spr.active) return;
    const anim = spr.anims.currentAnim;
    if (anim?.key !== chave) {
      if (!andando) return;
      andando = false;
      if (anim?.key !== `${cls}-idle`) return;
      // ao parar, junta os pés por um instante antes de voltar a respirar
      spr.anims.pause();
      const voltar = () => {
        spr.anims.resume();
        if (rig.trote) spr.anims.setCurrentFrame(spr.anims.currentFrame); // sem esperar o próximo quadro do parado, que demora
      };
      // quem trota desfaz o trote em quadros de 50 ms; os outros ficam 70 ms na passagem
      const descer = (k) => {
        if (!spr.active || spr.anims.currentAnim !== anim) return;
        if (!k) { voltar(); return; }
        spr.setTexture(vira(cls, k));
        assenta = scene.time.delayedCall(50, () => descer(k - 1));
      };
      if (rig.trote) { descer(Math.min(VIRAS, Math.round((d - d0) * PASSOS) + 1)); return; }
      spr.setTexture(nome(cls, partida));
      assenta = scene.time.delayedCall(70, () => { if (spr.active && spr.anims.currentAnim === anim) voltar(); });
      return;
    }
    if (!andando) {
      andando = true;
      assenta?.remove();
      d = partida / PASSOS; // começa na passagem, a pose mais parecida com a de parado
      d0 = d;
      ux = spr.x; uy = spr.y;
      spr.anims.pause();
    }
    const px = ciclo(cls) * Math.abs(spr.scaleX || 1);
    d += Math.hypot(spr.x - ux, spr.y - uy) / (scene.scene.key === 'Mapa' ? Math.max(px, CICLO_NO_MAPA) : px);
    ux = spr.x; uy = spr.y;
    const k = Math.round((d - d0) * PASSOS); // quem trota sai do parado nos três primeiros quadros andados
    if (rig.trote && k < VIRAS) { if (spr.texture.key !== vira(cls, k + 1)) spr.setTexture(vira(cls, k + 1)); return; }
    const i = Math.round(d * PASSOS) % PASSOS;
    if (spr.texture.key !== nome(cls, i)) spr.anims.setCurrentFrame(anim.frames[i]);
  };
  scene.events.on('postupdate', passo);
  const soltar = () => { scene.events.off('postupdate', passo); scene.events.off('shutdown', soltar); };
  scene.events.once('shutdown', soltar);
  spr.once('destroy', soltar);
}
