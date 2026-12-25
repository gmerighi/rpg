// As cidades por onde se anda (cenas/cidade.js) e as lojas delas (cenas/loja.js).
// Pontos medidos na arte em 1280x720; o mundo é essa arte vezes `escala`. `alt`: altura do adulto na tela, em px.
// `chao`: onde se anda; `buracos`: o que há no meio dele. `forja.brasa`: com quantas brasas a forja acende.
export const CIDADES = {
  vila: {
    arte: 'vila', alt: 96,
    escala: 1.5,
    chao: [[50, 376], [82, 380], [84, 381], [150, 382], [170, 357], [212, 342], [245, 346], [270, 340], [400, 334], [458, 312], [488, 314], [555, 300], [562, 284],
      [606, 282], [668, 282], [740, 284], [790, 316], [840, 290], [855, 275], [935, 275], [940, 305], [952, 325], [955, 358], [972, 374], [1012, 386],
      [1040, 404], [1072, 414], [1072, 545], [1054, 575], [1054, 605], [1090, 638], [1150, 670], [1190, 715], [1060, 715], [1015, 668], [1005, 630], [965, 644], [905, 678],
      [892, 640], [888, 600], [862, 562], [820, 540], [768, 488], [722, 540], [700, 585], [690, 622], [662, 620], [646, 545], [615, 503], [590, 478],
      [518, 525], [470, 562], [455, 598], [420, 592], [350, 584], [292, 590], [262, 578], [272, 540], [272, 505], [250, 480], [244, 462], [276, 448],
      [298, 428], [332, 450], [405, 456], [412, 440], [406, 362], [310, 362], [296, 354], [240, 372], [150, 392], [60, 390]],
    buracos: [
      [[590, 385], [600, 345], [648, 328], [694, 350], [702, 420], [672, 440], [620, 440], [590, 418]], // poço
      [[402, 324], [462, 322], [468, 342], [440, 358], [404, 350]], [[488, 280], [548, 278], [550, 310], [490, 312]], // bancos da taverna
      [[842, 292], [878, 292], [880, 338], [842, 336]], [[892, 322], [948, 320], [950, 356], [894, 358]], // bigorna e canos
      [[295, 488], [374, 446], [424, 476], [424, 552], [346, 562], [295, 540]], // banca de potes
      [[874, 505], [878, 448], [918, 383], [1000, 392], [1060, 470], [1052, 530], [978, 556], [920, 522]], // casa
      [[82, 312], [146, 312], [146, 376], [82, 376]], // mesa da tenda
    ],
    inicio: [915, 535], // perto do portão
    moradores: {
      maga: [225, 350], taverneira: [470, 318], anciao: [650, 300], aprendiz: [912, 305],
      mercadora: [300, 448], guarda: [1042, 622], campones: [965, 378], menina: [1065, 430],
    },
    forja: { brasa: 1, em: [1350, 330], apagada: 'vila-forja-apagada' }, // `em`: canto do recorte que cobre a arte, já no tamanho do mundo
    // os bichos do cercado, recortados da arte por ferramentas/recortar_bichos.py: [desenho, pés x, pés y, para que lado olha (1: direita)]
    bichos: {
      cercado: [[1111, 479], [1145, 460], [1175, 445], [1215, 452], [1225, 471], [1267, 485], [1265, 495], [1215, 523], [1167, 498], [1125, 481]],
      lista: [['ovelha-1', 1161, 489, 1], ['galinha-1', 1198, 465, -1], ['galinha-2', 1218, 485, -1], ['galinha-3', 1193, 507, 1], ['ovelha-2', 1238, 506, -1]],
    },
  },
  // Vista de cima e maior que a tela. Até a segunda brasa é noite, a forja está fria e os mortos andam pela praça.
  ruinas: {
    arte: 'cidade-ruinas', alt: 74, escala: 2.1,
    chao: [[600, 12], [668, 12], [672, 60], [700, 68], [735, 112], [800, 116], [1000, 95], [1035, 132], [1070, 162], [1112, 218], [1138, 240], [1136, 296], [1150, 395],
      [1160, 430], [1100, 440], [1078, 460], [1076, 505], [1085, 548], [1055, 575], [1035, 597], [1000, 632], [955, 626], [935, 602], [900, 625], [862, 612], [846, 592],
      [712, 592], [712, 550], [570, 550], [566, 592], [440, 592], [410, 575], [355, 578], [345, 600], [318, 598], [285, 612], [245, 605], [215, 598], [175, 590],
      [152, 562], [146, 520], [134, 470], [165, 455], [165, 385], [130, 374], [12, 374], [12, 338], [60, 324], [152, 330], [156, 250], [168, 240], [170, 168], [200, 145],
      [240, 125], [283, 92], [330, 88], [400, 85], [470, 80], [500, 88], [560, 90], [600, 60]],
    buracos: [
      [[186, 163], [290, 163], [290, 200], [276, 200], [276, 252], [228, 252], [228, 282], [280, 282], [280, 316], [186, 316]], // cemitério: muro, lápides e covas
      [[313, 282], [316, 222], [386, 248], [386, 316], [313, 316]],
      [[283, 88], [350, 84], [378, 118], [395, 86], [420, 86], [436, 42], [458, 86], [480, 78], [545, 74], [548, 100], [610, 165], [602, 178], [540, 148], [505, 140], [505, 170],
        [545, 198], [545, 215], [528, 240], [470, 272], [428, 285], [396, 286], [386, 250], [316, 222], [330, 200], [330, 180], [300, 200], [283, 198]], // capela e arcos
      [[164, 272], [186, 272], [186, 338], [164, 338]], [[680, 142], [706, 142], [706, 202], [680, 202]], // lampiões
      [[597, 350], [612, 338], [628, 312], [652, 312], [668, 338], [684, 350], [684, 370], [665, 390], [640, 396], [612, 388], [597, 370]], // fonte
      ...[[542, 305], [596, 278], [684, 278], [739, 307], [498, 390], [780, 390], [542, 452], [596, 472], [684, 474], [738, 454]].map(([x, y]) => [[x - 14, y - 38], [x + 14, y - 38], [x + 14, y], [x - 14, y]]), // colunas da praça
      [[764, 408], [791, 408], [791, 434], [764, 434]], [[790, 370], [812, 370], [812, 398], [790, 398]], [[557, 458], [584, 458], [584, 482], [557, 482]], [[690, 464], [712, 464], [712, 482], [690, 482]], // moita e pedras
      [[694, 100], [712, 98], [750, 118], [748, 138], [692, 122]], [[732, 556], [770, 538], [785, 548], [782, 562], [745, 580], [732, 574]], // colunas caídas
      [[758, 170], [790, 140], [818, 105], [838, 70], [860, 68], [925, 62], [960, 115], [970, 116], [1000, 170], [1008, 205], [1004, 245], [985, 268], [950, 275], [930, 286],
        [870, 292], [820, 278], [785, 260], [758, 242]], // estalagem
      [[874, 340], [914, 340], [914, 312], [945, 318], [965, 350], [1000, 345], [1015, 305], [1114, 305], [1114, 282], [1152, 282], [1152, 305], [1290, 305], [1290, 385], [1130, 385],
        [1130, 412], [1095, 424], [1070, 412], [1078, 392], [1018, 394], [1010, 406], [968, 402], [925, 394], [874, 386]], // muro em conserto e pedras
      [[155, 490], [198, 470], [196, 458], [208, 430], [238, 372], [280, 374], [300, 395], [340, 376], [445, 445], [445, 472], [378, 505], [356, 500], [352, 507], [338, 518], [318, 530],
        [300, 542], [260, 546], [240, 541], [198, 520], [215, 552], [255, 576], [292, 556], [294, 574], [256, 594], [155, 526]], // tenda, horta e cercas
      [[433, 535], [480, 512], [505, 510], [530, 530], [560, 545], [566, 602], [515, 602], [500, 574], [478, 574]], // arco
      [[852, 520], [852, 498], [868, 480], [868, 466], [900, 445], [954, 440], [954, 410], [975, 412], [1000, 455], [1025, 480], [1025, 500], [1050, 545], [1050, 582], [1000, 602], [960, 617],
        [960, 598], [980, 586], [940, 592], [905, 590], [900, 562], [870, 562], [872, 534], [885, 520]], // forja
    ],
    inicio: [640, 530], // dentro do portão
    moradores: { coveira: [296, 264], estalajadeiro: [806, 284], boticaria: [348, 540], pedreiro: [1044, 414], ferreira: [852, 562] },
    chega: { quem: 'priestess', em: [470, 300] }, // com a forja acesa, espera na praça até entrar para o grupo (a missão dela em missoes.js)
    // Na primeira chegada a cidade está tomada: cada bando é uma luta solta, em `em`. Vencidos todos (ou com a forja já acesa), ela fica livre.
    bandos: [
      { em: [560, 340], grupo: ['skeleton-warrior', 'skeleton-warrior'] },
      { em: [720, 420], grupo: ['skeleton-warrior', 'temple-guard'] },
      { em: [420, 330], grupo: ['skeleton-warrior', 'temple-guard', 'skeleton-warrior'] },
    ],
    forja: { brasa: 2, em: [1880, 770], acesa: 'cidade-ruinas-forja-acesa' },
  },
  // Abertas para visita depois da segunda brasa; as lutas e a brasa de cada uma vêm depois.
  mina: {
    arte: 'cidade-mina', alt: 96, escala: 1.5,
    chao: [[280, 290], [1040, 290], [1040, 660], [280, 660]], // provisório
    buracos: [[[584, 433], [644, 398], [704, 433], [644, 468]]],
    inicio: [420, 545],
    moradores: { capataz: [531, 345], cervejeira: [400, 420], cristaleira: [900, 540], fundidor: [838, 360] },
    forja: { brasa: 3, em: [0, 0] },
  },
  montanha: {
    arte: 'cidade-montanha', alt: 96, escala: 1.5,
    chao: [[280, 290], [1040, 290], [1040, 660], [280, 660]], // provisório
    buracos: [[[604, 400], [664, 365], [724, 400], [664, 435]]],
    inicio: [960, 500],
    moradores: { sineiro: [768, 362], hospedeira: [480, 395], ervanaria: [860, 450], armeira: [563, 340] },
    forja: { brasa: 4, em: [0, 0] },
  },
  arcana: {
    arte: 'cidade-arcana', alt: 96, escala: 1.5,
    chao: [[280, 290], [1040, 290], [1040, 660], [280, 660]], // provisório
    buracos: [[[577, 450], [637, 415], [697, 450], [637, 485]]],
    inicio: [1010, 410],
    moradores: { padeiro: [960, 610], anfitria: [350, 625], alquimista: [490, 310], cuteleiro: [320, 405] },
    forja: { brasa: 5, em: [0, 0] },
  },
  vulcao: {
    arte: 'cidade-vulcao', alt: 96, escala: 1.5,
    chao: [[280, 290], [1040, 290], [1040, 660], [280, 660]], // provisório
    buracos: [],
    inicio: [960, 440],
    moradores: { porteiro: [550, 375], cozinheira: [745, 375] },
    forja: { brasa: 6, em: [0, 0] },
  },
};

