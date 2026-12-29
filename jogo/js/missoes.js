// Missões: as dos moradores, uma vez só, e as da Lista de Missões da taverna, que se repetem. Aqui só os dados e a conta; o que está em
// andamento fica no jogo salvo (progresso.js). Falas e recompensas se mexem só aqui.
// `alvos`: { contador: quanto }. `conta(v)`: o que uma vitória soma; `v` = { solta, n, inimigos, dePe, feitos }, com `n` o grupo do mapa e
// `feitos` o que se fez na luta (nucleo, aparos, saltos, pocoes, quebrados); `elites`, os de elite entre os `inimigos`. Contador em lista (`bandos`) só cresce com valor que ainda não está nela.
import { INIMIGOS, ETAPA_FLORESTA, ETAPA_RUINAS, ETAPA_ORCS, ETAPA_MONTANHA } from './dados.js';

const slime = (t) => !INIMIGOS[t].corpo; // goblins, esqueletos, orcs e golens têm corpo
const osso = (t) => !!INIMIGOS[t].osso;
const orc = (t) => t.startsWith('orc-');
const goblin = (t) => !!INIMIGOS[t].goblin;
const neve = (t) => t === 'ghost-wraith' || t === 'ice-elemental';
const contra = (v, f) => v.solta && v.inimigos.length > 0 && v.inimigos.every(f);
const quantos = (v, tex) => v.inimigos.filter((t) => t === tex).length;

