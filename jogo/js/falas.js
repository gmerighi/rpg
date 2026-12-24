// Falas da fase 1, aprovadas pelo Guilherme em 22/12/2026 e, as do ferreiro de outro mundo, em 24/12/2026. Fala nova ou alterada precisa do ok dele antes de entrar.

export const INTRO = [
  { fundo: 'cidade-6', texto: 'No fundo do vulcão, uma única chama acende as forjas das seis cidades.' },
  { fundo: 'cidade-4', texto: 'Enquanto ela arde, os mortos descansam, os golens obedecem e o inverno fica longe.' },
  { fundo: 'cidade-3', apaga: true, texto: 'Numa noite, sem vento e sem aviso, todas as forjas se apagaram.' },
  { fundo: 'oficina', apaga: true, texto: 'Na mesma noite, em outro mundo, um ferreiro viu o fogo da oficina morrer.' },
  { fundo: 'vila', apaga: true, texto: 'Quando abriu os olhos, o céu era outro.' },
  { fundo: 'batalha-1', apaga: true, texto: 'Na vila, o frio chegou primeiro. Depois vieram os slimes.' },
];

export const CONVERSAS = {
  mage: [
    ['mage', 'Não foi o vento. A chama do vulcão se partiu. Senti daqui.'],
    ['warrior', 'Dá para acender de novo?'],
    ['mage', 'Se acharmos os pedaços, sim. Eu vou com você.'],
  ],
  rogue: [
    ['rogue', 'Tem coisa se mexendo na estrada. Sem pernas.'],
    ['warrior', 'Slimes? Isso existe mesmo?'],
    ['rogue', 'De que buraco você saiu?'],
    ['rogue', 'Tinham medo do fogo. Agora não têm mais. Vou na sua retaguarda.'],
  ],
  dwarf: [
    ['dwarf', 'Trinta anos, e essa forja nunca dormiu. Agora está fria feito pedra.'],
    ['warrior', 'Vem com a gente?'],
    ['dwarf', 'Levo o martelo. Alguém vai me pagar esse fogo.'],
    ['dwarf', 'Você olha para o meu martelo como quem entende.'],
    ['warrior', 'Lá de onde eu vim, eu era ferreiro.'],
  ],
  luta1: [
    ['rogue', 'São dois. Os verdes são lentos.'],
    ['warrior', 'Então vamos antes que chamem o resto.'],
  ],
  luta2: [
    ['dwarf', 'Voltaram. E trouxeram um azul.'],
    ['mage', 'O azul aguenta mais. Deixem a chama comigo.'],
  ],
  luta3: [
    ['warrior', 'Quantos ainda faltam?'],
    ['rogue', 'Estes não estão atacando. Estão fugindo de alguma coisa maior.'],
  ],
  item: [
    ['dwarf', 'Olha o que estava dentro do slime: aço bom. Fica com ela, Guerreiro. A sua já deu o que tinha que dar.'],
  ],
  chefe: [
    ['rogue', 'Achei a coisa maior.'],
    ['mage', 'Ele está quente. Engoliu fogo da nossa forja.'],
    ['dwarf', 'Então a gente tira de lá.'],
  ],
  fim: [
    ['mage', 'Era só uma fagulha. A brasa inteira passou por aqui e seguiu para a floresta.'],
    ['warrior', 'Quem levou?'],
    ['rogue', 'As pegadas são de goblin.'],
    ['warrior', 'Então o caminho é por ali.'],
  ],
  // Fase 2, a estrada da floresta: aprovadas em 23/12/2026.
  'f2-luta1': [
    ['rogue', 'Pegadas de goblin. E marcas de carroça.'],
    ['dwarf', 'Levaram a colheita da vila inteira.'],
    ['warrior', 'Então a gente traz de volta.'],
  ],
  'f2-luta2': [
    ['mage', 'Goblins têm medo de fogo. Por que estes não fogem?'],
    ['rogue', 'Porque têm mais medo de quem manda neles.'],
  ],
  'f2-luta3': [
    ['warrior', 'Eles estão protegendo alguma coisa.'],
    ['mage', 'A brasa. Eu sinto o calor daqui.'],
  ],
  'f2-chefe': [
    ['goblin-mage', 'Fogo meu! O homem de capuz me deu!'],
    ['dwarf', 'Esse fogo tem dono, e não é você.'],
  ],
  'f2-fim': [
    ['mage', 'A primeira brasa. Ainda está viva.'],
    ['dwarf', 'A nossa forja vai acordar hoje.'],
    ['rogue', 'E quem é o homem de capuz?'],
    ['warrior', 'Vamos descobrir. A estrada segue para as ruínas.'],
  ],
  // Fases 3 e 4, as Ruínas e o templo enterrado: aprovadas em 24/12/2026. `voz` é o anel, sem rosto.
  'f3-luta1': [
    ['rogue', 'Quem enterra os mortos com a espada na mão?'],
    ['dwarf', 'Quem acha que vai precisar deles de novo.'],
    ['warrior', 'Pois acordaram.'],
  ],
  'f3-luta2': [
    ['mage', 'Enquanto a chama ardia, eles dormiam.'],
    ['warrior', 'Então a culpa não é deles.'],
    ['mage', 'Não. Só não sabem mais parar.'],
  ],
  'f3-luta3': [
    ['rogue', 'Esta cova está vazia.'],
    ['warrior', 'Conhecia?'],
    ['rogue', 'Vamos andando. Olha ali: estão em fila, vigiando aquela porta.'],
    ['dwarf', 'Morto não faz fila sozinho. Alguém mandou.'],
  ],
  'f3-chefe': [
    ['rogue', 'Esse é bem maior que os outros.'],
    ['warrior', 'E está na frente da porta. Eu vou primeiro.'],
  ],
  'f3-fim': [
    ['rogue', 'A porta desce. Tem um templo aqui embaixo.'],
    ['mage', 'E tem calor lá no fundo. É a segunda brasa.'],
  ],
  'f4-luta1': [
    ['dwarf', 'Quem enterra um templo inteiro?'],
    ['rogue', 'Quem não quer que achem o que tem dentro.'],
  ],
  'f4-luta2': [
    ['mage', 'Tem um nome riscado em todas as paredes: Amaro.'],
    ['warrior', 'E o que escreveram por cima?'],
    ['mage', 'Ceifador.'],
    ['rogue', 'Capuz, luvas, e ninguém nunca viu o rosto. O homem da taverna.'],
  ],
  'f4-luta3': [
    ['rogue', 'Aquele ali, com o meu nariz. É o meu irmão.'],
    ['dwarf', 'Por que não disse antes?'],
    ['rogue', 'Vim saber se ele estava andando. Está.'],
  ],
  'f4-chefe': [
    ['voz', 'Fique, Ladino, e ele acorda de verdade.'],
    ['rogue', 'Ele já foi. Eu é que demorei.'],
    ['skeleton-mage', 'O Ceifador me deu este fogo! Com ele, ninguém mais morre!'],
    ['dwarf', 'Você já morreu.'],
  ],
  'f4-fim': [
    ['mage', 'A segunda brasa. E os mortos pararam.'],
    ['rogue', 'Aquela cova eu mesmo fecho.'],
    ['rogue', 'Pronto. As pegadas do Ceifador vão para a mina.'],
    ['dwarf', 'Conheço essa mina. Melhor do que eu queria.'],
  ],
};

