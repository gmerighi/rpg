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
    // o trote dos heróis de calça: troca a caminhada acima por um passo de corrida, montado em `fazerTrote`.
    // passada/apoio: o ciclo; `avanco`: o quanto o apoio fica à frente do quadril; `sobe`: o sobe e desce; `grosso`: a perna;
    // `arma` e `outra`: o que vai em cada mão (de que folha, por onde se segura, o cabo que a mão tapa e o quanto gira)
    trote: {
      passada: 75, apoio: 0.32, partida: 2, inclina: 0.14, folga: 56, // `folga`: o quadro é mais largo, para a espada caber atrás
      quadril: { perto: [-13, -80], longe: [1, -84] }, chao: { perto: -8, longe: -12 }, coxa: 34, canela: 30, // o quadril de trás sobe com o chão de trás
      sobe: 4, avanco: 4, ponta: 22, calcanhar: 1, grosso: 1, eixo: -6,
      ombro: [-37, -140], cotovelo: [-43, -117], mao: [-40, -90], pescoco: [-2, -160],
      corta: [[-70, -150], [-30, -150], [-27, -124], [-30, -104], [-31, -96], [-36, -88], [-36, -74], [-70, -74]], // o braço da arma, que sai do tronco
      ombreira: [[-70, -180], [-24, -180], [-24, -134], [-70, -134]], // volta por cima do braço quando a roupa é de armadura
      parado: { perto: [-12, -16, 0], longe: [12, -22, 0] }, // os tornozelos de pé, a partir do quadril
      maos: -28, outraMaos: 14, peito: -28, // onde a folha das mãos se divide, e até onde ela tem o que é do peito
      braco: { gira: 0.4, vai: 0.32, dobra: -0.5 }, livre: { gira: 0.16, vai: -0.55, dobra: -1.27 },
      arma: { de: 'punho', espada: true, gira: 1.87 },
      outra: { de: 'apoio', pega: [39, -87], cabo: [[35, -97], [45, -76]], gira: 1.27 },
      outro: { // o braço livre
        ombro: [24, -141], cotovelo: [29, -118], mao: [41, -91],
        corta: [[23, -150], [62, -150], [62, -96], [34, -96], [23, -116]], ombreira: [[19, -180], [62, -180], [62, -138], [19, -138]],
        forma: [[17, -144], [30, -150], [40, -140], [47, -118], [50, -108], [30, -108], [19, -122]],
      },
    },
  },
  mage: { // de manto: o mesmo trote dos outros, com o pano deformado por linhas (`fazerManto`), sem pernas de calça
    vao: [[-24, -46], [12, -46], [12, -26], [-24, -26]], // o que a bota tapava na barra
    trote: {
      manto: true, sola: -10, giroMax: 0.75, apara: [[-12, -35, 1, -19], [27, -23, 34, -16]], cano: [2, 15, -36], boca: -36, teto: -34, passada: 63, apoio: 0.3, partida: 2, inclina: 0.12, folga: 50, // com 50, o quadro não passa do tamanho do do Ladino
      quadril: { perto: [-14, -64], longe: [8, -68] }, chao: { perto: -8, longe: -16 }, coxa: 30, canela: 28,
      // o pé no ar, quadro a quadro: [fase do ar (0 a 1), x a partir do quadril, altura, giro]. Baixo, perto da barra e sem salto
      voo: {
        perto: [[0.048, -32, -28, 0.7], [0.167, -25, -30, 1.3], [0.286, -17, -32, 1.4], [0.405, -8, -32, 1.2], [0.524, 2, -32, 0.9], [0.643, 14, -33, 0.3], [0.762, 20, -33, 0.15], [0.881, 23, -24, 0]],
        longe: [[0.048, -33, -27, 0.8], [0.167, -27, -29, 1.2], [0.286, -20, -30, 1.3], [0.405, -11, -31, 1.1], [0.524, -2, -30, 0.8], [0.643, 6, -28, 0.4], [0.762, 12, -26, 0.1], [0.881, 16, -24, 0]],
      },
      sobe: 4, avanco: 4, ponta: 21, calcanhar: 0.75, eixo: -8, folgaTopo: 3, topo: 24, cintura: -100, bainha: -24, // `folgaTopo`: o capuz não passa do alto do quadro
      parado: { perto: [-12, -16, 0], longe: [10, -20, 0] },
      pano: { joelho: 6.5, ergue: 9, barra: [3, 3], voo: [9, 3], cabeca: 0.5 },
      nuca: [-8, -132], gola: [-142, -158], // a cabeça: abaixo da primeira altura a gola vai com o tronco, acima da segunda o rosto compensa
      cordoes: { x: 8, y: -97, largo: 14, fim: -52, giro: 0.105 }, // o que pende do cinto balança atrasado
      apara: [[27, -21, 34, -14], [-6, -34, 9, -24]], // sobras do corte do cajado na bota
      // o braço livre: sai do manto inteiro; abaixo do cotovelo vão o punho da manga e a mão, e o pano solto fica com o de cima
      livre: {
        ombro: [-35, -132], cotovelo: [-44, -103], mao: [-39, -80], pescoco: [-30, -126],
        forma: [[-46, -146], [-28, -135], [-26, -110], [-29, -96], [-33, -90], [-32, -78], [-35, -69], [-47, -69], [-51, -76], [-62, -76], [-68, -92], [-56, -118]], // o pano comprido que pende abaixo da manga fica no manto
        justa: [[-46, -146], [-28, -135], [-26, -110], [-29, -96], [-32.5, -91], [-34.5, -87], [-34.2, -79], [-35.5, -73.5], [-37.5, -70.5], [-41, -70], [-45, -73], [-47.5, -78], [-51, -76], [-62, -76], [-68, -92], [-56, -118]], // o que anda com o braço: rente à mão, sem levar manto junto
        gira: 0.08, vai: 0.24, dobra: -0.85,
        beira: [[-39, -90], -50], // abaixo da mão, o manto desce reto daqui até essa altura
      },
      // o braço do cajado não sai do manto: a manga é a da arte, levada junto com a mão (`em`), que gira um pouco com o cajado
      arma: { pega: [41, -116], raio: 30, leva: [5, 3], vai: [3, 1.5], giro: 0.25, inclina: 0.48, chao: -18 }, // `chao`: até onde o pé do cajado desce
      // o pano comprido da manga (roupa 15): se ele aparece abaixo do braço (`olha`), completa o que a manga tapava
      caido: { olha: [-72, -60, -50, -30], amostra: -40, funde: -50, forma: [[-44, -127], [-34, -124], [-33, -38], [-42, -31], [-46, -37], [-53, -33], [-57, -41], [-63, -44], [-65, -58], [-63, -84], [-59, -104], [-54, -116]] },
      // o torso que o braço tapava, completado com o pano do lado
      ombros: [[-46, -146], [-26, -146], [-28, -130], [-42, -124]],
      axila: [[[-36, -134], [-22, -128], [-22, -66], [-34, -60], [-44, -60], [-40, -96]]],
    },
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
    // leve e comprido: tronco mais inclinado, calcanhar alto e mais tempo no ar; a adaga para trás e o arco na outra mão
    trote: {
      passada: 76, apoio: 0.29, partida: 2, inclina: 0.21, folga: 56,
      quadril: { perto: [-19, -80], longe: [-5, -84] }, chao: { perto: -8, longe: -12 }, coxa: 34, canela: 30,
      sobe: 3, avanco: 4, ponta: 22, calcanhar: 1.1, grosso: 0.9, fino: 0.76, eixo: -10,
      ombro: [-43, -136], cotovelo: [-49, -113], mao: [-50, -89], pescoco: [-8, -148], juntos: true, soMaos: true,
      corta: [[-75, -146], [-41, -146], [-36, -128], [-35, -108], [-33, -78], [-75, -78]],
      parado: { perto: [-19, -18, 0], longe: [15, -22, 0] },
      maos: -25, outraMaos: 0,
      braco: { gira: 0.3, vai: 0.45, dobra: -0.8 }, livre: { gira: 0.15, vai: -0.5, dobra: -1.1 },
      arma: { de: 'apoio', pega: [-49, -88], cabo: [[-56, -91], [-42, -85]], gira: 2.3 },
      outra: { de: 'punho', pega: [31, -95], gira: 0.25, arco: true },
      outro: { ombro: [9, -135], cotovelo: [16, -112], mao: [23, -90], corta: [[11, -142], [45, -142], [45, -76], [13, -76], [9, -112]] },
      textura: true,
      // o casaco comprido (roupa 25): as duas abas saem do tronco e abrem e fecham com as pernas
      abas: [[[-66, -96], [-27, -96], [-22, -72], [-30, -46], [-33, -18], [-66, -18]], [[11, -96], [36, -96], [36, -18], [17, -18], [13, -62], [9, -80]]], corte: -80,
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
    // curto e pesado: passos curtos, tronco quase em pé que balança para os lados, o martelo baixo atrás e a barba atrasada
    trote: {
      passada: 52, apoio: 0.33, partida: 2, inclina: 0.09, folga: 56,
      quadril: { perto: [-22, -68], longe: [2, -72] }, chao: { perto: -8, longe: -12 }, coxa: 28, canela: 26,
      sobe: 3, avanco: 14, ponta: 20, calcanhar: 0.8, grosso: 1.3, textura: true, eixo: -6, balanca: 0.065, gingado: 4, barba: -150, rigido: true,
      ombro: [-43, -130], cotovelo: [-52, -103], mao: [-50, -72], pescoco: [-2, -130], juntos: true,
      corta: [[-90, -145], [-38, -145], [-32, -115], [-36, -100], [-38, -55], [-90, -55]],
      ombreira: [[-90, -170], [-30, -170], [-30, -128], [-90, -128]],
      parado: { perto: [-11, -18, 0], longe: [22, -22, 0] },
      maos: -25, outraMaos: 20,
      barra: [[-36, -92], [30, -92], [30, -66], [18, -52], [0, -48], [-16, -52], [-34, -62]], // abaixo dela, só perna
      braco: { gira: 0.2, vai: 0.22, dobra: -0.35 }, livre: { gira: 0.1, vai: -0.28, dobra: -0.8 },
      arma: { de: 'punho', pega: [-50, -71], cabo: [[-70, -78], [-36, -65]], gira: 2.2 },
      outra: { de: 'apoio', pega: [49, -72], cabo: [[46, -85], [57, -58]], gira: -0.2 },
      outro: {
        ombro: [23, -126], cotovelo: [39, -104], mao: [49, -74], corta: [[31, -138], [75, -138], [75, -55], [34, -55], [31, -90]],
        ombreira: [[24, -170], [75, -170], [75, -126], [24, -126]],
      },
    },
  },
  paladin: null, // montado abaixo, sobre o do Guerreiro: o mesmo boneco
  priestess: { // de manto como o Mago, ereta e serena: passada curta, saia larga, os braços quietos junto do corpo
    vao: [[-28, -48], [14, -48], [14, -30], [-28, -30]],
    trote: {
      manto: true, boca: -30, passada: 56, apoio: 0.31, partida: 2, inclina: 0.035, folga: 50,
      quadril: { perto: [-10, -64], longe: [2, -68] }, chao: { perto: -8, longe: -16 }, coxa: 30, canela: 28, toco: 20,
      voo: {
        perto: [[0.034, -46, -23, 0.4], [0.155, -40, -25, 0.8], [0.275, -32, -26, 0.9], [0.396, -23, -27, 0.8], [0.517, -13, -28, 0.6], [0.638, -3, -28, 0.35], [0.758, 5, -26, 0.15], [0.879, 10, -22, 0]],
        longe: [[0.034, -46, -26, 0.4], [0.155, -40, -28, 0.7], [0.275, -32, -28, 0.8], [0.396, -23, -29, 0.7], [0.517, -13, -29, 0.5], [0.638, -3, -28, 0.3], [0.758, 5, -26, 0.1], [0.879, 10, -24, 0]],
      },
      sobe: 3, avanco: 2, ponta: 21, calcanhar: 0.75, eixo: -10, folgaTopo: 3, topo: 24, cintura: -105, bainha: -30,
      parado: { perto: [-18, -16, 0], longe: [5, -20, 0] },
      pano: { joelho: 4, ergue: 4, barra: [2, 2], voo: [4, 3], cabeca: 0.5 }, // `joelho`, `ergue`, `barra` e `voo`: quanto o pano sai do lugar
      nuca: [-8, -140], gola: [-150, -164],
      cordoes: { x: 8, y: -98, largo: 10, fim: -55, giro: 0.06 }, // a ponta da faixa
      // as duas mãos não saem do manto: a manga é a da arte, levada junto com a mão
      mao: { em: [-40, -88], raio: 30, leva: [2, -1], vai: 5 },
      arma: { pega: [39, -116], raio: 28, leva: [4, 2], vai: [2, 1], giro: 0.2, inclina: 0.4, chao: -18, tapado: [26, 18, 9], cabo: [2, 4.5] },
    },
  },
  necromancer: { // curvado, o manto pesado arrastando atrás, a lanterna recolhida
    trote: {
      manto: true, forro: [-13, 13, -31], apara: [[-12, -33, -3, -20]], boca: -34, passada: 62, apoio: 0.34, partida: 2, inclina: 0.19, folga: 52,
      quadril: { perto: [-10, -64], longe: [2, -68] }, chao: { perto: -8, longe: -16 }, coxa: 30, canela: 28, toco: 10,
      voo: {
        perto: [[0.05, -50, -23, 0.5], [0.16, -44, -24, 0.9], [0.27, -36, -25, 1], [0.39, -26, -26, 0.9], [0.52, -15, -26, 0.6], [0.64, -4, -26, 0.35], [0.76, 6, -24, 0.15], [0.88, 12, -21, 0]],
        longe: [[0.05, -50, -26, 0.5], [0.16, -44, -27, 0.8], [0.27, -36, -28, 0.9], [0.39, -26, -28, 0.8], [0.52, -15, -28, 0.5], [0.64, -4, -27, 0.3], [0.76, 6, -26, 0.1], [0.88, 12, -23, 0]],
      },
      sobe: 3, avanco: 2, ponta: 21, calcanhar: 0.75, eixo: -10, folgaTopo: 3, topo: 24, cintura: -105, bainha: -32,
      parado: { perto: [-18, -16, 0], longe: [5, -20, 0] },
      pano: { joelho: 4, ergue: 4, barra: [1, 2], voo: [12, 3], cabeca: 0.75 },
      nuca: [-8, -146], gola: [-148, -166],
      mao: { em: [-37, -86], raio: 34, leva: [3, 0], vai: 3 },
      arma: { pega: [38, -116], raio: 28, leva: [4, 4], vai: [2, 1], giro: 0.46, inclina: 0.46, mao: [[-4, -11], [11, -11], [11, 10], [-1, 10], [-5, 3], [-5, -5]], chao: -18, tapado: [26, 18, 9], cabo: [0, 9] },
    },
  },
};
// O Paladino é o boneco do Guerreiro, com o trote mais firme (menos inclinado), e duas peças de pano à parte: a capa, atrás das pernas, e a aba da frente, presa ao quadril.
const { saia: _, cintura: __, axila: ___, trote: ____, ...doGuerreiro } = RIG.warrior;
RIG.paladin = {
  ...doGuerreiro,
  trote: { ...RIG.warrior.trote, outro: { ...RIG.warrior.trote.outro, corta: [[23, -150], [62, -150], [62, -74], [37, -74], [27, -96], [23, -116]] }, inclina: 0.105, apoio: 0.36, sobe: 6, pano3: [[[-30, -96], [30, -96], [28, -84], [18, -70], [4, -67], [-14, -74], [-28, -84]]] }, // passada curta, mais fundo no apoio e menos tempo no ar
  aba: [[-30, -102], [30, -102], [28, -84], [18, -70], [4, -67], [-14, -74], [-28, -84]], // o tabardo, em ponta e curto o bastante para a joelheira aparecer
  axila: [[-36, -130], [-28, -136], [-18, -148], [-12, -136], [-16, -96], [-30, -90], [-36, -104]],
  outraAxila: [[10, -140], [22, -140], [23, -120], [20, -104], [10, -100]], // a mão livre balança e abre uma fresta
  casaco: [[-30, -102], [30, -102], [23, -80], [16, -66], [2, -58], [-14, -62], [-27, -72]], // a roupa 1 é um casaco, sem capa
  capa: {
    // onde a arte mostra a capa: atrás da perna esquerda da tela e uma nesga à direita
    asa: [[-72, -90], [-30, -90], [-30, -22], [-72, -22]], // a asa da capa atrás da perna, com as dobras: é dela que a capa do trote é feita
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
      const topo = RIG[cls].trote?.topo;
      if (topo && lugar === 'punho') {
        const [x, y] = celula(0);
        ctx((grupos.alto ??= tela(w, h + topo))).drawImage(im, Math.round(x - w / 2), Math.round(y - h) - topo, w, h + topo, 0, 0, w, h + topo);
      }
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

// A capa: a asa que a arte mostra, linha por linha (onde começa e onde acaba a tinta), para esticar com as dobras.
function fazerCapa(torso, { asa }) {
  const c = recorte(torso, asa), { width: w, height: h } = c, { data: d } = ctx(c).getImageData(0, 0, w, h), linhas = [];
  for (let y = 0; y < h; y++) {
    let x0 = 0;
    while (x0 < w && d[(y * w + x0) * 4 + 3] < 200) x0++;
    let x1 = x0;
    while (x1 < w && d[(y * w + x1) * 4 + 3] >= 200) x1++;
    if (x1 - x0 > 12) linhas.push([y, x0 + 2, x1 - 2]); // sem o contorno: o da capa é desenhado depois
  }
  if (linhas.length <= 12) { c.width = c.height = 0; return null; }
  const meio = (i) => linhas.map((l) => l[i]).sort((a, b) => a - b)[linhas.length >> 1]; // a mesma largura em todas: a dobra não serrilha
  return { c, linhas, x0: meio(1), x1: meio(2) };
}

// A capa presa nos ombros, aberta para trás: `onda` é a fase (0 a 1) e a barra bate atrasada em relação ao passo.
function desenharCapa(g, w, h, { c, linhas, x0, x1 }, ombros, voo, onda) {
  const [ox, oy] = ombros, X = (v) => w / 2 + ox + v, Y = (v) => h + oy + v, N = 34;
  const bate = (k, fase) => Math.sin(2 * Math.PI * (2 * onda - fase) - k * 2.6) * k * k;
  const tras = (k) => [-19 - 50 * voo * k ** 1.3 + 7 * bate(k, 0.1), 2 + 94 * k + 4 * bate(k, 0.3)];
  const frente = (k) => [17 - 26 * voo * k ** 1.4 + 3 * bate(k, 0.25), 2 + 98 * k];
  const barra = [0.25, 0.5, 0.75].map((u, i) => {
    const [ax, ay] = tras(1), [bx, by] = frente(1);
    return [ax + (bx - ax) * u, ay + (by - ay) * u + (i % 2 ? -5 : 4) + 4 * Math.sin(2 * Math.PI * (2 * onda - u) - 2)];
  });
  const borda = () => {
    g.beginPath();
    for (let i = 0; i <= N; i++) { const [x, y] = tras(i / N); g[i ? 'lineTo' : 'moveTo'](X(x), Y(y)); }
    let antes = tras(1);
    for (const [x, y] of [...barra, frente(1)]) { g.quadraticCurveTo(X((antes[0] + x) / 2), Y(Math.max(antes[1], y) + 4), X(x), Y(y)); antes = [x, y]; }
    for (let i = N; i >= 0; i--) { const [x, y] = frente(i / N); g.lineTo(X(x), Y(y)); }
    g.closePath();
  };
  g.save(); borda(); g.clip();
  for (let i = 0; i < N + 8; i++) { // passa da barra, para o recorte dela não ficar vazio
    const k = i / N, m = Math.min(1, k), [ax] = tras(m), [bx] = frente(m), dobra = 5 * bate(m, 0.55);
    const [sy] = linhas[Math.min(linhas.length - 1, Math.floor(linhas.length * (0.08 + 0.6 * m)))];
    g.drawImage(c, x0, sy, x1 - x0, 1, X(ax - 8 + dobra), Y(2 + 94 * k + 4 * bate(m, 0.3) * (1 - k / 2)), bx - ax + 16, 94 / N + 4);
  }
  const s = g.createLinearGradient(0, Y(0), 0, Y(60));
  s.addColorStop(0, 'rgba(12, 8, 10, 0.55)'); s.addColorStop(1, 'rgba(12, 8, 10, 0)');
  g.fillStyle = s; g.fillRect(X(-120), Y(-4), 160, 70); // à sombra dos ombros
  g.restore();
  borda(); g.lineJoin = 'round'; g.lineWidth = 2; g.strokeStyle = '#1e1618'; g.stroke();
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

// A altura do quadril de perto na fase `f`: baixo no meio do apoio, alto no ar, duas vezes por ciclo.
export function quadrilTrote(t, f) {
  const a = t.apoio, meio = (a + 0.5) / 2;
  const pontos = [[meio - 0.5, -4], [0, 1.5], [a / 2, 4], [a, -1.5], [meio, -4], [0.5, 1.5], [0.5 + a / 2, 4]];
  return t.quadril.perto[1] + curva(pontos, ((f % 0.5) + 0.5) % 0.5)[0] * t.sobe / 4;
}

// Onde está o pé na fase `q` do ciclo dele, a partir do quadril: o tornozelo (x, y) e o giro da bota (positivo: calcanhar para cima).
// No apoio, a ponta do pé (`ponta` à frente e 10 abaixo do tornozelo) corre para trás junto com o caminho, sem escorregar, e o
// calcanhar só sobe quando a perna já não estica mais.
export function peTrote(t, q, chao) {
  const esticada = t.coxa + t.canela - 0.4, fora = [-t.ponta, -10]; // do quadril ao tornozelo, a perna quase reta
  const noApoio = (s) => { // s: 0 ao pisar, 1 ao sair
    const x = t.passada * (0.5 - s) + t.avanco, y = quadrilTrote(t, s * t.apoio) + chao + 8;
    let giro = 0, ponta = gira(fora, 0);
    while (giro < 1.3 && Math.hypot(x + ponta[0], chao + ponta[1] - y) > esticada) ponta = gira(fora, giro += 0.02);
    return [x + ponta[0], chao + ponta[1], giro];
  };
  if (q < t.apoio) return noApoio(q / t.apoio);
  const sai = noApoio(1), pisa = noApoio(0), e = (t.coxa + t.canela) / 64, alto = e * t.calcanhar;
  // no ar: o calcanhar sobe atrás, acima do joelho de apoio, o joelho puxa o pé por baixo do corpo e ele estende à frente
  const no = (u, x, sobe, giro) => [u, x * e, chao - sobe * alto, giro];
  return curva([[0, ...sai], no(0.22, -46, 36, 1.4), no(0.45, -39, 49, 1.15), no(0.62, -20, 47, 0.7), no(0.78, 9, 31, 0.1), no(0.9, 23, 16, -0.15), [1, ...pisa]], (q - t.apoio) / (1 - t.apoio));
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

// Média com os vizinhos só no que foi preenchido (o que não estava em `antes`), para o espalhar da cor não deixar riscos.
function alisar(c, antes, raio = 3) {
  const { width: w, height: h } = c, g = ctx(c), im = g.getImageData(0, 0, w, h), d = im.data, de = d.slice();
  for (let i = 0; i < w * h; i++) {
    if (antes[i * 4 + 3] > 230 || de[i * 4 + 3] <= 230 || de[i * 4] + de[i * 4 + 1] + de[i * 4 + 2] < 100) continue; // o contorno fica
    const soma = [0, 0, 0];
    let n = 0;
    for (let y = -raio; y <= raio; y++) for (let x = -raio; x <= raio; x++) {
      const j = (i + y * w + x) * 4;
      if (j >= 0 && j < de.length && de[j + 3] > 230 && de[j] + de[j + 1] + de[j + 2] >= 100) { soma[0] += de[j]; soma[1] += de[j + 1]; soma[2] += de[j + 2]; n++; }
    }
    for (let k = 0; k < 3; k++) d[i * 4 + k] = soma[k] / n;
  }
  g.putImageData(im, 0, 0);
}

// Um pedaço cheio da calça ou da armadura, espelhado nos dois sentidos para repetir sem emenda.
function amostra(c, lado = 16) {
  const { width: w, height: h } = c, { data: d } = ctx(c).getImageData(0, 0, w, h);
  let melhor = null, nota = lado * lado * 0.6;
  for (let y = 0; y + lado < h; y += 2) for (let x = 0; x + lado < w; x += 2) {
    let n = 0;
    for (let j = 0; j < lado; j++) for (let i = 0; i < lado; i++) { const o = ((y + j) * w + x + i) * 4; if (d[o + 3] > 230 && d[o] + d[o + 1] + d[o + 2] > 110) n++; }
    if (n > nota) { nota = n; melhor = [x, y]; }
  }
  if (!melhor) return null;
  const t = tela(lado * 2, lado * 2), g = ctx(t);
  for (const [sx, sy] of [[1, 1], [-1, 1], [1, -1], [-1, -1]]) {
    g.save(); g.translate(lado, lado); g.scale(sx, sy); g.drawImage(c, ...melhor, lado, lado, -lado, -lado, lado, lado); g.restore();
  }
  return t;
}

// Prepara as duas pernas: a mesma coxa e a mesma bota, a de perfil, com a de trás na sombra.
function pecasDaPerna(calca, botas, rig) {
  const { width: w, height: h } = calca, p = rig.perto;
  // a coxa: o pano inteirado sob a túnica, com a joelheira da roupa
  const coxa = metade(calca, rig.divisa, true);
  ctx(coxa).clearRect(0, 0, w, h + rig.quadrilTapado);
  const pintado = ctx(coxa).getImageData(0, 0, w, h).data;
  let tecido = null;
  if (rig.trote.textura) {
    const m = metade(calca, rig.divisa, true);
    tecido = amostra(m);
    m.width = m.height = 0;
  }
  inteirar(coxa, p.coxa, { sombra: 0.94, claro: rig.claro }); catar(coxa);
  alisar(coxa, pintado);
  const pano = corDoMeio(ctx(coxa).getImageData(0, 0, w, h).data) ?? [80, 62, 50];
  // a bota da direita da pose, que já está de perfil
  const bota = metade(botas, rig.divisa, false);
  catar(bota);
  const px = ctx(bota).getImageData(0, 0, w, h), [, , , fim] = caixa(px, 0);
  let soma = 0, n = 0;
  for (let x = 0; x < w; x++) if (px.data[((fim - 22) * w + x) * 4 + 3] > 128) { soma += x; n++; }
  const tornozelo = [n ? soma / n - w / 2 : p.tornozelo[0], fim - h - 10];
  const couro = corDoMeio(px.data) ?? pano;
  return { coxa, bota, pano, couro, tecido, tornozelo, joelhoArte: p.joelho };
}

function pernaTrote(g, w, h, a, t, lado, [px, ay, giro], dx) {
  const [hx, hy] = t.quadril[lado.nome];
  const quadril = [hx + dx, hy + lado.sobe], pe = [hx + px, ay], k = joelho(quadril, pe, t.coxa, t.canela);
  const P = ([x, y]) => [w / 2 + x, h + y];
  const cor = (f) => `rgb(${a.pano.map((v) => Math.round(v * f * (1 - lado.sombra))).join(',')})`;
  const canela = Math.atan2(k[0] - pe[0], pe[1] - k[1]); // giro da canela a partir da vertical
  // contorno e pano da coxa e do joelho
  const G = t.grosso;
  gomo(g, P(quadril), 11 * G + 2, P(k), 9 * G + 2, '#22181a'); gomo(g, P(k), 8 * G + 2, P(pe), 6 * G + 2, '#22181a');
  gomo(g, P(quadril), 11 * G, P(k), 9 * G, cor(1)); gomo(g, P(k), 8 * G, P(pe), 6 * G, cor(t.liso ? 0.95 : 0.8));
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
  g.arc(...q0, 11 * G, paraK + Math.PI / 2, paraK - Math.PI / 2); g.arc(...k0, 11 * G, paraK - Math.PI / 2, paraK + Math.PI / 2); g.closePath(); g.clip(); // a arte não passa do contorno da perna
  if (!t.liso) por(lado.coxa, k, giraCoxa, a.joelhoArte); // em quem mal mostra a calça, a arte inteirada só deixa listras
  g.restore();
  if (a.tecido) { // a textura da calça dentro da perna, presa à coxa e à canela, com a luz de um lado e a sombra do outro
    for (const [de, ra, ate, rb] of [[quadril, 11 * G, k, 9 * G], [k, 8 * G, pe, 6 * G]]) {
      const [x0, y0] = P(de), [x1, y1] = P(ate), ang = Math.atan2(y1 - y0, x1 - x0), comp = Math.hypot(x1 - x0, y1 - y0);
      g.save(); g.translate(x0, y0); g.rotate(ang);
      g.beginPath(); g.arc(0, 0, ra, Math.PI / 2, -Math.PI / 2); g.arc(comp, 0, rb, -Math.PI / 2, Math.PI / 2); g.closePath(); g.clip();
      g.globalAlpha = 0.85; g.fillStyle = g.createPattern(a.tecido, 'repeat'); g.fillRect(-ra, -ra, comp + ra + rb, 2 * ra);
      g.globalAlpha = 1;
      const luz = g.createLinearGradient(0, -ra, 0, ra);
      luz.addColorStop(0, `rgba(255, 244, 224, ${0.16 * (1 - lado.sombra)})`); luz.addColorStop(0.45, 'rgba(0, 0, 0, 0)'); luz.addColorStop(1, 'rgba(12, 8, 10, 0.55)');
      g.fillStyle = luz; g.fillRect(-ra, -ra, comp + ra + rb, 2 * ra);
      if (lado.sombra) { g.fillStyle = `rgba(10, 6, 12, ${lado.sombra})`; g.fillRect(-ra, -ra, comp + ra + rb, 2 * ra); }
      g.strokeStyle = 'rgba(16, 10, 12, 0.5)'; g.lineWidth = 1.5; // as dobras perto do joelho
      const x = de === quadril ? comp - 5 : 6;
      g.beginPath(); g.moveTo(x - 3, -ra); g.quadraticCurveTo(x + 4, 0, x - 1, ra * 0.6); g.stroke();
      g.restore();
    }
  }
  // o couro por baixo do tornozelo: a cunha entre o cano e o pé, quando os dois giram diferente, não fica furada
  g.fillStyle = `rgb(${a.couro.map((v) => Math.round(v * 0.75 * (1 - lado.sombra))).join(',')})`;
  g.beginPath(); g.arc(...P(pe), 8 * G, 0, 2 * Math.PI); g.fill();
  // o pé e, por cima, o cano da bota: cada um gira no tornozelo, com um disco em comum
  const [ax, ayA] = a.tornozelo, disco = (raio) => { g.moveTo(...P([ax + raio, ayA])); g.arc(...P(a.tornozelo), raio, 0, 2 * Math.PI); };
  const D = t.liso ? G : 1; // bota larga pede um disco maior na junta
  por(lado.bota, pe, giro, a.tornozelo, () => { g.rect(0, h + ayA, w, -ayA); disco(11 * D); });
  por(lado.bota, pe, canela, a.tornozelo, () => { g.rect(0, 0, w, h + ayA - 4); disco(8 * D); }); // o cano acaba num disco: os cantos do peito do pé não descem abaixo da sola
}

// Quantos pontos pintados a peça tem abaixo da altura `y`.
function pintados(c, y) {
  const { data: d } = ctx(c).getImageData(0, c.height + y, c.width, -y);
  let n = 0;
  for (let o = 3; o < d.length; o += 4) if (d[o] > 200) n++;
  return n;
}

// Os 12 quadros do trote e os de começar e parar, com as peças já preparadas por `fazerPasso`.
function fazerTrote(textures, cls, r, rig, capa) {
  const t = rig.trote, o = t.outro, { w, h } = r;
  const torso = r.em('corpo'), maos = r.em('maos'), cabeca = r.em('cabeca'), calca = r.em('calca'), botas = r.em('botas');
  const folhas = { punho: r.em('punho'), apoio: r.em('apoio') };
  const lixo = capa ? [capa.c] : [];
  const novo = (c) => { lixo.push(c); return c; };
  const a = pecasDaPerna(calca, botas, rig);
  lixo.push(a.coxa, a.bota, ...(a.tecido ? [a.tecido] : []));
  const sombra = (c) => { const n = novo(tela(w, h)); ctx(n).drawImage(c, 0, 0); return escurecer(n, 0.4); };
  const lados = {
    perto: { nome: 'perto', coxa: a.coxa, bota: a.bota, sombra: 0 },
    longe: { nome: 'longe', sombra: 0.4, coxa: sombra(a.coxa), bota: sombra(a.bota) },
  };
  // os braços: a manga vem do corpo, o antebraço com a mão vem da peça das mãos (e do corpo, em quem tem `juntos`)
  const ate = (x0, x1, y) => [[x0, y], [x1, y], [x1, 0], [x0, 0]];
  const esq = novo(metade(maos, 0, true)), dir = novo(metade(maos, 0, false));
  const inteiro = (deMaos, forma) => {
    const c = novo(recorte(torso, forma));
    ctx(c).drawImage(deMaos, 0, 0);
    return c;
  };
  const maoEsq = novo(recorte(esq, ate(-120, t.maos, -130))), maoDir = novo(recorte(dir, ate(t.outraMaos, 120, -130)));
  let braco, antebraco, bracoLivre, livre;
  if (t.juntos) {
    braco = antebraco = inteiro(maoEsq, t.corta);
    bracoLivre = livre = inteiro(maoDir, o.corta);
    catar(braco, h, false, 160); catar(livre, h, false, 160);
    if (t.soMaos) { antebraco = maoEsq; livre = maoDir; catar(antebraco, h, false, 160); catar(livre, h, false, 160); } // abaixo do cotovelo, só a peça das mãos
  } else {
    braco = novo(recorte(torso, rig.braco.forma));
    ctx(braco).clearRect(0, h - 104, w, 104);
    // o traço que sobra do cabo, por cima e à direita da mão
    antebraco = novo(recorte(maoEsq, [[-35, -110], [-20, -110], [-20, -80], [-31, -80], [-31, -94], [-35, -98]], true));
    catar(antebraco, h, false, 160);
    livre = maoDir;
    catar(livre, h, true, 160);
    bracoLivre = novo(recorte(torso, o.forma));
  }
  const corDe = (c, senao) => corDoMeio(ctx(c).getImageData(0, 0, w, h).data) ?? senao;
  // a cor vem do alto do braço, logo abaixo do ombro
  const alto = ([x, y]) => [[x - 10, y - 2], [x + 10, y - 2], [x + 10, y + 16], [x - 10, y + 16]];
  const manga = corDe(novo(recorte(torso, alto(o.ombro))), [90, 75, 60]), pano = corDe(novo(recorte(torso, alto(t.ombro))), manga);
  // o tronco sem os braços, inteirado onde eles o tapavam
  const tronco = novo(recorte(novo(recorte(torso, t.corta, true)), o.corta, true));
  if (!t.juntos) for (const forma of [rig.axila, rig.outraAxila]) if (forma) sombrear(tronco, forma);
  if (t.peito !== undefined) ctx(tronco).drawImage(recorte(esq, ate(t.peito, 0, -200)), 0, 0); // o que é do peito e veio nas mãos
  if (!t.juntos) for (const [x0, x1] of [[-70, -27], [20, 70]]) roer(tronco, [[x0, -152], [x1, -152], [x1, -100], [x0, -100]]); // o traço do braço que saiu
  catar(tronco, h, true, 120);
  // o pano que pende da cintura sai do tronco e balança por conta própria: o tabardo do Paladino e as abas do casaco comprido
  let panos = [];
  if (t.pano3) {
    panos = t.pano3.map((forma) => novo(recorte(tronco, forma)));
    ctx(tronco).clearRect(0, h - 90, w, 90);
  } else if (t.abas && pintados(tronco, -66) > 150) {
    panos = t.abas.map((forma) => novo(recorte(torso, forma))); // do corpo inteiro: a cintura do casaco não sai com o braço
    ctx(tronco).clearRect(0, h + t.corte, w, -t.corte);
    const tg = ctx(tronco);
    tg.save(); tg.beginPath(); for (const forma of t.abas) contorno(tg, forma, w, h); tg.clip(); tg.clearRect(0, 0, w, h); tg.restore();
  }
  // o braço inteiro da arma, espelhado, para a mão livre de quem não dobra o cotovelo e para quem leva escudo
  const escudo = r.nivel.apoio === 'escudo';
  let inteiroEspelho = null;
  if (t.rigido || escudo) {
    inteiroEspelho = novo(tela(w, h));
    const eg = ctx(inteiroEspelho);
    eg.translate(w, 0); eg.scale(-1, 1); eg.drawImage(braco, 0, 0); if (!t.juntos || t.soMaos) eg.drawImage(antebraco, 0, 0);
  }
  // a corda do arco, de ponta a ponta
  const corda = (folha) => {
    const d = ctx(folha).getImageData(0, 0, w, h).data, pontos = [];
    for (let y = h - 150; y < h - 60; y++) for (let x = w / 2 + 16; x < w; x++) if (d[(y * w + x) * 4 + 3] > 200) pontos.push([x, y]);
    if (pontos.length < 60) return;
    const cima = pontos[0], baixo = pontos.at(-1), g = ctx(folha), x = (y) => cima[0] + (baixo[0] - cima[0]) * (y - cima[1]) / (baixo[1] - cima[1]);
    g.save(); g.beginPath(); g.moveTo(0, cima[1] - 3); g.lineTo(x(cima[1]) - 4, cima[1] - 3); g.lineTo(x(baixo[1]) - 4, baixo[1] + 3); g.lineTo(0, baixo[1] + 3); g.closePath(); g.clip();
    g.clearRect(0, 0, w, h); g.restore();
    g.lineCap = 'round';
    for (const [cor, larg] of [['#2a2224', 2.6], ['#b9b2a8', 1.2]]) { g.strokeStyle = cor; g.lineWidth = larg; g.beginPath(); g.moveTo(...cima); g.lineTo(...baixo); g.stroke(); }
  };
  // a armadura tem ombreira, que fica por cima do braço; a roupa de pano não
  const armadura = r.nivel.corpo > 1;
  const ombreiras = [t.ombreira, o.ombreira].map((forma) => (armadura && forma ? novo(recorte(torso, forma)) : null));
  // o que é das costas (a aljava) sai da folha da arma e vai com o tronco
  let costas = null;
  if (rig.braco.costas) {
    costas = novo(recorte(folhas.punho, rig.braco.costas));
    folhas.punho = novo(recorte(folhas.punho, rig.braco.costas, true));
    catar(folhas.punho, h, false, 30); // ciscos do recorte
    ctx(folhas.punho).clearRect(w / 2 + 8, h - 94, 17, 20); // o resto da mão, que veio na folha do arco
  }
  if (!t.arma.espada) catar(folhas.punho, h, false, 30); // o mesmo na arma do Anão
  if (t.outra.arco) corda(folhas.punho);
  // a espada do Guerreiro em duas partes: o pomo, encostado na mão, e o resto, atrás do corpo
  const atrasDaMao = [[-22, -123], [-66, -56], [-116, -89], [-72, -156]];
  const pomo = t.arma.espada && novo(recorte(folhas.punho, atrasDaMao)), lamina = t.arma.espada && novo(recorte(folhas.punho, atrasDaMao, true));
  const comprida = r.nivel.punho === 'duas' ? 0.86 : 1; // a arma de duas mãos vai um pouco mais de viés, para caber no quadro

  // Um quadro: `q` diz onde está cada pé e quanto cada parte saiu do lugar.
  const desenhar = (chave, q) => {
    const tex = textures.get(chave), g = tex.getContext();
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, tex.width, h);
    g.setTransform(1, 0, 0, 1, t.folga, 0);
    const P = ([x, y]) => [w / 2 + x, h + y];
    const pivo = [t.eixo, t.quadril.perto[1]], noCorpo = (p, desce = q.desce) => soma(soma(pivo, [q.lado, desce]), gira(menos(p, pivo), q.inclina));
    // a peça gira em `ang` e leva o ponto `naArte` até `em`
    const por = (img, naArte, em, ang, esc = 1, antes = null) => {
      g.save();
      g.translate(...P(em)); g.rotate(ang); g.scale(esc, esc); g.translate(...P(naArte).map((v) => -v));
      antes?.();
      g.drawImage(img, 0, 0);
      g.restore();
    };
    // o cabo que a mão tapava na pose: liga o pomo à guarda
    const cabo = ([de, para]) => () => {
      g.lineCap = 'round';
      for (const [cor, larg] of [['#22181a', 10], ['#4a2e22', 6]]) {
        g.strokeStyle = cor; g.lineWidth = larg; g.beginPath(); g.moveTo(...P(de)); g.lineTo(...P(para)); g.stroke();
      }
    };
    // um braço: ombro, cotovelo dobrado e a mão no fim
    const maoEm = (b, giro, dobra, dx) => {
      const ombro = soma(noCorpo(b.ombro), [dx, 0]), cot = soma(ombro, gira(menos(b.cotovelo, b.ombro), giro));
      return { ombro, cot, mao: soma(cot, gira(menos(b.mao, b.cotovelo), giro + dobra)), giro, ang: giro + dobra };
    };
    // a manga: contorno e pano de pontas redondas, mais larga no ombro, com a arte só dentro dela
    const desenharManga = (b, m, arte, cor, sombreado, largo) => {
      const fino = t.fino ?? (armadura ? 1 : 0.84), G = largo * fino; // no pano, sem ombreira por cima, a manga é mais justa
      const tom = (f) => `rgb(${cor.map((v) => Math.round(v * f * (1 - sombreado))).join(',')})`;
      gomo(g, P(m.ombro), G, P(m.cot), 9 * fino, '#2e201e'); gomo(g, P(m.ombro), G, P(m.cot), 8 * fino, tom(0.9)); // sem traço na ponta do ombro
      const dir = Math.atan2(m.cot[1] - m.ombro[1], m.cot[0] - m.ombro[0]);
      g.save(); g.beginPath();
      g.arc(...P(m.ombro), G, dir + Math.PI / 2, dir - Math.PI / 2); g.arc(...P(m.cot), 8 * fino, dir - Math.PI / 2, dir + Math.PI / 2); g.closePath(); g.clip();
      por(arte, b.ombro, m.ombro, m.giro, armadura ? 1.2 : 1);
      g.restore();
    };
    // o antebraço com a mão, cortado no cotovelo
    const desenharMao = (b, m, frente, cor, sombreado) => {
      const tom = (f) => `rgb(${cor.map((v) => Math.round(v * f * (1 - sombreado))).join(',')})`;
      gomo(g, P(m.cot), 7, P(m.mao), 4.2, '#2e201e'); gomo(g, P(m.cot), 6, P(m.mao), 3, tom(0.7));
      const [cx, cy] = b.cotovelo;
      por(frente, b.cotovelo, m.cot, m.ang, 1, () => {
        g.beginPath(); g.rect(0, h + cy - 3, w, -cy + 3); g.moveTo(...P([cx + 8, cy])); g.arc(...P(b.cotovelo), 8, 0, 2 * Math.PI); g.clip();
      });
    };
    const quieto = escudo ? 0.3 : 1; // com escudo, o braço balança menos, e ele não descola do corpo
    const forte = maoEm(t, q.balanco, q.dobra, -q.torce), solto = maoEm(o, q.livre * quieto, q.dobraLivre * (escudo ? 0.8 : 1), q.torce * quieto);
    if (capa) desenharCapa(g, w, h, capa, noCorpo([-10, -136]), q.capa * q.quanto + 0.12, q.onda); // presa nos ombros, voa para trás
    // o pomo chega até a mão, com o cabo curto e grosso
    const junto = [11 * q.quanto, 7 * q.quanto], daEspada = (img, antes) => por(img, t.mao, forte.mao, q.arma, q.escala * comprida, antes);
    // a arma vai atrás de tudo, para não cobrir as pernas
    const A = t.arma, B = t.outra;
    const arma = () => {
      if (A.espada) daEspada(lamina, cabo([[-52 + junto[0], -98 + junto[1]], [-31, -84]]));
      else por(folhas[A.de], A.pega, forte.mao, q.arma, q.escala * comprida, cabo(A.cabo));
    };
    const naFrente = q.frente && !A.espada; // ao começar e parar, o martelo passa por cima da perna, e não por trás
    if (!naFrente) arma();
    // a segunda mão: o braço e o que ela segura
    const segunda = !escudo && r.nivel[B.de] ? -0.25 * q.quanto : 0; // com dois martelos, a mão de trás abre para a frente, ou some atrás das pernas
    const giroEspelho = q.inclina + (escudo ? -0.15 : 0) + segunda + q.livre * (escudo ? 0.12 : 1.1);
    const espelhado = () => por(inteiroEspelho, [-t.ombro[0], t.ombro[1]], solto.ombro, giroEspelho);
    if (B.de === 'apoio' && escudo) { // o escudo onde a pose o mostra, junto do corpo, com o braço por trás
      espelhado();
      const em = noCorpo(o.ombro);
      por(folhas.apoio, o.ombro, [em[0] - 9, em[1] + 2], q.inclina * 0.5 - 0.08 * q.livre);
    } else if (t.rigido) {
      const punho = soma(solto.ombro, gira([t.ombro[0] - t.mao[0], t.mao[1] - t.ombro[1]], giroEspelho)); // a mão do braço espelhado
      if (r.nivel[B.de]) por(folhas[B.de], B.pega, punho, q.outra, 1 - 0.1 * q.quanto, cabo(B.cabo));
      espelhado();
    } else {
      desenharManga(o, solto, bracoLivre, manga, 0.12, armadura ? 10 : 9); // a de trás é mais fina, para não sobrar atrás do ombro
      if (B.arco) por(folhas[B.de], B.pega, solto.mao, q.outra + 0.15 * solto.ang);
      else por(folhas[B.de], B.pega, solto.mao, q.outra, 1 - 0.1 * q.quanto, r.nivel[B.de] && cabo(B.cabo)); // de mão vazia, não há cabo
      desenharMao(o, solto, livre, manga, 0.12);
    }
    for (const nomeLado of ['longe', 'perto']) {
      const lado = lados[nomeLado], sinal = nomeLado === 'perto' ? 1 : -1;
      lado.sobe = q.desce;
      pernaTrote(g, w, h, a, t, lado, q.pes[nomeLado], sinal * q.pelve);
    }
    // a manga da arma entra por baixo do colete ou da ombreira: sem emenda no ombro
    desenharManga(t, forte, braco, pano, 0, armadura ? 12.5 : 11);
    if (costas) por(costas, pivo, noCorpo(pivo), q.inclina);
    // o pano da cintura, preso ao quadril: o tabardo vai com as pernas; as abas abrem e fecham, com atraso
    panos.forEach((pano, i) => {
      const dois = panos.length > 1, ancora = dois ? [i ? 24 : -44, -92] : [0, -94]; // as abas giram pela beira de fora, sem fazer degrau
      por(pano, ancora, noCorpo(ancora), q.inclina * 0.5 + q.quanto * (dois ? (i ? -0.02 - 0.2 * q.aba : 0.14 + 0.24 * q.aba) : 0.1 * q.aba));
    });
    por(tronco, pivo, noCorpo(pivo), q.inclina);
    if (ombreiras[1]) por(ombreiras[1], o.ombro, solto.ombro, q.inclina);
    // o pescoço: a base da cabeça vai presa ao tronco, por baixo, para o atraso dela não abrir um vão
    const base = () => { g.beginPath(); g.rect(0, h + t.pescoco[1] - 8, w, -t.pescoco[1] + 8); g.clip(); };
    por(cabeca, t.pescoco, noCorpo(t.pescoco), q.inclina, 1, base);
    por(cabeca, t.pescoco, noCorpo(t.pescoco, q.cabeca), q.inclina * 0.2); // a cabeça compensa e segue olhando para a frente
    if (t.barba) { // a barba segue com leve atraso
      por(cabeca, t.pescoco, noCorpo(t.pescoco, q.barba), q.inclina * 0.2 + 1.4 * (t.balanca ?? 0) * q.aba, 1, () => { g.beginPath(); g.ellipse(w / 2 + 8, h + t.barba + 16, 24, 22, 0, 0, 2 * Math.PI); g.clip(); }); // a ponta da barba, sem corte reto
    }
    if (naFrente) arma();
    if (A.espada) daEspada(pomo, () => g.translate(...junto));
    if (ombreiras[0]) por(ombreiras[0], t.ombro, forte.ombro, q.inclina);
    desenharMao(t, forte, antebraco, pano, 0);
    g.setTransform(1, 0, 0, 1, 0, 0);
    tex.refresh();
  };

  const correndo = (f) => {
    const vai = Math.cos(2 * Math.PI * (f - 0.03)), sobe = (x) => quadrilTrote(t, x) - t.quadril.perto[1];
    return {
      quanto: 1, pes: { perto: peTrote(t, f, t.chao.perto), longe: peTrote(t, (f + 0.5) % 1, t.chao.longe) },
      desce: sobe(f), cabeca: sobe(f - 1 / PASSOS), barba: sobe(f - 2 / PASSOS) * (t.barba ? 1.6 : 1), // a cabeça vai um quadro atrasada, a barba dois
      lado: (t.gingado ?? 0) * Math.sin(2 * Math.PI * f), aba: Math.sin(2 * Math.PI * f - 0.9), onda: (f - 0.12 + 1) % 1,
      inclina: t.inclina + (t.balanca ?? 0) * Math.sin(2 * Math.PI * f), torce: 5 * vai, pelve: vai,
      balanco: t.braco.gira + t.braco.vai * vai, dobra: t.braco.dobra, // o braço da arma balança mais para trás
      livre: t.livre.gira + t.livre.vai * vai, dobraLivre: t.livre.dobra, // o livre, com o cotovelo dobrado
      arma: t.arma.gira - 0.05 * vai, outra: t.outra.gira - 0.15 * vai, escala: 0.9,
      capa: 0.85 + 0.12 * Math.sin(4 * Math.PI * f - 1.8),
    };
  };
  for (let i = 0; i < PASSOS; i++) desenhar(nome(cls, i), correndo(i / PASSOS));
  // do parado ao trote: cada parte anda um quarto do caminho por quadro, e a arma passa de viés, sem furar o chão
  for (let k = 1; k <= VIRAS; k++) {
    const q = correndo((t.partida + k - 1) / PASSOS), v = k / (VIRAS + 1);
    for (const n of ['desce', 'cabeca', 'barba', 'inclina', 'torce', 'pelve', 'balanco', 'dobra', 'livre', 'dobraLivre', 'arma', 'outra', 'capa', 'quanto', 'lado', 'aba']) q[n] *= v;
    q.frente = true;
    q.escala = 1 - 0.1 * v - 0.28 * Math.sin(Math.PI * v);
    for (const n of ['perto', 'longe']) q.pes[n] = q.pes[n].map((x, j) => t.parado[n][j] + (x - t.parado[n][j]) * v);
    desenhar(vira(cls, k), q);
  }
  for (const c of lixo) c.width = c.height = 0;
  r.soltar();
}

// ---- o trote de quem usa manto: o pano é um só, deformado por linhas; as pernas só aparecem da barra para baixo ----

// Contorno escuro na beira do que foi completado, dentro das formas.
function contornar(c, formas) {
  const { width: w, height: h } = c, m = tela(w, h), mg = ctx(m);
  for (const forma of formas) { poligono(mg, forma, w, h); mg.fill(); }
  const dentro = mg.getImageData(0, 0, w, h).data, g = ctx(c), im = g.getImageData(0, 0, w, h), d = im.data, de = d.slice();
  for (let i = w; i < w * h - w; i++) if (dentro[i * 4 + 3] > 127 && de[i * 4 + 3] > 200 && [i - 1, i + 1, i - 2, i + 2].some((j) => de[j * 4 + 3] < 40)) d.set([34, 24, 22, 255], i * 4);
  g.putImageData(im, 0, 0);
  m.width = m.height = 0;
}

// A beira de trás do manto, por baixo da mão que saiu: o recorte deixava degraus e tocos, e ali o pano desce numa linha reta até a barra.
function retaNaBeira(manto, [[x0, y0], y1]) {
  const { width: w, height: h } = manto, meio = w >> 1, g = ctx(manto), im = g.getImageData(0, 0, w, h), d = im.data;
  const cheio = (x, y) => d[(y * w + x) * 4 + 3] > 128;
  const borda = (y) => { let x = meio - 70; while (x < meio && !cheio(x, y)) x++; return x; };
  const fim = borda(h + y1), ini = meio + x0;
  for (let y = h + y0; y < h + y1; y++) {
    const alvo = Math.round(ini + (fim - ini) * (y - h - y0) / (y1 - y0)), agora = borda(y);
    if (Math.abs(agora - alvo) > 14) continue;
    for (let x = meio - 70; x < alvo; x++) d[(y * w + x) * 4 + 3] = 0;
    const pano = d.slice((y * w + Math.max(agora, alvo) + 4) * 4, (y * w + Math.max(agora, alvo) + 4) * 4 + 4);
    for (let x = alvo; x < Math.max(agora, alvo) + 3; x++) d.set(x < alvo + 2 ? [34, 24, 22, 255] : pano, (y * w + x) * 4);
  }
  g.putImageData(im, 0, 0);
}

// O pano comprido atrás da mão (roupa 15), num tom só: as dobras sobem da própria capa, de baixo do trecho tapado.
function capaCaida(c, { forma, amostra, funde }) {
  const { width: w, height: h } = c, g = ctx(c), m = tela(w, h), mg = ctx(m);
  poligono(mg, forma, w, h); mg.fill();
  const dentro = mg.getImageData(0, 0, w, h).data, im = g.getImageData(0, 0, w, h), d = im.data, linha = h + amostra;
  m.width = m.height = 0;
  const tons = [];
  for (let y = linha - 8; y < linha + 8; y++) {
    for (let x = 0; x < w; x++) {
      const o = (y * w + x) * 4, soma_ = d[o] + d[o + 1] + d[o + 2];
      if (dentro[o + 3] > 127 || (x < w / 2 - 36 && x > w / 2 - 66)) if (d[o + 3] > 230 && soma_ > 110 && soma_ < 330) tons.push([d[o], d[o + 1], d[o + 2]]);
    }
  }
  if (!tons.length) return;
  tons.sort((a, b) => a[0] + a[1] + a[2] - b[0] - b[1] - b[2]);
  const base = tons[tons.length >> 1];
  for (let y = 0; y < h; y++) {
    const peso = preso((h + amostra - y) / (amostra - funde)); // perto da amostra, funde com o que já estava
    for (let x = 0; x < w; x++) {
      const o = (y * w + x) * 4;
      if (dentro[o + 3] <= 127) continue;
      const beira = x < 2 || dentro[o - 8 + 3] <= 127; // o contorno de fora
      const dobra = Math.sin((x + (y - linha) * 0.28) / 3.4); // as dobras descem abrindo para trás
      const cor = beira ? [34, 26, 40] : base.map((v) => v * (1 + 0.13 * Math.max(-1, Math.min(1, dobra * 1.8))));
      const p_ = d[o + 3] > 230 ? peso : 1;
      for (let n = 0; n < 3; n++) d[o + n] = d[o + n] * (1 - p_) + cor[n] * p_;
      d[o + 3] = 255;
    }
  }
  g.putImageData(im, 0, 0);
}

// Quanto o manto sai do lugar no quadro: os joelhos empurram a frente, a barra vai atrás e sobe do lado da perna de trás.
function deformarManto(px, para, t, q, [x0, y0, x1, y1]) {
  const { width: w, height: h, data: s } = px, largo = para.canvas.width, fora = para.createImageData(largo, h), d = fora.data;
  const alto = t.bainha - t.cintura;
  const sino = (v, largo) => Math.exp(-((v / largo) ** 2));
  // o que só depende da coluna ou da linha se conta uma vez: são 15 quadros por herói, e o jogo os monta ao abrir
  const deX = Math.max(-t.folga, x0 - 40), ateX = Math.min(w + t.folga, x1 + 40);
  const colunas = Array.from({ length: Math.max(0, ateX - deX) }, (_, i) => i + deX - w / 2);
  const barra = colunas.map((X) => q.ergue * sino(X - q.ergueEm, 24) + q.barraSobe * sino(X + 30, 30));
  const joelhosX = q.joelhos.map(([cx, forca]) => colunas.map((X) => forca * sino(X - cx, 32)));
  for (let y = Math.max(0, y0 - 20); y < Math.min(h, y1 + 20); y++) {
    const Y = y - h - q.desce, k = preso((Y - t.cintura) / alto), voo = q.voo * k ** 1.7, joelhoY = sino(Y + 50, 32);
    // acima da cintura, o tronco inclina
    const ang = -q.inclina * suave(preso((t.cintura + 10 - Y) / 20)), c = Math.cos(ang), se = Math.sin(ang), ry = Y - t.cintura;
    for (let x = deX; x < ateX; x++) {
      const X = x - w / 2, rx = X - t.eixo;
      let sx = t.eixo + rx * c - ry * se, sy = t.cintura + rx * se + ry * c;
      if (k > 0) {
        let joelhos = 0; // um deslocamento largo e pequeno, que leva as dobras junto
        for (let n = 0; n < joelhosX.length; n++) joelhos += joelhosX[n][x - deX] * joelhoY;
        sy += barra[x - deX] * k * k * k;
        sx -= joelhos - voo;
      }
      const C = t.cordoes;
      if (C && Y > C.y && Y < C.fim + 14) sx += q.cordao * (Y - C.y) * sino(X - C.x, C.largo) * preso((C.fim + 14 - Y) / 14);
      // cada mão leva a manga junto, num pano só com o tronco
      for (const [M, raio, mx, my, ang] of q.maos) {
        if (Math.abs(sx - M[0]) >= raio * 1.5 || Math.hypot(sx - M[0], sy - M[1]) >= raio * 1.5) continue;
        let ux = sx, uy = sy;
        for (let volta = 0; volta < 4; volta++) {
          const peso = suave(preso(1.5 - 1.5 * Math.hypot(ux - M[0], uy - M[1]) / raio)), co = Math.cos(peso * ang), se = Math.sin(peso * ang);
          const ax = sx - M[0] - peso * mx, ay = sy - M[1] - peso * my;
          ux = M[0] + ax * co + ay * se; uy = M[1] - ax * se + ay * co;
        }
        sx = ux; sy = uy;
      }
      const fx0 = sx + w / 2, fy0 = sy + h, ix = Math.floor(fx0), iy = Math.floor(fy0), fx = fx0 - ix, fy = fy0 - iy;
      if (ix < -1 || iy < -1 || ix >= w || iy >= h) continue;
      let r = 0, g = 0, b = 0, a = 0;
      for (let n = 0; n < 4; n++) {
        const cx = ix + (n & 1), cy = iy + (n >> 1);
        if (cx < 0 || cy < 0 || cx >= w || cy >= h) continue;
        const o = (cy * w + cx) * 4, peso = ((n & 1) ? fx : 1 - fx) * ((n >> 1) ? fy : 1 - fy) * s[o + 3];
        if (!peso) continue;
        r += s[o] * peso; g += s[o + 1] * peso; b += s[o + 2] * peso; a += peso;
      }
      if (a < 1) continue;
      const o = (y * largo + x + t.folga) * 4;
      d[o] = r / a; d[o + 1] = g / a; d[o + 2] = b / a; d[o + 3] = a;
    }
  }
  para.putImageData(fora, 0, 0);
}

// Onde está o pé de quem corre de manto: no chão, igual ao trote (sem escorregar); no ar, pela tabela, sem passar da linha da sola.
function peManto(t, q, chao, voo) {
  if (q < t.apoio) return peTrote(t, q, chao);
  const sai = peTrote(t, t.apoio - 1e-6, chao), pisa = peTrote(t, 0, chao);
  const [x, y, giro] = curva([[0, ...sai], ...voo, [1, ...pisa]], (q - t.apoio) / (1 - t.apoio));
  const g = Math.min(giro, t.giroMax ?? giro), sola = t.sola ?? chao; // o pé no ar passa rente à linha da frente, para se ver abaixo da barra
  return [x, Math.min(y, sola - Math.max(0, 22 * Math.sin(g) + 10 * Math.cos(g) - 10) - 8), giro];
}

// Onde a bota cobria o manto, a arte termina num degrau reto. O lado de baixo desce em rampa até o de cima, com o traço da beira.
function chanfrar(manto) {
  const { width: w, height: h } = manto, g = ctx(manto), im = g.getImageData(0, 0, w, h), d = im.data;
  const fundo = (x) => { for (let y = h - 1; y > h - 52; y--) if (d[(y * w + x) * 4 + 3] > 128) return y; return -1; };
  const b = [], de = Math.round(w / 2) - 22;
  for (let x = 0; x <= 44; x++) b.push(fundo(de + x));
  const novo_ = b.slice();
  for (let x = 0; x < 44; x++) {
    if (b[x] < 0 || b[x + 1] < 0 || Math.abs(b[x + 1] - b[x]) < 4) continue;
    const lado = b[x] > b[x + 1] ? -1 : 1, alto = Math.min(b[x], b[x + 1]);
    for (let k = 0, i = lado < 0 ? x : x + 1; i >= 0 && i <= 44 && novo_[i] > alto + k * 0.6; k++, i += lado) novo_[i] = Math.round(alto + k * 0.6);
  }
  novo_.forEach((y, i) => {
    if (y === b[i]) return;
    for (let k = y + 1; k <= b[i]; k++) d[(k * w + de + i) * 4 + 3] = 0;
    for (let k = y - 1; k <= y; k++) for (let c = 0; c < 3; c++) d[(k * w + de + i) * 4 + c] *= 0.45;
  });
  g.putImageData(im, 0, 0);
}

// Da perna só aparece o que está abaixo da barra: coluna a coluna sob o manto e, fora da largura dele, abaixo da ponta da barra daquele lado.
function cortarNaBarra(perna, manto, teto = 0) {
  const { width: w, height: h } = manto, d = ctx(manto).getImageData(0, 0, w, h).data, g = ctx(perna), fundo = new Int16Array(w).fill(-1);
  for (let x = 0; x < w; x++) for (let y = h - 1; y > h - 52; y--) if (d[(y * w + x) * 4 + 3] > 128) { fundo[x] = y; break; }
  const de = fundo.findIndex((y) => y >= 0), ate = w - 1 - [...fundo].reverse().findIndex((y) => y >= 0);
  if (de < 0) return;
  const ponta = (a, b) => Math.max(...fundo.slice(a, b));
  const atras = ponta(de, de + 12), frente = Math.min(ponta(ate - 11, ate + 1), h + teto);
  // de cada canto para fora, o corte desce em rampa até a ponta da barra: segue a curva do pano, sem degrau no cano da bota
  const canto = 6, linha = (x) => (x < de + canto ? Math.min(atras, fundo[de + canto] + (de + canto - x) * 0.6) : x > ate - canto ? Math.min(frente, fundo[ate - canto] + (x - ate + canto) * 0.6) + (teto && Math.max(0, x - ate - 6) * 0.45) : fundo[x]);
  const meio = fundo.filter((y) => y >= 0).sort(), piso = meio[meio.length >> 1] - 7; // nem onde o manto recorta para cima a perna passa daqui
  for (let x = 0; x < w; x++) g.clearRect(x, 0, 1, Math.max(piso, linha(x)) + 1);
  if (!teto) return;
  g.save(); g.globalCompositeOperation = 'source-atop'; g.fillStyle = 'rgba(12, 8, 6, 0.6)'; // sapato baixo: o que passa da frente do manto ganha o traço da boca
  for (let x = ate + 1; x < w; x++) g.fillRect(x, Math.round(Math.max(piso, linha(x))) + 1, 1, 2);
  g.restore();
}

// Casaco aberto na frente: o forro parava no alto das botas da folha; desce até a barra esticando o próprio desenho.
function descerForro(manto, [de, ate, fim]) {
  const { width: w, height: h } = manto, g = ctx(manto), d = g.getImageData(0, 0, w, h).data, meio = w >> 1;
  for (let x = meio + de; x <= meio + ate; x++) {
    let y = h + fim;
    while (y > h - 60 && d[(y * w + x) * 4 + 3] < 200) y--;
    if (y > h - 60 && y < h + fim) g.drawImage(manto, x, y - 7, 1, 6, x, y - 1, 1, h + fim - y + 1);
  }
}

// Dobra contínua em volta de uma junta: o pano do lado do braço fica, o do antebraço gira `ang`, e o do meio vai aos poucos, sem
// quina nem emenda. Devolve de onde vem o ponto (x, y).
function desdobrar([cx, cy], cima, frente, ang, folga = 0.45) {
  const volta = (a) => ((a % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI);
  const de = Math.atan2(cima[1] - cy, cima[0] - cx), ate = volta(Math.atan2(frente[1] - cy, frente[0] - cx) - de);
  // [ângulo na arte, a partir do braço; ângulo no quadro]
  const nos = [[-folga, -folga], [folga, folga], [ate - folga, ate - folga + ang], [ate + folga, ate + folga + ang], [2 * Math.PI - folga, 2 * Math.PI - folga]];
  return (x, y) => {
    const r = Math.hypot(x - cx, y - cy);
    let a = volta(Math.atan2(y - cy, x - cx) - de);
    if (a > 2 * Math.PI - folga) a -= 2 * Math.PI;
    let i = 0;
    while (i < nos.length - 2 && a > nos[i + 1][1]) i++;
    const [o0, d0] = nos[i], [o1, d1] = nos[i + 1], o = de + o0 + (o1 - o0) * (a - d0) / (d1 - d0);
    return [cx + r * Math.cos(o), cy + r * Math.sin(o)];
  };
}

// Uma arte, uma transformação só: cada ponto do quadro busca de onde vem no braço da folha (ombro que curva aos poucos, cotovelo que dobra).
function bracoSolto(arte, para, L, q, ombro, folga) {
  const { width: w, height: h } = arte;
  const gira_ = (x, y, [cx, cy], a) => { const c = Math.cos(a), n = Math.sin(a), rx = x - cx, ry = y - cy; return [cx + rx * c - ry * n, cy + rx * n + ry * c]; };
  const ox = folga + w / 2 + ombro[0], oy = h + ombro[1]; // o ombro no quadro: o braço não passa de 90 px dele
  const cotovelo = desdobrar(L.cotovelo, L.ombro, L.mao, q.dobraLivre);
  amostrar(arte, para, (x, y) => {
    const [px, py] = gira_(x - folga - w / 2 - ombro[0] + L.ombro[0], y - h - ombro[1] + L.ombro[1], L.ombro, -q.inclina);
    if (Math.hypot(px - L.ombro[0], py - L.ombro[1]) > 90) return null;
    const [cx, cy] = gira_(px, py, L.ombro, -q.livre * suave(preso((Math.hypot(px - L.ombro[0], py - L.ombro[1]) - 5) / 30)));
    const [sx, sy] = cotovelo(cx, cy);
    return [sx + w / 2, sy + h];
  }, [ox - 92, oy - 92, ox + 93, oy + 93]);
}

// Preenche `para` buscando em `arte`, ponto a ponto: `de(x, y)` diz de onde vem o meio do ponto (x, y), ou nada.
// `area` [x0, y0, x1, y1] é onde a arte pode cair: fora dela nem se pergunta.
function amostrar(arte, para, de, area) {
  const { width: w, height: h, data: s } = arte, largo = para.canvas.width, fora = para.createImageData(largo, h), d = fora.data;
  const [x0, y0, x1, y1] = area.map(Math.floor);
  for (let y = Math.max(0, y0); y < Math.min(h, y1); y++) {
    for (let x = Math.max(0, x0); x < Math.min(largo, x1); x++) {
      const p = de(x + 0.5, y + 0.5);
      if (!p) continue;
      const fx0 = p[0] - 0.5, fy0 = p[1] - 0.5, ix = Math.floor(fx0), iy = Math.floor(fy0), fx = fx0 - ix, fy = fy0 - iy;
      if (ix < -1 || iy < -1 || ix >= w || iy >= h) continue;
      let r = 0, g = 0, b = 0, a = 0;
      for (let n = 0; n < 4; n++) {
        const cx = ix + (n & 1), cy = iy + (n >> 1);
        if (cx < 0 || cy < 0 || cx >= w || cy >= h) continue;
        const o = (cy * w + cx) * 4, peso = ((n & 1) ? fx : 1 - fx) * ((n >> 1) ? fy : 1 - fy) * s[o + 3];
        if (!peso) continue;
        r += s[o] * peso; g += s[o + 1] * peso; b += s[o + 2] * peso; a += peso;
      }
      if (a < 1) continue;
      const o = (y * largo + x) * 4;
      d[o] = r / a; d[o + 1] = g / a; d[o + 2] = b / a; d[o + 3] = a;
    }
  }
  para.putImageData(fora, 0, 0);
}

// O livro vem furado onde a mão o segura na pose; com a mão girada, o furo aparece. Tapa com a cor do próprio livro e diz se tapou.
function taparFuro(c) {
  const { width: w, height: h } = c, g = ctx(c), im = g.getImageData(0, 0, w, h), d = im.data, fora = new Uint8Array(w * h), fila = [];
  const vaza = (i) => { if (i >= 0 && i < w * h && !fora[i] && d[i * 4 + 3] < 128) { fora[i] = 1; fila.push(i); } };
  for (let x = 0; x < w; x++) { vaza(x); vaza((h - 1) * w + x); }
  for (let y = 0; y < h; y++) { vaza(y * w); vaza(y * w + w - 1); }
  for (let n = 0; n < fila.length; n++) for (const j of [fila[n] - 1, fila[n] + 1, fila[n] - w, fila[n] + w]) vaza(j);
  const furo = [];
  for (let i = 0; i < w * h; i++) if (!fora[i] && d[i * 4 + 3] < 128) furo.push(i);
  if (furo.length < 120) return false; // só o livro tem um furo desse tamanho
  const de = d.slice(), buraco = new Set(furo);
  for (const i of furo) {
    let soma_ = [0, 0, 0], peso = 0;
    for (const passo of [-1, 1, -w, w]) {
      let j = i, n = 0;
      do { j += passo; n++; } while (buraco.has(j) && n < 60);
      j += passo * 2; // passa da beira escura do furo
      if (de[j * 4 + 3] < 250) continue;
      for (let c_ = 0; c_ < 3; c_++) soma_[c_] += de[j * 4 + c_] / n;
      peso += 1 / n;
    }
    if (!peso) continue;
    for (let c_ = 0; c_ < 3; c_++) d[i * 4 + c_] = soma_[c_] / peso;
    d[i * 4 + 3] = 255;
  }
  g.putImageData(im, 0, 0);
  return true;
}

// A canela escura e a bota, que o manto cobre até a barra. A bota gira inteira, em volta do tornozelo, com o volume do parado.
function pernaManto(g, w, h, a, t, lado, [px, ay, giro]) {
  const [hx, hy] = t.quadril[lado.nome], quadril = [hx, hy + lado.sobe], pe = [hx + px, ay], solto = joelho(quadril, pe, t.coxa, t.canela);
  const inclina = Math.max(-0.87, Math.min(0.87, Math.atan2(solto[0] - pe[0], pe[1] - solto[1])));
  const k = [pe[0] + t.canela * Math.sin(inclina), pe[1] - t.canela * Math.cos(inclina)];
  const P = ([x, y]) => [w / 2 + x, h + y], f = 1 - lado.sombra;
  const tom = (cor, m) => `rgb(${cor.map((v) => Math.round(v * m * f)).join(',')})`;
  if (t.toco) { // bota alta sob saia justa na frente: a canela é só um toco por dentro dela, senão o joelho sobra para fora do pano
    const topo = [pe[0] + t.toco * Math.sin(inclina), pe[1] - t.toco * Math.cos(inclina)];
    gomo(g, P(topo), 5.5, P(pe), 6, '#140e0c'); gomo(g, P(topo), 4, P(pe), 4.5, tom([72, 54, 44], 1));
  } else {
    gomo(g, P(quadril), 10, P(k), 8.5, '#140e0c'); gomo(g, P(k), 8.5, P(pe), 7.5, '#140e0c');
    gomo(g, P(quadril), 8, P(k), 6.5, tom([62, 46, 38], 1)); gomo(g, P(k), 6.5, P(pe), 5.5, tom([72, 54, 44], 1));
  }
  g.save(); g.translate(...P(pe)); g.rotate(Math.min(giro, t.giroMax ?? giro)); g.translate(...P(a.tornozelo).map((v) => -v)); g.drawImage(lado.bota, 0, 0); g.restore();
}

// A boca do cano arredondada: o cano alto e aberto da folha sobraria ao lado do manto num corte reto ou em bico.
function abocar(bota, alto) {
  const { width: w, height: h } = bota, g = ctx(bota), im = g.getImageData(0, 0, w, h), d = im.data;
  const linha = h + alto;
  let soma_ = 0, n = 0;
  for (let x = 0; x < w; x++) if (d[((linha + 5) * w + x) * 4 + 3] > 128) { soma_ += x; n++; }
  if (!n) return;
  const meio = soma_ / n;
  for (let x = 0; x < w; x++) {
    const corte = Math.round(linha + Math.min(7, ((x - meio) / 8) ** 2 * 4));
    for (let y = 0; y < corte; y++) d[(y * w + x) * 4 + 3] = 0;
    for (let y = corte; y < corte + 2; y++) for (let c = 0; c < 3; c++) d[(y * w + x) * 4 + c] *= 0.5; // o traço da beira
  }
  g.putImageData(im, 0, 0);
}

// Sapato baixo: sozinho, fora da barra, girado vira uma lâmina. O tornozelo sobe esticando o próprio desenho e dá o volume do parado.
function erguerCano(bota, [de, ate, alto]) {
  const { width: w, height: h } = bota, g = ctx(bota), d = g.getImageData(0, 0, w, h).data, meio = w >> 1;
  for (let x = meio + de; x <= meio + ate; x++) {
    let y = h + alto;
    while (y < h && d[(y * w + x) * 4 + 3] < 200) y++;
    if (y < h - 12 && y > h + alto) g.drawImage(bota, x, y + 2, 1, 4, x, h + alto, 1, y + 3 - (h + alto));
  }
}

function fazerManto(textures, cls, r, rig) {
  const t = rig.trote, { w, h } = r, lixo = [];
  const novo = (c) => { lixo.push(c); return c; };
  const torso = r.em('corpo'), cabeca = r.em('cabeca'), botas = r.em('botas'), apoio = r.em('apoio'), punho = r.em('alto'), T = t.topo;
  for (const [x0, y0, x1, y1] of t.apara ?? []) ctx(botas).clearRect(w / 2 + x0, h + y0, x1 - x0, y1 - y0);
  // a bota da direita da pose, que já está de perfil; a de trás vai na sombra
  const bota = novo(metade(botas, -12, false));
  catar(bota);
  if (t.cano) erguerCano(bota, t.cano);
  if (t.boca) abocar(bota, t.boca);
  const bp = ctx(bota).getImageData(0, 0, w, h), [, , , fim] = caixa(bp, 0);
  let soma_ = 0, n = 0;
  for (let x = 0; x < w; x++) if (bp.data[((fim - 14) * w + x) * 4 + 3] > 128) { soma_ += x; n++; }
  const a = { tornozelo: [n ? soma_ / n - w / 2 - 3 : 8, fim - h - 10], couro: corDoMeio(bp.data) ?? [80, 56, 40] };
  const botaLonge = novo(tela(w, h));
  ctx(botaLonge).drawImage(bota, 0, 0); escurecer(botaLonge, 0.5);
  const lados = { perto: { nome: 'perto', bota, sombra: 0 }, longe: { nome: 'longe', bota: botaLonge, sombra: 0.5 } };
  const L = t.livre, A = t.arma;
  let manto, bracoL = null, comFuro = false;
  if (L) { // o manto sem o braço livre, completado onde ele o tapava
    bracoL = novo(recorte(torso, L.justa));
    catar(bracoL, h, false, 120);
    manto = novo(recorte(torso, L.forma, true));
    comFuro = taparFuro(apoio);
    const [cx0, cy0, cx1, cy1] = t.caido.olha, caido = ctx(manto).getImageData(w / 2 + cx0, h + cy0, cx1 - cx0, cy1 - cy0).data;
    const comCapa = caido.filter((v, i) => i % 4 === 3 && v > 200).length > 80;
    for (const forma of t.axila) sombrear(manto, forma, 0.8);
    contornar(manto, t.axila);
    chanfrar(manto);
    ctx(manto).drawImage(novo(recorte(torso, t.ombros)), 0, 0); // o alto dos ombros fica no manto: o braço que gira não abre fresta ali
    if (comCapa) capaCaida(manto, t.caido);
    else retaNaBeira(manto, L.beira);
  } else { // a roupa inteira, com as mãos
    manto = novo(tela(w, h));
    ctx(manto).drawImage(torso, 0, 0);
    ctx(manto).drawImage(r.em('maos'), 0, 0);
  }
  catar(manto, h - 40, false, 120);
  if (t.forro) descerForro(manto, t.forro);
  // a mão que segura o cajado inclinado é uma peça só com ele: sai do manto e gira junto com o cabo, fechada
  let punhoFechado = null;
  if (A.mao) {
    const contorno_ = (g, desde) => { g.beginPath(); A.mao.forEach(([x, y], i) => g[i ? 'lineTo' : 'moveTo'](w / 2 + A.pega[0] + Math.max(x, desde), h + A.pega[1] + y)); g.closePath(); };
    punhoFechado = novo(tela(w, h));
    const gp = ctx(punhoFechado), gm = ctx(manto);
    gp.save(); contorno_(gp, -9); gp.clip(); gp.drawImage(manto, 0, 0); gp.restore();
    // do pano sai um pouco menos do que a peça leva: o punho fica emendado, sem fresta
    gm.save(); gm.globalCompositeOperation = 'destination-out'; contorno_(gm, -1); gm.fill(); gm.restore();
  }
  const pxManto = ctx(manto).getImageData(0, 0, w, h), pano = novo(tela(w + 2 * t.folga, h));
  // o cajado comprido corre pela mão para cima, para o pé dele não arrastar no chão
  const pd = ctx(punho).getImageData(0, 0, w, h + T).data;
  let fimCajado = 0;
  for (let i = 3; i < pd.length; i += 4) if (pd[i] > 120) fimCajado = (i >> 2) / w | 0;
  const suba = Math.max(0, fimCajado - T - h - A.chao);
  // o trecho que a mão tapava na pose é completado com o pedaço de cabo logo abaixo dela
  const [mx, my] = [w / 2 + A.pega[0], h + T + A.pega[1]], hg = ctx(punho), cabo = novo(tela(w, h + T));
  const [alto, ...menos_] = A.tapado ?? [15, 8];
  // só a linha do cabo, no que se copia e onde se cola: a folha deixa lascas da mão em volta dele
  const faixa = (g, meia) => {
    g.beginPath();
    if (A.cabo) {
      const [meio, larg] = A.cabo, cx = mx + meio, inc = meia * 0.11;
      g.moveTo(cx + inc - larg, my - meia); g.lineTo(cx + inc + larg, my - meia);
      g.lineTo(cx - inc + larg, my + meia); g.lineTo(cx - inc - larg, my + meia);
    } else g.rect(0, 0, w, h + T);
    g.clip();
  };
  faixa(ctx(cabo), 60); ctx(cabo).drawImage(punho, 0, 0);
  hg.save(); hg.globalCompositeOperation = 'destination-over';
  if (A.cabo) faixa(hg, alto - 4);
  else { hg.beginPath(); hg.rect(mx - 16, my - alto + 4, 32, 2 * alto - 8); hg.clip(); }
  for (const sobe of [alto, ...menos_]) hg.drawImage(cabo, sobe * 0.09, -sobe);
  hg.restore();
  const haste = novo(tela(w + 2 * t.folga, h)), pernas = novo(tela(w + 2 * t.folga, h)), solto = novo(tela(w + 2 * t.folga, h));
  const pxBraco = bracoL && ctx(bracoL).getImageData(0, 0, w, h), pxCabeca = ctx(cabeca).getImageData(0, 0, w, h);
  const caixaManto = caixa(pxManto, 0), caixaCabeca = caixa(pxCabeca, 0);
  const desenhar = (chave, q) => {
    const tex = textures.get(chave), g = tex.getContext();
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, tex.width, h);
    g.setTransform(1, 0, 0, 1, t.folga, 0);
    const pivo = [t.eixo, t.cintura];
    const P = ([x, y]) => [w / 2 + x, h + y];
    const noCorpo = (p, desce = q.desce) => soma(soma(pivo, [0, desce]), gira(menos(p, pivo), q.inclina));
    q.maos = [[A.pega, A.raio, q.maoX, q.maoY, q.maoGiro]];
    if (t.mao) q.maos.push([t.mao.em, t.mao.raio, q.outraX, q.outraY, 0]);
    deformarManto(pxManto, ctx(pano), t, q, caixaManto);
    const mao = noCorpo([A.pega[0] + q.maoX, A.pega[1] + q.maoY]);
    // o cajado, seguro pelo meio: abaixo do cinto, só aparece à direita da beira da frente do manto
    const hc = ctx(haste);
    hc.setTransform(1, 0, 0, 1, 0, 0); hc.clearRect(0, 0, haste.width, h);
    hc.translate(t.folga + w / 2 + mao[0], h + mao[1]); hc.rotate(q.cajado); hc.translate(-(w / 2 + A.pega[0]), -(h + A.pega[1])); hc.translate(0, -q.suba);
    hc.drawImage(punho, 0, -T);
    const pd2 = ctx(pano).getImageData(0, 0, haste.width, h).data;
    hc.setTransform(1, 0, 0, 1, 0, 0);
    for (let y = Math.round(h + t.cintura + 12 + q.desce), beira = 0; y < h; y++) {
      let x = haste.width - 1;
      while (x >= 0 && pd2[(y * haste.width + x) * 4 + 3] < 128) x--;
      if (x >= 0 && y < h + t.bainha + q.desce) beira = x; // abaixo da barra, vale a última beira
      hc.clearRect(0, y, q.rente !== false && y >= h + t.bainha + q.desce ? haste.width : beira + 1, 1);
    }
    g.drawImage(haste, -t.folga, 0);
    const pg = ctx(pernas);
    pg.setTransform(1, 0, 0, 1, 0, 0); pg.clearRect(0, 0, pernas.width, h); pg.setTransform(1, 0, 0, 1, t.folga, 0);
    for (const nome of ['longe', 'perto']) {
      lados[nome].sobe = q.desce;
      pernaManto(pg, w, h, a, t, lados[nome], q.pes[nome]);
    }
    pg.setTransform(1, 0, 0, 1, 0, 0);
    cortarNaBarra(pernas, pano, t.teto);
    g.drawImage(pernas, -t.folga, 0);
    g.drawImage(pano, -t.folga, 0);
    if (punhoFechado) { g.save(); g.translate(...P(mao)); g.rotate(q.cajado); g.translate(...P(A.pega).map((v) => -v)); g.drawImage(punhoFechado, 0, 0); g.restore(); }
    if (L) {
      const ombroL = noCorpo(L.ombro);
      bracoSolto(pxBraco, ctx(solto), L, q, ombroL, t.folga);
      const maoArte = soma(L.cotovelo, gira(menos(L.mao, L.cotovelo), q.dobraLivre));
      const maoL = soma(ombroL, gira(menos(maoArte, L.ombro), q.livre + q.inclina));
      // o que a mão livre segura vai com ela: o livro por baixo dos dedos; o orbe e o escudo, na frente
      const segura = () => { g.save(); g.translate(...P(maoL)); g.rotate(q.inclina * 0.5 + 0.15 * q.livre); g.translate(...P(L.mao).map((v) => -v)); g.drawImage(apoio, 0, 0); g.restore(); };
      if (comFuro) segura();
      g.drawImage(solto, -t.folga, 0);
      if (!comFuro) segura();
    }
    // a cabeça e a gola são uma peça só: a gola vai presa ao tronco, o rosto compensa metade da inclinação, e entre os dois a passagem é lisa
    const [nx, ny] = t.nuca, presa = noCorpo(t.nuca), erguida = noCorpo(t.nuca, q.cabeca), [de, ate] = t.gola;
    const volta = (em, ang) => { const c = Math.cos(-ang), s = Math.sin(-ang); return (X, Y) => { const x = X - em[0], y = Y - em[1]; return [nx + (x * c - y * s), ny + (x * s + y * c)]; }; };
    const noTronco = volta(presa, q.inclina), noRosto = volta(erguida, q.inclina * t.pano.cabeca);
    const [ax, ay, bx, by] = caixaCabeca, dx = t.folga + presa[0] - nx, dy = presa[1] - ny, sobra = 40; // a folga cobre o giro e a subida da cabeça
    amostrar(pxCabeca, ctx(solto), (x, y) => {
      const X = x - t.folga - w / 2, Y = y - h, baixo = noTronco(X, Y), cima = noRosto(X, Y);
      let k = suave(preso((de - cima[1]) / (de - ate)));
      for (let n = 0; n < 2; n++) k = suave(preso((de - baixo[1] - (cima[1] - baixo[1]) * k) / (de - ate)));
      return [w / 2 + baixo[0] + (cima[0] - baixo[0]) * k, h + baixo[1] + (cima[1] - baixo[1]) * k];
    }, [ax + dx - sobra, ay + dy - sobra, bx + dx + sobra, by + dy + sobra]);
    g.drawImage(solto, -t.folga, 0);
    g.setTransform(1, 0, 0, 1, 0, 0);
    tex.refresh();
  };

  const correndo = (f) => {
    const vai = Math.cos(2 * Math.PI * (f - 0.03)), sobe = (x) => quadrilTrote(t, x) - t.quadril.perto[1];
    const pes = { perto: peManto(t, f, t.chao.perto, t.voo.perto), longe: peManto(t, (f + 0.5) % 1, t.chao.longe, t.voo.longe) };
    // o joelho que passa à frente do quadril empurra o pano
    const joelhos = ['perto', 'longe'].map((n) => {
      const [hx, hy] = t.quadril[n], [px, ay] = pes[n], k = joelho([hx, hy + sobe(f)], [hx + px, ay], t.coxa, t.canela);
      return [k[0] + 10, t.pano.joelho * preso((k[0] - hx - 3) / (t.coxa * 0.7))];
    });
    // a barra responde um quarto de ciclo depois: sobe onde está o pé que foi para trás
    const antes = [peManto(t, (f + 0.92) % 1, t.chao.perto, t.voo.perto), peManto(t, (f + 0.42) % 1, t.chao.longe, t.voo.longe)];
    const atras = antes.map(([px, ay], i) => preso(-px / 34) * (0.55 + 0.45 * preso((-ay - 18) / 22)));
    const qual = atras[0] > atras[1] ? 0 : 1, onda = Math.cos(4 * Math.PI * (f - 0.25)); // um quarto de ciclo depois do passo
    return {
      pes, joelhos, desce: sobe(f) + t.folgaTopo, cabeca: sobe(f - 1 / PASSOS) + t.folgaTopo, inclina: t.inclina,
      ergue: t.pano.ergue * atras[qual], ergueEm: [-30, -14][qual], barraSobe: t.pano.barra[0] + t.pano.barra[1] * onda, voo: t.pano.voo[0] + t.pano.voo[1] * onda,
      cordao: (t.cordoes?.giro ?? 0) * Math.sin(4 * Math.PI * f - 1.9),
      livre: L ? L.gira + L.vai * vai : 0, dobraLivre: L ? L.dobra - 0.15 * vai : 0,
      outraX: t.mao ? t.mao.leva[0] + t.mao.vai * vai : 0, outraY: t.mao ? t.mao.leva[1] : 0, // a mão livre de quem não solta o braço
      maoX: A.leva[0] - A.vai[0] * vai, maoY: A.leva[1] + A.vai[1] * vai, maoGiro: A.giro, cajado: A.inclina + 0.05 * vai, suba,
    };
  };
  for (let i = 0; i < PASSOS; i++) desenhar(nome(cls, i), correndo(i / PASSOS));
  for (let k = 1; k <= VIRAS; k++) {
    const q = correndo((t.partida + k - 1) / PASSOS), v = k / (VIRAS + 1);
    for (const n of ['desce', 'cabeca', 'inclina', 'ergue', 'barraSobe', 'voo', 'livre', 'dobraLivre', 'maoX', 'maoY', 'maoGiro', 'outraX', 'outraY', 'cajado', 'suba', 'cordao']) q[n] *= v;
    q.rente = v > 0.4; // quase parado, o pé do cajado ainda vai até o chão
    q.joelhos = q.joelhos.map(([x, f]) => [x, f * v]);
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
  const barra = rig.trote?.barra;
  if (barra) {
    const g = ctx(torso);
    g.save(); g.beginPath(); g.rect(0, Y(-92), w, h); contorno(g, barra, w, h); g.clip('evenodd'); g.clearRect(X(-38), Y(-92), w, h); g.restore();
    inteirar(torso, barra, { come: 3, descendo: true });
    g.save(); g.globalCompositeOperation = 'source-atop'; g.strokeStyle = 'rgb(34, 24, 22)'; g.lineWidth = 3;
    g.beginPath(); for (const [x, y] of barra.slice(1)) g.lineTo(X(x), Y(y)); g.stroke(); g.restore();
  } else if (rig.vao) sombrear(torso, rig.vao, rig.vaoSombra);
  for (const [x0, y0, x1, y1] of rig.apara ?? []) ctx(pernas).clearRect(X(x0), Y(y0), x1 - x0, y1 - y0);
  if (rig.virilha) { const [x0, y0, x1, y1] = rig.virilha; ctx(pernas).clearRect(X(x0), Y(y0), x1 - x0, y1 - y0); } // fiapos entre as pernas
  catar(torso, rig.barra ? h - 30 : h);
  if (rig.trote) { (rig.trote.manto ? fazerManto : fazerTrote)(textures, cls, r, rig, capa); return; }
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
  for (const c of [corpo, tmp, braco, livre, costas, maoDeFora, maoDaArma, pendurado]) if (c) c.width = c.height = 0;
  r.soltar();
}

// Liga o quadro à distância: enquanto a animação de andar está no sprite, quem manda no quadro é o caminho feito.
export function andarPorDistancia(scene, spr, cls) {
  const chave = `${cls}-walk`, rig = RIG[cls], partida = (rig.trote ?? rig).partida;
  let andando = false, ux = 0, uy = 0, d = 0, d0 = 0, assenta = null, cortar = null;
  // Golpe, queda ou outra pose param a animação: o desfazer do trote sai da frente. Se ninguém trocou o desenho, fica o parado.
  const largar = () => {
    assenta?.remove();
    if (cortar) spr.off('animationstop', cortar);
    cortar = null;
  };
  const parado = () => { const q = spr.anims.currentFrame; if (q && spr.texture.key.startsWith(`${cls}-passo-`)) spr.setTexture(q.textureKey, q.textureFrame); };
  const passo = () => {
    if (!spr.active) return;
    const anim = spr.anims.currentAnim;
    if (anim?.key !== chave) {
      if (!andando) return;
      andando = false;
      if (anim?.key !== `${cls}-idle`) return;
      if (!spr.anims.isPlaying) { parado(); return; } // pararam a animação logo depois do andar: é o golpe ou a queda
      // ao parar, junta os pés por um instante antes de voltar a respirar
      spr.anims.pause();
      const voltar = () => {
        spr.anims.resume();
        if (rig.trote) spr.anims.setCurrentFrame(spr.anims.currentFrame); // sem esperar o próximo quadro do parado, que demora
      };
      let posto = null; // o quadro que este desfazer pôs: com outro no lugar, alguém já mandou no desenho
      cortar = () => { largar(); parado(); };
      spr.on('animationstop', cortar);
      const meu = () => spr.active && spr.anims.currentAnim === anim && spr.texture.key === posto;
      const por = (key, ms, depois) => { spr.setTexture(posto = key); assenta = scene.time.delayedCall(ms, () => { if (meu()) depois(); else largar(); }); };
      const fim = () => { largar(); voltar(); };
      // quem trota desfaz o trote em quadros de 50 ms; os outros ficam 70 ms na passagem
      const descer = (k) => (k ? por(vira(cls, k), 50, () => descer(k - 1)) : fim());
      if (rig.trote) descer(Math.min(VIRAS, Math.round((d - d0) * PASSOS) + 1));
      else por(nome(cls, partida), 70, fim);
      return;
    }
    if (!andando) {
      andando = true;
      largar();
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