// Quem vende: `tipo` diz o que a loja faz; `titulo`, o nome no alto da tela. A de `forja` só abre com a forja da cidade acesa.
export const LOJAS = {
  taverneira: { cidade: 'vila', titulo: 'Taverna', tipo: 'descanso', missoes: true },
  maga: { cidade: 'vila', titulo: 'Tenda', tipo: 'pocoes' },
  mercadora: { cidade: 'vila', titulo: 'Mercado', tipo: 'banca' },
  aprendiz: { cidade: 'vila', titulo: 'Ferreiro', tipo: 'melhorar', forja: true },
  estalajadeiro: { cidade: 'ruinas', titulo: 'Estalagem', tipo: 'descanso', missoes: true },
  boticaria: { cidade: 'ruinas', titulo: 'Tenda', tipo: 'pocoes' },
  pedreiro: { cidade: 'ruinas', titulo: 'Mercado', tipo: 'banca' },
  ferreira: { cidade: 'ruinas', titulo: 'Ferreira', tipo: 'armas', forja: true },
  coveira: { cidade: 'ruinas', titulo: 'Capela', tipo: 'vela' },
  capataz: { cidade: 'mina', titulo: 'Mercado', tipo: 'banca' },
  cervejeira: { cidade: 'mina', titulo: 'Taverna', tipo: 'descanso' },
  cristaleira: { cidade: 'mina', titulo: 'Tenda', tipo: 'pocoes' },
  fundidor: { cidade: 'mina', titulo: 'Fundidor', tipo: 'armas', forja: true },
  sineiro: { cidade: 'montanha', titulo: 'Mercado', tipo: 'banca' },
  hospedeira: { cidade: 'montanha', titulo: 'Estalagem', tipo: 'descanso' },
  ervanaria: { cidade: 'montanha', titulo: 'Tenda', tipo: 'pocoes' },
  armeira: { cidade: 'montanha', titulo: 'Armeira', tipo: 'armas', forja: true },
  padeiro: { cidade: 'arcana', titulo: 'Mercado', tipo: 'banca' },
  anfitria: { cidade: 'arcana', titulo: 'Taverna', tipo: 'descanso' },
  alquimista: { cidade: 'arcana', titulo: 'Tenda', tipo: 'pocoes' },
  cuteleiro: { cidade: 'arcana', titulo: 'Cuteleiro', tipo: 'armas', forja: true },
  cozinheira: { cidade: 'vulcao', titulo: 'Taverna', tipo: 'descanso' },
};
export const lojaAberta = (quem, brasas) => !!LOJAS[quem] && (!LOJAS[quem].forja || brasas >= CIDADES[LOJAS[quem].cidade].forja.brasa);