// `brasas`: a partir de quantas a pessoa pede; `etapa`: a partir de qual da história; `requer`: a missão que precisa estar entregue.
// `tresBrasas`: as falas que mudam com a terceira brasa, a de um passo (por quem fala) e a da entrega. `passos`: com quem falar, na ordem, antes de voltar. `traz`: quem entra na história na entrega.
export const MISSOES = {
  // O mapa em duas partes, que leva ao Orc Xamã (aprovadas em 26/12/2026). No alto: passam na frente das outras de quem as pede.
  mapa1: {
    quem: 'aprendiz', nome: 'A primeira folha', brasas: 2, etapa: ETAPA_ORCS, xp: 150, moedas: 90, alvos: { passo: 1, bandos: 3 },
    conta: (v) => ({ bandos: Number.isInteger(v.n) && contra(v, slime) && !v.feitos.nucleo ? [v.n] : [] }),
    pede: [['aprendiz', 'Varrendo, achei um baú do baixinho. Sem ferragem: slime comeu.'], ['dwarf', 'Deixei aí quando saí. Tinha um canudo de ferro com uma folha da mina.'],
      ['aprendiz', 'Comeram com folha e tudo. O Ancião viu para onde foram.'], ['aprendiz', 'Batam onde quiser, menos no núcleo. Furou o núcleo, furou a folha.']],
    passos: [['anciao', [['anciao', 'Três bandos puxando um canudo. Um levou. Qual, eu não sei.'], ['anciao', 'Diga ao baixinho que gaveta existe. Slime não abre gaveta.']]]],
    entrega: [['aprendiz', 'Está inteira. Babada, mas inteira.'], ['dwarf', 'É a porta da frente do clã. O resto está na segunda folha, que ficou lá.'],
      ['aprendiz', 'Um mineiro fugido disse que pagou um conserto nas Ruínas com papel velho.']],
  },
  mapa2: {
    quem: 'ferreira', nome: 'O túnel de serviço', brasas: 2, etapa: ETAPA_ORCS, requer: 'mapa1', xp: 200, moedas: 110, alvos: { aparos: 6 },
    conta: (v) => ({ aparos: v.inimigos.some(orc) ? v.feitos.aparos ?? 0 : 0 }),
    pede: [['ferreira', 'Papel de mineiro? Calça a minha bigorna. A boca do túnel virou graxa.'], ['dwarf', 'Túnel do entulho. Nunca usei. Carregar entulho era serviço dos outros.'],
      ['ferreira', 'Orc amola onde acha pedra. Aparem seis golpes e me tragam o aço marcado.']],
    entrega: [['ferreira', 'Lasca cinza, veio branco. É a pedreira de baixo, atrás dos trilhos.'], ['dwarf', 'Volto para casa e entro pela porta do lixo.'],
      ['ferreira', 'Marquei na folha. Agora me arrumem outra coisa para calçar a bigorna.']],
  },
  // O mapa dos três ferreiros, em cadeia, que leva ao Golem Glacial (aprovado em 29/12/2026). Também no alto, na frente das outras de quem as pede.
  mapa3: {
    quem: 'aprendiz', nome: 'A chapa riscada', brasas: 3, etapa: ETAPA_MONTANHA, xp: 220, moedas: 130, alvos: { passo: 1, bandos: 3 },
    conta: (v) => ({ bandos: Number.isInteger(v.n) && contra(v, neve) ? [v.n] : [] }),
    pede: [['aprendiz', 'Veio uma chapa riscada no carro de ferro. Varri por cima duas vezes.'], ['dwarf', 'Guia de carroceiro. Risco é estrada. Mas não diz onde começa.'],
      ['aprendiz', 'O Sineiro lá de cima deve saber. Ele passa o dia ouvindo o caminho.'], ['aprendiz', 'E andem pelos três bandos da neve. Em cada um, risquem um marco.']],
    passos: [['sineiro', [['sineiro', 'Tinha estrada para o alto. A neve comeu e não devolveu.'], ['sineiro', 'Eu toco, e de lá respondem. Não é gente que eu conheça.']]]],
    entrega: [['aprendiz', 'Os marcos bateram com os riscos. Menos o último trecho.'], ['dwarf', 'A ferrugem comeu.'],
      ['aprendiz', 'A Ferreira das Ruínas limpa sem levar o risco junto. Eu só varro.']],
  },
  mapa4: {
    quem: 'ferreira', nome: 'Geada no risco', brasas: 3, etapa: ETAPA_MONTANHA, requer: 'mapa3', xp: 290, moedas: 160, alvos: { aparos: 8 },
    conta: (v) => ({ aparos: contra(v, neve) ? v.feitos.aparos ?? 0 : 0 }),
    pede: [['ferreira', 'Chapa de ferro? Nem para calçar a bigorna. É torta.'], ['ferreira', 'Geada de lá gruda em risco que o olho não vê.'],
      ['ferreira', 'Aparem oito golpes na neve e me tragam o aço ainda branco.']],
    entrega: [['ferreira', 'A geada assentou. A estrada dobra depois do último marco.'], ['dwarf', 'E termina onde?'],
      ['ferreira', 'Num furo. Furo é estaca. Estaca é com o Fundidor.']],
  },
  mapa5: {
    quem: 'fundidor', nome: 'A estaca do fim', brasas: 3, etapa: ETAPA_MONTANHA, requer: 'mapa4', xp: 360, moedas: 190, alvos: { lutas: 2 },
    conta: (v) => ({ lutas: !v.feitos.pocoes && contra(v, neve) ? 1 : 0 }),
    pede: [['fundidor', 'Estaca de estrada? Ferro comum racha lá em cima. Tenho de temperar.'], ['fundidor', 'Enquanto isso, duas lutas na neve sem abrir frasco. Vidro frio trinca.']],
    entrega: [['fundidor', 'Cravem no último marco. Ela segura o caminho até o fim.'], ['dwarf', 'E o que tem no fim?'], ['fundidor', 'Se eu soubesse, cobrava mais.']],
  },
  horta: {
    quem: 'campones', nome: 'Horta de gosma', brasas: 0, xp: 30, moedas: 25, alvos: { lutas: 2 },
    conta: (v) => ({ lutas: contra(v, slime) ? 1 : 0 }),
    pede: [['campones', 'Tem slime dormindo na minha horta.'], ['campones', 'Espantem dois bandos. Se a couve cair, foi o slime.']],
    entrega: [['campones', 'Sobraram três couves e uma gosma.'], ['campones', 'A gosma eu deixo no portão. O guarda gosta de companhia.']],
  },
  aco: {
    quem: 'aprendiz', nome: 'Aço na barriga', brasas: 1, xp: 70, moedas: 50, alvos: { nucleo: 8 },
    conta: (v) => ({ nucleo: v.solta ? v.feitos.nucleo ?? 0 : 0 }),
    pede: [['aprendiz', 'Forja acesa e nenhum ferro. O que sobrou, os slimes comeram.'], ['aprendiz', 'Acerta no núcleo, que eles soltam. Por fora é só gosma.']],
    entrega: [['aprendiz', 'Aço de barriga de slime. Lavei três vezes.'], ['aprendiz', 'Ainda cheira. Mas tempera que é uma beleza.']],
  },
  carga: {
    quem: 'mercadora', nome: 'A carga da carroça', brasas: 1, xp: 100, moedas: 80, alvos: { lutas: 3 },
    conta: (v) => ({ lutas: v.dePe && contra(v, goblin) ? 1 : 0 }),
    pede: [['mercadora', 'Minha carga está espalhada entre os goblins.'], ['mercadora', 'Tragam. Mas voltem inteiros, que eu não vendo para defunto.']],
    entrega: [['mercadora', 'Faltam dois sacos e uma chaleira.'], ['mercadora', 'A chaleira era da minha mãe. Fico com a raiva, vocês com as moedas.']],
  },
  ronda: {
    quem: 'guarda', nome: 'Ronda do portão', brasas: 2, xp: 90, moedas: 60, alvos: { bandos: 4 },
    conta: (v) => ({ bandos: Number.isInteger(v.n) && contra(v, slime) ? [v.n] : [] }),
    pede: [['guarda', 'Vem gente da mina pedir abrigo, e a estrada está cheia de slime.'], ['guarda', 'Limpem quatro bandos. Eu fico no portão. Alguém tem que ficar.']],
    entrega: [['guarda', 'Passaram três famílias. Nenhuma pisou em gosma.'], ['guarda', 'Uma reclamou do portão. Do portão eu cuido.']],
  },
  pintinho: {
    quem: 'menina', nome: 'Cadê a Brasa?', brasas: 2, xp: 30, moedas: 20, alvos: { passo: 2 }, conta: () => ({}),
    pede: [['menina', 'A Pipoca chocou! O pintinho se chama Brasa.'], ['menina', 'O Brasa sumiu! Ele é pequeno e gosta de coisa quente.']],
    passos: [['campones', [['campones', 'Pintinho? Passou aqui. Foi na direção do calor.']]], ['aprendiz', [['aprendiz', 'Está dormindo no balde de carvão. Não tive coragem.']]]],
    entrega: [['menina', 'Ele está preto!'], ['menina', 'Agora ele é Carvão. Até tomar banho.']],
  },
  cova: {
    quem: 'priestess', nome: 'Uma cova para o mestre', brasas: 2, xp: 30, moedas: 20, traz: 'priestess', alvos: { passo: 2 }, conta: () => ({}),
    pede: [['priestess', 'Vocês que desceram ao templo? Deixaram a porta aberta.'], ['warrior', 'Tinha um sacerdote lá embaixo.'],
      ['priestess', 'Tinha. Me ensinou tudo. Menos a deixar alguém ir embora.'], ['priestess', 'Quero enterrá-lo direito. Falem com a Coveira. Comigo ela só fala de preço.']],
    // o que ela diz, em cada passo, a quem volta antes da hora
    repete: ['Quero enterrá-lo direito. Falem com a Coveira. Comigo ela só fala de preço.', 'Tinha. Me ensinou tudo. Menos a deixar alguém ir embora.'],
    passos: [['coveira', [['coveira', 'Cova de sacerdote eu faço. Uma vez. Se ele levantar, cobro dobrado.'], ['coveira', 'E lavem os ossos antes. Água, só a da fonte.']]],
      ['boticaria', [['boticaria', 'Água da fonte é de graça. O balde eu cobro. Hoje, não.']]]],
    entrega: [['priestess', 'Fechei eu mesma. É a primeira vez que ele fica onde eu deixo.'], ['rogue', 'Fez bem.'],
      ['priestess', 'Não sobrou templo para varrer. E vocês têm cara de quem apanha.'], ['dwarf', 'Todo dia. Pegue suas coisas.']],
  },
  largar: {
    quem: 'necromancer', nome: 'Hora de largar', brasas: 3, xp: 30, moedas: 20, traz: 'necromancer', alvos: { passo: 2 }, conta: () => ({}),
    pede: [['necromancer', 'Com licença. A forja acendeu, mas no fundo ninguém ficou sabendo.'], ['necromancer', 'Tem mineiro que ficou atrás dos golens. Morreu e continua picando pedra.'],
      ['dwarf', 'E você é dos que levantam defunto?'], ['necromancer', 'Dos que avisam que acabou. A Coveira confirma, se perguntarem.']],
    repete: ['A Coveira, nas Ruínas. Sem pressa. Eles já não têm.', 'Faltam os nomes. Chamar errado é falta de educação.'],
    passos: [['coveira', [['coveira', 'Mandou perguntar por ele? Educado. Irrita.'], ['coveira', 'É de confiança. Chama cada um pelo nome, e o sujeito se deita.'],
      ['coveira', 'Nome de mineiro é com o Capataz. Anão não desce sem assinar.']]],
    ['capataz', [['capataz', 'Está no livro de ponto. Entraram e não saíram.'], ['capataz', 'Não risquei nenhum. Riscar é dizer que não voltam.'],
      ['dwarf', 'Me dá o livro. Esses eu devia ter visto envelhecer.'], ['capataz', 'Devia. Leve. E traga de volta, que é o único.']]]],
    entrega: [['necromancer', 'Li um por um. Pediram desculpa pela demora e largaram as picaretas.'], ['dwarf', 'O Tonho também? Ficou me devendo um cinzel.'],
      ['necromancer', 'Disse que está na forja, para quem voltasse. Acho que é o senhor.'], ['necromancer', 'Lá embaixo acabou. Com licença, eu vou com vocês.']],
  },
  troca: {
    quem: 'paladin', nome: 'Troca de guarda', brasas: 4, xp: 30, moedas: 20, traz: 'paladin', alvos: { passo: 2 }, conta: () => ({}),
    pede: [['paladin', 'Alto. Este é o meu posto. Identifiquem-se e digam que dia é.'], ['rogue', 'Posto de quem? Ninguém te pôs aí.'],
      ['paladin', 'Ninguém me tirou. Só saio quando alguém me render.'], ['paladin', 'Perguntem ao sineiro se a estrada está segura. Eu espero. É o que faço.']],
    repete: ['Perguntem ao sineiro se a estrada está segura. Eu espero. É o que faço.', 'Falta um guarda que aceite o turno. Guarda de verdade. Com apito, de preferência.'],
    passos: [['sineiro', [['sineiro', 'Ele está ali há semanas. Levo sopa e ele pede recibo.'], ['sineiro', 'Segura está, tem golem nela. Mas render é com guarda. Eu sou de sino.']]],
      ['guarda', [['guarda', 'Render um paladino? Eu rendo. Meu turno não tem glória nem cadeira.'], ['guarda', 'Diga que pode dormir. Está no regulamento. Se não estiver, eu ponho.']]]],
    entrega: [['paladin', 'Posto passado. Fazia tempo que eu não dizia isso.'], ['dwarf', 'Quanto tempo?'], ['paladin', 'Desde que o meu companheiro ficou no dele.'],
      ['paladin', 'Conheço o caminho que a brasa aponta. Vou com vocês. De guarda.']],
  },
  // ---- Ruínas: só pedem com a praça livre ----
  ferramentas: {
    quem: 'pedreiro', nome: 'Ferramentas de morto', brasas: 1, xp: 150, moedas: 80, alvos: { bandos: 3 },
    conta: (v) => ({ bandos: Number.isInteger(v.n) && contra(v, osso) ? [v.n] : [] }),
    pede: [['pedreiro', 'Levaram minhas ferramentas. Morto voltando ao serviço, só que no meu.'], ['pedreiro', 'Foram pela estrada. Tragam a colher, o prumo e a marreta.']],
    entrega: [['pedreiro', 'Colher, prumo e marreta. A marreta veio com a mão junto.'], ['pedreiro', 'A mão eu deixei com a Coveira. Ela vai querer me cobrar.']],
  },
  sono: {
    quem: 'estalajadeiro', nome: 'Térreo sem barulho', brasas: 1, xp: 130, moedas: 70, alvos: { lutas: 3 },
    conta: (v) => ({ lutas: v.dePe && contra(v, osso) ? 1 : 0 }),
    pede: [['estalajadeiro', 'Hóspede meu não dorme. Cada um que cai na estrada faz um barulho danado.'], ['estalajadeiro', 'Três lutas com os ossos, sem ninguém cair. Gente caindo acorda gente.']],
    entrega: [['estalajadeiro', 'O hóspede do sótão dormiu. Roncou tanto que reclamaram.'], ['estalajadeiro', 'Antes a queixa era dos mortos. Isso é progresso.']],
  },
  vermelho: {
    quem: 'coveira', nome: 'O vermelho', brasas: 2, xp: 180, moedas: 100, alvos: { elites: 1 },
    conta: (v) => ({ elites: v.elites.filter(osso).length }),
    pede: [['coveira', 'Os da praça deitaram. Lá fora tem teimoso que não recebeu o recado.'], ['coveira', 'Um anda vermelho. Nunca enterrei ninguém dessa cor. Ponham no chão.'],
      ['coveira', 'Ele só dá as caras depois que vocês derrubam uns colegas dele.']],
    entrega: [['coveira', 'Deitou? Anotei: um, vermelho, sem parentes. Sem parente, sem pagamento.'], ['coveira', 'Desta vez quem paga sou eu. Não espalhe.']],
  },
  derruba: {
    quem: 'ferreira', nome: 'Fica derrubado', brasas: 2, xp: 150, moedas: 90, alvos: { quebrados: 5 },
    conta: (v) => ({ quebrados: v.feitos.quebrados ?? 0 }),
    pede: [['ferreira', 'Aço meu derruba e fica derrubado. É o que eu digo ao freguês.'], ['ferreira', 'Derrubem cinco na cabeça, ou no impacto. Quero poder repetir a frase.']],
    entrega: [['ferreira', 'Cinco no chão e nenhum reclamou. Melhor freguesia que já tive.'], ['ferreira', 'Um deixou uma fivela. Boa liga. Virou prego.']],
  },
  tonico: {
    quem: 'boticaria', nome: 'Tônico da fonte', brasas: 2, xp: 120, moedas: 70, alvos: { lutas: 2, passo: 1 },
    conta: (v) => ({ lutas: !v.feitos.pocoes && contra(v, osso) ? 1 : 0 }),
    pede: [['boticaria', 'Fiz um tônico com a flor da fonte. Falta saber se funciona ou só fede.'], ['boticaria', 'O Pedreiro prova. Ele engole qualquer coisa, se for de graça.'],
      ['boticaria', 'Enquanto isso, poupem meu estoque: duas lutas sem gastar frasco.']],
    passos: [['pedreiro', [['pedreiro', 'Tônico? Já bebi. Levantei uma fiada inteira sem sentir o braço.'], ['pedreiro', 'Diga a ela que funciona. Não diga que ainda não sinto.']]]],
    entrega: [['boticaria', 'Funciona, então. Vou cobrar como remédio.'], ['boticaria', 'E vocês não gastaram um frasco. Péssimo para o comércio. Obrigada.']],
  },
  // ---- as quatro cidades abertas para visita ----
  cerveja: {
    quem: 'capataz', nome: 'Rodada atrasada', brasas: 2, xp: 150, moedas: 90, alvos: { lutas: 2, passo: 1 },
    conta: (v) => ({ lutas: v.dePe && contra(v, goblin) ? 1 : 0 }),
    pede: [['capataz', 'Quer sentar neste salão? Traga um barril. São trinta anos de rodada atrasada.'], ['dwarf', 'Vinte e nove. Num ano eu paguei.'],
      ['capataz', 'A vila tem cerveja. Os goblins também querem. Barril furado não vale.']],
    passos: [['taverneira', [['taverneira', 'Um barril? Levem. Anoto na conta do baixinho.'], ['taverneira', 'Cuidado com os goblins. Quem cair, cai em cima do barril.']]]],
    entrega: [['capataz', 'Chegou inteiro. Mais do que se pode dizer da sua fama.'], ['capataz', 'Senta. No canto. O canto ainda é melhor que a porta.']],
  },
  subida: {
    quem: 'sineiro', nome: 'Quem vem pelo sino', brasas: 2, xp: 170, moedas: 90, alvos: { bandos: 3 },
    conta: (v) => ({ bandos: Number.isInteger(v.n) && contra(v, goblin) ? [v.n] : [] }),
    pede: [['sineiro', 'Quem sobe para cá passa pela mata, e a mata é dos goblins.'], ['sineiro', 'Limpem três bandos. Quem vier precisa chegar com as duas botas.']],
    entrega: [['sineiro', 'Ouvi passos na estrada. De bota, desta vez.'], ['sineiro', 'Ainda não chegaram. Neve. Vou tocando.']],
  },
  fermento: {
    quem: 'padeiro', nome: 'Fermento de fora', brasas: 2, xp: 140, moedas: 80, alvos: { nucleo: 6 },
    conta: (v) => ({ nucleo: v.solta ? v.feitos.nucleo ?? 0 : 0 }),
    pede: [['padeiro', 'Nada cresce aqui. Nem a massa.'], ['padeiro', 'Dizem que slime tem miolo vivo. Acertem seis no núcleo.'], ['padeiro', 'Meu pai prova. Se fizer mal, não muda nada.']],
    entrega: [['padeiro', 'Não cresceu. Mas mexeu. É a primeira novidade desta cozinha.'], ['padeiro', 'Meu pai provou e pediu para parar com as novidades.']],
  },
  chamada: {
    quem: 'porteiro', nome: 'Chamada das forjas', brasas: 2, xp: 120, moedas: 80, alvos: { passo: 5 }, conta: () => ({}),
    pede: [['porteiro', 'O guardião vai querer saber das forjas quando voltar.'], ['porteiro', 'Eu não saio da porta. Perguntem aos ferreiros, um por um.'], ['porteiro', 'A daqui eu já contei. Fria.']],
    passos: [['aprendiz', [['aprendiz', 'Acesa. Diga que não queimei nada. Quase.']]], ['ferreira', [['ferreira', 'Acesa. Diga que agora eu cobro.']]],
      ['fundidor', [['fundidor', 'Fria. Diga que a culpa é do golem.']]], ['armeira', [['armeira', 'Fria. Se ele passar aqui, que traga lenha.']]],
      ['cuteleiro', [['cuteleiro', 'Fria. Igual ontem. Igual anteontem.']]]],
    entrega: [['porteiro', 'Duas acesas, quatro frias, contando a daqui.'], ['porteiro', 'Vou anotar na porta. Assim ele vê quando chegar.']],
    tresBrasas: { // com a forja da Mina acesa, o Fundidor e a conta do Porteiro mudam
      fundidor: [['fundidor', 'Acesa. Diga que o golem voltou ao carro, e eu, ao martelo.']],
      entrega: [['porteiro', 'Três acesas, três frias, contando a daqui.'], ['porteiro', 'Vou anotar na porta. Assim ele vê quando chegar.']],
    },
  },
};