// Moradores da vila, aprovadas em 23/12/2026. `antes` e `depois` da primeira brasa.
export const MORADORES = {
  anciao: { nome: 'Ancião', antes: 'A colheita sumiu pela estrada da floresta. Sem ela, a vila não passa do inverno.', depois: 'A forja acordou. Faltam cinco brasas, e as ruínas ficam ao norte.' },
  taverneira: { nome: 'Taverneira', antes: 'Sentem. A sopa está quente, e é a única coisa quente por aqui.', depois: 'Um homem de capuz dormiu aqui. Pagou bem e não tirou as luvas.' },
  aprendiz: { nome: 'Aprendiz de ferreiro', antes: 'Sem fogo, só consigo varrer o chão. Traga uma brasa e eu trabalho a noite toda.', depois: 'Olha essa chama! Me dá a sua arma aqui.' },
  mercadora: { nome: 'Mercadora', antes: 'Os goblins levaram minha carroça. O que sobrou está na banca.', depois: 'A estrada abriu de novo. Pode olhar, tem coisa boa.' },
  maga: { nome: 'Maga da tenda', antes: 'Poção não precisa de forja, só de paciência. Qual vai levar?', depois: 'Uma brasa acesa. As outras cinco também sentiram.' },
  guarda: { nome: 'Guarda', antes: 'Os goblins andam em bando. Voltem antes de escurecer.', depois: 'Esta noite ninguém passou pelo portão. Nem slime.' },
  campones: { nome: 'Camponês', antes: 'Levaram o trigo todo. Até o espantalho.', depois: 'O trigo voltou. O espantalho, não.' },
  menina: { nome: 'Menina', antes: 'A Pipoca não bota ovo desde que o fogo apagou.', depois: 'A Pipoca botou um ovo! Está quentinho!' },
};
