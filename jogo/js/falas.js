// Falas da fase 1, aprovadas pelo Guilherme em 22/12/2026. Fala nova ou alterada precisa do ok dele antes de entrar.

export const INTRO = [
  { fundo: 'cidade-6', texto: 'No fundo do vulcão, uma única chama acende as forjas das seis cidades.' },
  { fundo: 'cidade-4', texto: 'Enquanto ela arde, os mortos descansam, os golens obedecem e o inverno fica longe.' },
  { fundo: 'cidade-3', apaga: true, texto: 'Numa noite, sem vento e sem aviso, todas as forjas se apagaram.' },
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
    ['warrior', 'Slimes? Eles nunca chegam perto da vila.'],
    ['rogue', 'Tinham medo do fogo. Agora não têm mais. Vou na sua retaguarda.'],
  ],
  dwarf: [
    ['dwarf', 'Trinta anos, e essa forja nunca dormiu. Agora está fria feito pedra.'],
    ['warrior', 'Vem com a gente?'],
    ['dwarf', 'Levo o martelo. Alguém vai me pagar esse fogo.'],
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
};