export const NO_QUADRO = 3; // quantas aparecem por vez; aceita, só uma em cada cidade
// `cidade`: em que lista ela entra; sem isso, na da vila.
export const LISTA = {
  baldes: { nome: 'Baldes atrás da forja', texto: '4 Slimes Verdes e 3 Azuis', xp: 25, moedas: 20, alvos: { verdes: 4, azuis: 3 }, conta: (v) => ({ verdes: quantos(v, 'green-slime'), azuis: quantos(v, 'blue-slime') }) },
  chao: { nome: 'Ninguém no chão', texto: '2 lutas contra 3 monstros sem ninguém cair', xp: 30, moedas: 25, alvos: { lutas: 2 }, conta: (v) => ({ lutas: v.inimigos.length === 3 && v.dePe ? 1 : 0 }) },
  golpe: { nome: 'Olho no golpe', texto: '6 aparos', xp: 30, moedas: 25, alvos: { aparos: 6 }, conta: (v) => ({ aparos: v.feitos.aparos ?? 0 }) },
  frasco: { nome: 'Sem gastar frasco', texto: '2 lutas contra 3 monstros sem poção', xp: 25, moedas: 20, alvos: { lutas: 2 }, conta: (v) => ({ lutas: v.inimigos.length === 3 && !v.feitos.pocoes ? 1 : 0 }) },
  ladroes: { nome: 'Ladrões da colheita', texto: '4 Batedores e 3 Saltadores', etapa: ETAPA_FLORESTA, xp: 45, moedas: 30, alvos: { batedores: 4, saltadores: 3 }, conta: (v) => ({ batedores: quantos(v, 'goblin-scout'), saltadores: quantos(v, 'hopper-goblin') }) },
  salto: { nome: 'No ar, não', texto: 'Cancelar 3 saltos acertando as Pernas', etapa: ETAPA_FLORESTA, xp: 35, moedas: 30, alvos: { saltos: 3 }, conta: (v) => ({ saltos: v.feitos.saltos ?? 0 }) },
  retardatarios: { cidade: 'ruinas', nome: 'Retardatários', texto: '5 Esqueletos Guerreiros e 2 Guardas do Templo', etapa: ETAPA_RUINAS, xp: 60, moedas: 35, alvos: { guerreiros: 5, guardas: 2 }, conta: (v) => ({ guerreiros: quantos(v, 'skeleton-warrior'), guardas: quantos(v, 'temple-guard') }) },
  dupla: { cidade: 'ruinas', nome: 'Turno dobrado', texto: '2 lutas contra Guerreiro e Guarda juntos', etapa: ETAPA_RUINAS, xp: 40, moedas: 25, alvos: { lutas: 2 }, conta: (v) => ({ lutas: quantos(v, 'skeleton-warrior') && quantos(v, 'temple-guard') ? 1 : 0 }) },
  'aparo-osso': { cidade: 'ruinas', nome: 'Osso no ferro', texto: '5 aparos contra esqueletos', etapa: ETAPA_RUINAS, xp: 45, moedas: 30, alvos: { aparos: 5 }, conta: (v) => ({ aparos: v.inimigos.some(osso) ? v.feitos.aparos ?? 0 : 0 }) },
  deitados: { cidade: 'ruinas', nome: 'Deitou, fica', texto: '4 esqueletos derrubados na cabeça ou no impacto', etapa: ETAPA_RUINAS, xp: 50, moedas: 30, alvos: { quebrados: 4 }, conta: (v) => ({ quebrados: v.feitos.quebrados ?? 0 }) },
  rubro: { cidade: 'ruinas', nome: 'Osso vermelho', texto: '1 Esqueleto Rubro ou Guarda Sangrento', etapa: ETAPA_RUINAS, xp: 80, moedas: 50, alvos: { elites: 1 }, conta: (v) => ({ elites: v.elites.filter(osso).length }) },
  seco: { cidade: 'ruinas', nome: 'Sem conta na tenda', texto: '2 lutas contra esqueletos sem poção', etapa: ETAPA_RUINAS, xp: 40, moedas: 25, alvos: { lutas: 2 }, conta: (v) => ({ lutas: !v.feitos.pocoes && contra(v, osso) ? 1 : 0 }) },
};

