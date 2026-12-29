import { CIDADES } from './cidades.js';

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
    ['rogue', 'Aquela espada fui eu que dei. É o meu irmão.'],
    ['dwarf', 'Por que não disse antes?'],
    ['rogue', 'Vim saber se ele estava andando. Está.'],
  ],
  // Antes do Golem de Ferro, a escolha de quem leva as brasas (brasas.js): aprovadas em 26/12/2026.
  'f5-brasas': [
    ['mage', 'Duas brasas juntas esquentam o braço. Quem levar bate mais forte.'],
    ['rogue', 'E vira o preferido dele. Não olhem para mim.'],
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
  // Fases 5 e 6, a Mina: os golens e os orcs, aprovadas em 25/12/2026.
  'f5-luta1': [
    ['rogue', 'Os carros pararam no meio do túnel. Todos cheios.'],
    ['dwarf', 'Puxavam minério para o clã. Agora guardam o minério do clã.'],
    ['warrior', 'Máquina ligada e o dono foi embora. Já vi disso.'],
  ],
  'f5-luta2': [
    ['dwarf', 'Segura a lanterna, colega. Ou ferreiro de portão não sabe nem isso?'],
    ['warrior', 'Portão meu abria.'],
  ],
  'f5-luta3': [
    ['rogue', 'Eles não olham para nós. Olham para a sacola das brasas.'],
    ['mage', 'Fogo que não é deles.'],
  ],
  'f5-chefe': [
    ['iron-golem', 'Mestre saiu. Guardo o lugar.'],
    ['iron-golem', 'Esse fogo não é seu.'],
    ['dwarf', 'Esse A... é o mesmo da sua primeira espada. É a marca do meu clã.'],
  ],
  'f5-fim': [
    ['dwarf', 'Aprendi a bater ferro copiando essa marca. Achei que era nossa.'],
    ['warrior', 'Todo mundo começa copiando.'],
    ['rogue', 'E estes cortes no peito? Machado de orc.'],
    ['dwarf', 'Então já sei quem está na minha forja.'],
  ],
  'f6-luta1': [
    ['dwarf', 'No meu tempo, orc não passava daquela porta.'],
    ['rogue', 'Seu tempo acabou antes ou depois deles chegarem?'],
    ['dwarf', 'Anda.'],
  ],
  'f6-luta2': [
    ['warrior', 'Tem filhote deles encostado no trilho.'],
    ['mage', 'O trilho ainda guarda calor. É só o que sobrou.'],
  ],
  'f6-luta3': [
    ['dwarf', 'Aquela é a forja do clã. A grande.'],
    ['rogue', 'Está olhando para ela ou para a saída?'],
  ],
  'f6-chefe': [
    ['voz', 'Ninguém precisa saber que você fugiu.'],
    ['dwarf', 'Eu fugi. Na semana em que eles chegaram. Pronto, sabem.'],
    ['orc-shaman', 'Clã congelava. Capuz deu calor. Calor é dos filhotes. Não devolvo.'],
  ],
  'f6-fim': [
    ['orc-shaman', 'Capuz disse: lá em cima alguém guarda melhor.'],
    ['warrior', 'E os filhotes, sem a brasa?'],
    ['dwarf', 'Forja acesa esquenta quem chegar perto.'],
    ['dwarf', 'Abre a porta, colega.'],
  ],
  // Montanha, fase 7 (aprovadas em 29/12/2026)
  'f7-luta1': [
    ['ghost-wraith', '♪ Sopra o fole devagar, que a noite custa a passar... ♪'],
    ['rogue', 'Morto cantando. Prefiro os que só batem.'],
    ['dwarf', 'De costas e balançando o braço. Isso é gente ninando alguém.'],
    ['warrior', 'Calem um pouco. Quero ouvir.'],
  ],
  'f7-luta2': [
    ['ghost-wraith', '♪ Sopra o fole devagar, que a noite custa a passar... ♪'],
    ['warrior', '♪ Guarda a brasa sob a cinza, que alguém vai precisar. ♪'],
    ['rogue', 'Eles pararam. Onde você aprendeu isso?'],
    ['warrior', 'Com a minha mãe. Em casa. Na minha casa.'],
  ],
  'f7-luta3': [
    ['mage', 'Então alguém do seu mundo passou por aqui.'],
    ['warrior', 'Passou, não. Morou. Cantiga demora para pegar.'],
    ['rogue', 'E a sua mãe, está cantando para quem?'],
    ['warrior', 'Domingo ela liga. Eu já não sei que dia é hoje.'],
  ],
  'f7-chefe': [
    ['glacial-golem', 'Guarde.'],
    ['dwarf', 'Guardar o quê? Para quem?'],
    ['glacial-golem', 'Disseram: guarde. Não disseram até quando.'],
  ],
  'f7-fim': [
    ['dwarf', 'Acabou o serviço velho. Toma outro: quem vier pelo sino, chega inteiro.'],
    ['glacial-golem', 'Guardo.'],
    ['mage', 'A brasa está puxando. Cidade Arcana.'],
    ['mage', 'Tudo bem. Eu só vou por último.'],
  ],
  // antes da etapa 27, só para quem não tem o mapa dos três ferreiros (aprovada em 29/12/2026)
  'f7-semmapa': [
    ['rogue', 'A estrada acabou em branco. Alguém aí tem mapa?'],
    ['dwarf', 'Mapa é coisa de ferreiro. E eu conheço três.'],
  ],
};