export const cidadeDaLista = (id) => LISTA[id]?.cidade ?? 'vila';

const n = (x) => (Array.isArray(x) ? x.length : x ?? 0);
export const totalDe = (m) => Object.values(m.alvos).reduce((a, b) => a + b, 0);
export const feitoDe = (m, p) => Object.entries(m.alvos).reduce((a, [k, alvo]) => a + Math.min(alvo, n(p[k])), 0);
export const cumprida = (m, p) => feitoDe(m, p) >= totalDe(m);
// O progresso `p` depois de somar `ganho`, sem passar do alvo.
export function somar(m, p, ganho) {
  const q = { ...p };
  for (const [k, alvo] of Object.entries(m.alvos)) {
    if (Array.isArray(ganho[k])) q[k] = [...new Set([...(q[k] ?? []), ...ganho[k]])].slice(0, alvo);
    else if (ganho[k]) q[k] = Math.min(alvo, (q[k] ?? 0) + ganho[k]);
  }
  return q;
}
// O progresso lido do jogo salvo: só contador que existe, dentro do alvo.
export function progressoValido(m, p) {
  const q = {}, inteiro = (x) => Number.isInteger(x) && x >= 0;
  for (const [k, alvo] of Object.entries(m.alvos)) {
    const x = p?.[k];
    if (k === 'bandos') { if (Array.isArray(x)) q[k] = [...new Set(x.filter((i) => inteiro(i) && i < 100))].slice(0, alvo); }
    else if (inteiro(x) && x > 0) q[k] = Math.min(alvo, x);
  }
  return q;
}