// Moradores da vila, aprovadas em 23/12/2026. `antes` e `depois` da primeira brasa; `segunda`, depois da segunda (aprovadas em 24/12/2026);
// `terceira`, depois da terceira (aprovadas em 26/12/2026).
export const MORADORES = {
  anciao: { nome: 'Ancião', antes: 'A colheita sumiu pela estrada da floresta. Sem ela, a vila não passa do inverno.', depois: 'A forja acordou. Faltam cinco brasas, e as ruínas ficam ao norte.', segunda: 'Duas brasas. Meu avô não viu nem uma apagar.' },
  taverneira: { nome: 'Taverneira', antes: 'Sentem. A sopa está quente, e é a única coisa quente por aqui.', depois: 'Um homem de capuz dormiu aqui. Pagou bem e não tirou as luvas.', segunda: 'Passou um mineiro por aqui. Com pressa e sem chapéu.' },
  aprendiz: { nome: 'Aprendiz de ferreiro', antes: 'Sem fogo, só consigo varrer o chão. Traga uma brasa e eu trabalho a noite toda.', depois: 'Olha essa chama! Me dá a sua arma aqui.', segunda: 'Duas forjas acesas. Dá para ver a fumaça da outra daqui.', terceira: 'Chegou o primeiro carro de ferro. Varri o chão para receber. Força do hábito.' },
  mercadora: { nome: 'Mercadora', antes: 'Os goblins levaram minha carroça. O que sobrou está na banca.', depois: 'A estrada abriu de novo. Pode olhar, tem coisa boa.', segunda: 'Já chega mercadoria das ruínas. Osso eu não compro.' },
  maga: { nome: 'Maga da tenda', antes: 'Poção não precisa de forja, só de paciência. Qual vai levar?', depois: 'Uma brasa acesa. As outras cinco também sentiram.', segunda: 'Uma brasa puxa a outra. Repare para onde ela esquenta.' },
  guarda: { nome: 'Guarda', antes: 'Os goblins andam em bando. Voltem antes de escurecer.', depois: 'Esta noite ninguém passou pelo portão. Nem slime.', segunda: 'Veio gente da mina pedir abrigo. Disseram que a pedra fechou a saída.', terceira: 'O povo da mina voltou para casa. Deixou uma panela e um primo.' },
  campones: { nome: 'Camponês', antes: 'Levaram o trigo todo. Até o espantalho.', depois: 'O trigo voltou. O espantalho, não.', segunda: 'O espantalho voltou. Não fui eu que busquei.' },
  menina: { nome: 'Menina', antes: 'A Pipoca não bota ovo desde que o fogo apagou.', depois: 'A Pipoca botou um ovo! Está quentinho!', segunda: 'A Pipoca chocou! O pintinho se chama Brasa.' },
  // Nas Ruínas só a segunda brasa muda a fala.
  coveira: { nome: 'Coveira', antes: 'Enterrei o mesmo homem três vezes. Na quarta, cobro.', segunda: 'Alguém fechou a cova do rapaz. Ficou melhor que as minhas.' },
  estalajadeiro: { nome: 'Estalajadeiro', antes: 'Quarto no térreo não tem. O térreo anda.', segunda: 'Dormi a noite inteira. Estranhei.' },
  boticaria: { nome: 'Boticária', antes: 'Vendo poção. Explicação eu não tenho.', segunda: 'A flor da fonte abriu. Fora de época, mas abriu.' },
  pedreiro: { nome: 'Pedreiro', antes: 'De dia eu levanto o muro. De noite eles também levantam.', segunda: 'O muro ficou de pé. E só ele.' },
  ferreira: { nome: 'Ferreira', antes: 'Forja fria, braço parado. Traga fogo.', segunda: 'Aço das ruínas. Derruba e fica derrubado.', terceira: 'Três forjas acesas. Enfim tenho concorrente para falar mal.' },
  // As quatro cidades abertas para visita depois da segunda brasa (aprovadas em 25/12/2026): `depois` só com a forja de cada uma acesa.
  capataz: { nome: 'Capataz', antes: 'Trinta anos. E volta sem trazer nem cerveja.', depois: 'Golem voltou a puxar carro. E você continua aí.' },
  cervejeira: { nome: 'Cervejeira', antes: 'Cama tem. Cerveja acabou. Não me pergunte qual é pior.', depois: 'Chegou cevada no primeiro carro. O clã até sorriu.' },
  cristaleira: { nome: 'Cristaleira', antes: 'Os cristais ainda brilham. Só eles trabalham aqui.', depois: 'Forja quente, frasco novo. Vidro frio trinca.' },
  fundidor: { nome: 'Fundidor', antes: 'Forja fria e túnel fechado por golem. Encomenda, só depois.', depois: 'Aço do clã. Pode dizer onde comprou.' },
  // Os orcs que ficam na Mina depois da brasa dela, com uma fala só.
  'orc-fole': { nome: 'Orc do fole', antes: 'Anão ensinou fole. Anão gritou muito. Orc aprendeu.' },
  filhote: { nome: 'Filhote', antes: 'Tio baixinho falou: não põe mão. Filhote pôs mão.' },
  sineiro: { nome: 'Sineiro', antes: 'Toco há quarenta dias. Ninguém chegou. Muita coisa respondeu.', depois: 'Caiu uma goteira. Quase parei o sino para ouvir.' },
  hospedeira: { nome: 'Hospedeira', antes: 'Lenha eu tenho. Primavera, não.', depois: 'Abri uma janela. Reclamaram do vento. Que saudade disso.' },
  ervanaria: { nome: 'Ervanária', antes: 'Erva não brota. Vendo o estoque e chamo de safra nova.', depois: 'Brotou uma coisa. Não sei o nome. Já botei preço.' },
  armeira: { nome: 'Armeira', antes: 'Aço neste frio quebra feito bolacha. Sem fogo, nada feito.', depois: 'Agora ele dobra sem chorar. Pode escolher.' },
  padeiro: { nome: 'Padeiro', antes: 'É o mesmo pão desde aquela noite.', depois: 'Meu pai descansou. O pão queimou. Chorei pelos dois.' },
  anfitria: { nome: 'Anfitriã', antes: 'Durmam. Amanhã é igual, então não há pressa.', depois: 'Amanheceu diferente. Tive que varrer de novo.' },
  alquimista: { nome: 'Alquimista', antes: 'Minha poção está quase pronta há semanas. Leve assim mesmo.', depois: 'Ferveu, passou do ponto e explodiu. Estou radiante.' },
  cuteleiro: { nome: 'Cuteleiro', antes: 'Aqui o ferro nem enferruja. Também não amolece.', depois: 'O ferro cedeu. Já não era sem tempo.' },
  porteiro: { nome: 'Porteiro', antes: 'O guardião saiu. Não disse quando volta.', depois: 'Acesa. Vou ter de achar outra coisa para esperar.' },
  cozinheira: { nome: 'Cozinheira', antes: 'Sopa para um eu faço. Para mais, esqueci a conta.', depois: 'Voltou gente. Vou ter de lavar a panela grande.' },
};
const NOVAS = ['mina', 'montanha', 'arcana', 'vulcao'];
export function falaDe(quem, brasas) {
  const m = MORADORES[quem], nova = NOVAS.find((c) => Object.hasOwn(CIDADES[c].moradores, quem));
  if (nova) return brasas >= CIDADES[nova].forja.brasa ? m.depois : m.antes; // a de fora só muda com a forja de lá
  return (brasas >= 3 && m.terceira) || (brasas >= 2 && m.segunda) || (brasas && m.depois) || m.antes;
}

// O Guarda na Infestação (aprovadas em 26/12/2026): enquanto dura, só a primeira; para quem a teve, a segunda vem antes da fala de sempre.
export const GUARDA_INFESTACAO = {
  ligada: 'O vento da serra desceu. Bicho que eu nunca vi quer entrar pelo portão.',
  vencida: 'O vento parou de descer. Os bichos voltaram a ter medo de mim. Alguns.',
};
export function conversaDe(quem, brasas, infesta) {
  if (quem === 'guarda' && infesta === 'ligada') return [[quem, GUARDA_INFESTACAO.ligada]];
  const sempre = [quem, falaDe(quem, brasas)];
  return quem === 'guarda' && infesta === 'vencida' && brasas >= 3 ? [[quem, GUARDA_INFESTACAO.vencida], sempre] : [sempre];
}

// Conversas que revelam a história, aprovadas em 24/12/2026: cada uma se ouve uma vez, a partir da primeira brasa (a Coveira repete).
export const REVELAM = {
  // só com o Paladino no grupo (progresso.js)
  hospedeira: [
    ['hospedeira', 'Achei um pão no beliche do seu amigo. Tem semanas e continua macio.'],
    ['dwarf', 'Jogou fora?'],
    ['hospedeira', 'Provei. Igual ao primeiro dia. Não gostei nada disso.'],
  ],
  taverneira: [
    ['taverneira', MORADORES.taverneira.depois],
    ['taverneira', 'Olha a moeda do homem de capuz. Ninguém aceita.'],
    ['warrior', 'Essa moeda é de onde eu vim.'],
    ['taverneira', 'E ele?'],
    ['warrior', 'Espero que não.'],
  ],
  maga: [
    ['warrior', 'Existe caminho para outro mundo?'],
    ['maga', 'Com uma brasa, não. Com a chama inteira, ela abre.'],
    ['warrior', 'Faltam cinco.'],
    ['maga', 'Então não perca essa.'],
  ],
  anciao: [
    ['anciao', 'Meu avô falava de um guardião, lá no vulcão. Cuidava da chama.'],
    ['warrior', 'E o que houve com ele?'],
    ['anciao', 'Ninguém foi ver. A chama nunca tinha falhado.'],
  ],
  aprendiz: [
    ['aprendiz', 'Tem um A dentro de um círculo na sua espada.'],
    ['dwarf', 'Marca do meu clã. Todo martelo de lá tem.'],
    ['warrior', 'E esta espada veio de lá?'],
    ['dwarf', 'Devia ter vindo.'],
  ],
  menina: [
    ['menina', 'Minha avó diz que o Ceifador não tem rosto. Só capuz e luvas.'],
    ['rogue', 'E o que ele quer?'],
    ['menina', 'Que ninguém durma tarde.'],
  ],
  coveira1: [
    ['coveira', 'Enterrei o mesmo homem três vezes. Na quarta, cobro.'],
    ['coveira', 'Aquela vazia era de um rapaz novo. O irmão pagou e nunca mais veio.'],
    ['rogue', 'Vamos andando.'],
  ],
  coveira2: [
    ['coveira', 'Alguém fechou a cova do rapaz. Ficou melhor que as minhas.'],
    ['rogue', 'Quanto eu devo?'],
    ['coveira', 'Nada. Volte de vez em quando.'],
  ],
  // só com a 4ª brasa (progresso.js, aOuvir)
  sineiro: [
    ['sineiro', 'Essa que os mortos cantam, minha avó cantava. Todo berço daqui ouviu.'],
    ['sineiro', 'Só que a gente sabe metade. A outra ninguém nunca cantou.'],
    ['warrior', 'É a que manda guardar a brasa.'],
    ['sineiro', 'Canta de novo, devagar. Tenho um neto e memória ruim.'],
  ],
  coveira3: [
    ['coveira', 'Passou aqui um rapaz de chama azul. Deitava morto meu e não cobrava.'],
    ['coveira', 'Foi para a Mina. Disse que lá não tem coveiro.'],
    ['rogue', 'Ele acorda gente?'],
    ['coveira', 'Se acordasse, eu já era sócia dele.'],
  ],
};
// A conversa de cada morador, em REVELAM. A da Coveira muda com a segunda e a terceira brasa.
// A terceira dela só vem com a 3ª brasa e depois de ouvida a segunda.
export const revelaDe = (quem, brasas, ouvidas = []) => {
  if (quem !== 'coveira') return quem;
  if (brasas >= 3 && ouvidas.includes('coveira2')) return 'coveira3';
  return brasas >= 2 ? 'coveira2' : 'coveira1';
};
