# Prompts para o Gemini

Um bloco por imagem. Depois de salvar com o nome indicado, na raiz do projeto:

```bash
uv run --with pillow --with numpy --with scipy python -I ferramentas/recortar.py "$PWD"
python3 -I ferramentas/gerar_galeria.py "$PWD"
```

## Cidade 1: vila agrícola, níveis 1 a 5

- Anexar: `artes/cidades/cidade-2-niveis-06-10-ruinas.jpeg`
- Salvar como: `artes/cidades/cidade-1-niveis-01-05-vila.jpeg`

```text
Crie o cenário de uma cidade de RPG 2D, proporção 16:9, na maior resolução possível.

Use a imagem anexada como referência de estilo: mesmo traço, mesmo ângulo de câmera isométrico visto de cima, mesma escala das construções e mesmo nível de detalhe. O lugar é outro.

LUGAR
- Vila agrícola pequena e acolhedora, a primeira cidade do jogo, níveis 1 a 5.
- Manhã ensolarada, céu limpo, clima tranquilo e seguro.

CENTRO
- Praça redonda de terra batida e pedras, com um poço de pedra no meio.
- Praça ampla e vazia, para os personagens andarem.

CONSTRUÇÕES
- Casa do ancião: a maior da vila, madeira e telhado de palha, com um pequeno sino.
- Taverna e pousada: dois andares, varanda com mesas e barris, chaminé com fumaça.
- Ferreiro: oficina aberta, com forja de pedra, bigorna, armas e escudos na parede.
- Mercado: três barracas com toldos listrados, frutas, tecidos, potes e caixotes.
- Tenda do mago: tenda redonda de pano azul-escuro com estrelas douradas, frascos coloridos, cristais e ervas penduradas.
- Três casas simples de moradores.
- Celeiro vermelho com feno e um moinho de vento.

ARREDORES
- Plantações de trigo dourado, horta com abóboras e repolhos, cercas de madeira.
- Galinhas e ovelhas num cercado pequeno.
- Riacho com ponte de madeira.
- Cada construção tem a porta ou o balcão virado para a praça, à vista, com caminho livre até ele.
- Portão simples de madeira na parte de baixo, à direita, com a estrada saindo da vila.
- Ao fundo, colinas verdes e o começo da floresta.

CORES
- Verdes claros, dourado do trigo, madeira quente e telhados de palha.

NÃO INCLUIR
- Pessoas, personagens ou monstros.
- Textos, letras em placas, nomes, molduras ou botões.
```

## NPCs da vila

- Anexar: `artes/personagens-poses-animacao.jpeg`
- Salvar como: `artes/npcs-vila.jpeg`

```text
Crie uma folha de personagens para um RPG 2D, proporção 16:9, na maior resolução possível.

Use a imagem anexada só como referência de estilo: mesmo traço, mesmas proporções de corpo e mesma escala. Os personagens são outros, moradores de uma vila agrícola medieval.

GRADE
- 2 linhas de altura igual e 4 colunas de largura igual: 8 células, um personagem diferente em cada.
- Um único desenho por célula, de corpo inteiro, em pé, centralizado, sem encostar no vizinho nem na borda.
- Espaço vazio largo entre as células. Mesma linha do chão em cada linha.

PERSONAGENS
- 1: ancião da vila, barba branca longa, manto simples e bengala.
- 2: taverneira de meia-idade, avental, mangas dobradas e uma caneca na mão.
- 3: aprendiz de ferreiro jovem e forte, humano, avental de couro, luvas e um martelo pequeno.
- 4: mercadora com chapéu largo, bolsa de moedas e uma cesta de frutas.
- 5: maga idosa da tenda, túnica azul-escura com estrelas douradas e um frasco brilhante na mão.
- 6: guarda do portão, capacete simples, gibão acolchoado e lança.
- 7: camponês com chapéu de palha e forcado.
- 8: menina camponesa de vestido simples, segurando uma galinha.

ESTILO
- Desenho de fantasia com contorno escuro e sombreado suave, igual à imagem anexada.
- Em vista de três quartos, virados para a DIREITA, com expressão amigável.
- Corpos opacos.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem.
- Sem sombra no chão, sem linhas de grade, sem textos, sem nomes e sem números.
- Nada de rosa ou magenta nos personagens.
```

## Mapa-múndi

- Anexar: `artes/mapa-mundi-rascunho.jpeg` e `artes/cidades/cidade-2-niveis-06-10-ruinas.jpeg`
- Salvar como: `artes/mapa-mundi.jpeg`

```text
Crie o mapa-múndi de um RPG 2D, visto de cima, proporção 16:9, na maior resolução possível.

A primeira imagem anexada é o rascunho da posição de tudo. Mantenha exatamente o mesmo contorno do continente, as mesmas seis regiões nos mesmos lugares e as mesmas estradas.
A segunda imagem anexada é a referência de estilo: mesmo traço, contorno escuro e sombreado suave.

REGIÕES
- Embaixo, à esquerda: vale verde com trigo, plantações, um riacho e bosques pequenos.
- Em cima, à esquerda: floresta escura com ruínas de pedra e colunas quebradas.
- Em cima, no centro: serra de rocha marrom com entradas de mina, trilhos e guindastes de madeira.
- Em cima, à direita: montanhas altas cobertas de neve, pinheiros e um lago congelado.
- Embaixo, à direita: terras arcanas em violeta azulado, com cristais e torres finas.
- No centro: um vulcão enorme, o maior elemento do mapa, com lava escorrendo e terra queimada ao redor.
- Em volta de tudo: mar azul com ondas desenhadas.

DETALHES
- Árvores, montanhas e pedras pequenas, em escala de mapa.
- Estradas de terra claras e fáceis de ver, ligando as regiões como no rascunho.
- Nos cruzamentos e pontos finais das estradas, deixe um espaço circular vazio: o jogo coloca as cidades ali.
- No vale verde, deixe bastante chão aberto entre as árvores, para os personagens andarem.
- Todas as regiões bem iluminadas, sem névoa.

NÃO INCLUIR
- Cidades, castelos, pessoas, personagens ou monstros.
- Textos, nomes, letras, rosa dos ventos, moldura, pergaminho ou botões.
```

## Campo de batalha: estrada das plantações

- Anexar: `artes/batalhas/batalha-1-niveis-01-05-vila.jpeg`
- Salvar como: `artes/batalhas/batalha-1b-estrada.jpeg`

```text
Crie um cenário de batalha para um RPG 2D, proporção 16:9, na maior resolução possível.

Use a imagem anexada como referência de estilo: mesmo traço, mesmo ângulo de câmera visto de cima, mesma escala das árvores, cercas e pedras. O lugar é outro, na mesma região.

LUGAR
- Estrada larga de terra que sai da vila e atravessa as plantações.
- Trigo dourado dos dois lados, espantalho, carroça tombada e sacos de grãos espalhados perto da borda.
- Um moinho de vento ao fundo e o começo da floresta no alto.

ESPAÇO DE JOGO
- O centro da imagem é chão livre e plano, ocupando pelo menos 60% da largura e 60% da altura.
- Nada de pedras, árvores ou objetos dentro dessa área livre.
- Os detalhes ficam só nas bordas.
- O caminho entra pela esquerda e continua pela direita.

CORES
- Dourado do trigo, terra clara e verdes quentes.
- Luz de dia, neutra: o jogo escurece a imagem quando for noite.

NÃO INCLUIR
- Pessoas, personagens ou monstros.
- Textos, letras em placas, grades, molduras ou botões.
```

## Campo de batalha: beira do riacho

- Anexar: `artes/batalhas/batalha-1-niveis-01-05-vila.jpeg`
- Salvar como: `artes/batalhas/batalha-1c-riacho.jpeg`

```text
Crie um cenário de batalha para um RPG 2D, proporção 16:9, na maior resolução possível.

Use a imagem anexada como referência de estilo: mesmo traço, mesmo ângulo de câmera visto de cima, mesma escala das árvores, cercas e pedras. O lugar é outro, na mesma região.

LUGAR
- Margem larga e plana de um riacho de água limpa, que corre pelo alto da imagem.
- Ponte de madeira quebrada, pedras com musgo, juncos e um barco pequeno encalhado, tudo perto das bordas.
- Árvores altas do outro lado da água.

ESPAÇO DE JOGO
- O centro da imagem é chão livre e plano, ocupando pelo menos 60% da largura e 60% da altura.
- Nada de pedras, árvores ou objetos dentro dessa área livre.
- Os detalhes ficam só nas bordas.
- O caminho entra pela esquerda e continua pela direita.

CORES
- Azul da água, verdes úmidos e terra marrom.
- Luz de dia, neutra: o jogo escurece a imagem quando for noite.

NÃO INCLUIR
- Pessoas, personagens ou monstros.
- Textos, letras em placas, grades, molduras ou botões.
```

## Campo de batalha: clareira do Slime Vermelho

- Anexar: `artes/batalhas/batalha-1-niveis-01-05-vila.jpeg`
- Salvar como: `artes/batalhas/batalha-1d-clareira.jpeg`

```text
Crie um cenário de batalha para um RPG 2D, proporção 16:9, na maior resolução possível.

Use a imagem anexada como referência de estilo: mesmo traço, mesmo ângulo de câmera visto de cima, mesma escala das árvores, cercas e pedras. O lugar é outro, na mesma região.

LUGAR
- Clareira redonda dentro da floresta, a toca do primeiro chefe.
- Grama queimada e rachada, com poças pequenas de gosma vermelha e brasas só nas bordas.
- Troncos caídos e chamuscados em volta, árvores escuras e fechadas ao fundo.
- Uma bigorna velha, meio derretida, perto da borda de cima.

ESPAÇO DE JOGO
- O centro da imagem é chão livre e plano, ocupando pelo menos 60% da largura e 60% da altura.
- Nada de pedras, árvores ou objetos dentro dessa área livre.
- Os detalhes ficam só nas bordas.
- O caminho entra pela esquerda e continua pela direita.

CORES
- Terra escura, verdes apagados e pontos de laranja das brasas. O chão do centro é marrom acinzentado, sem laranja.
- Luz de dia, neutra: o jogo escurece a imagem quando for noite.

NÃO INCLUIR
- Pessoas, personagens ou monstros.
- Textos, letras em placas, grades, molduras ou botões.
```

## Campo de batalha: estrada da floresta (fase 2)

- Anexar: `artes/batalhas/batalha-1-niveis-01-05-vila.jpeg`
- Salvar como: `artes/batalhas/batalha-1e-floresta.jpeg`

```text
Crie um cenário de batalha para um RPG 2D, proporção 16:9, na maior resolução possível.

Use a imagem anexada como referência de estilo: mesmo traço, mesmo ângulo de câmera visto de cima, mesma escala das árvores, cercas e pedras. O lugar é outro, na mesma região.

LUGAR
- Estrada de terra que atravessa uma floresta fechada e antiga, longe da vila.
- Carvalhos e pinheiros altos ao fundo e nos lados, com raízes, samambaias, cogumelos e troncos caídos com musgo.
- Sinais de saque dos goblins, só nas bordas: uma carroça tombada, sacos de grãos rasgados, caixotes quebrados e uma cerca de estacas pontudas malfeita.

ESPAÇO DE JOGO
- O centro da imagem é chão livre e plano, ocupando pelo menos 60% da largura e 60% da altura.
- Nada de pedras, árvores ou objetos dentro dessa área livre.
- Os detalhes ficam só nas bordas.
- O caminho entra pela esquerda e continua pela direita.

CORES
- Verdes profundos, terra marrom e feixes suaves de luz entre as copas.
- Luz de dia, neutra: o jogo escurece a imagem quando for noite.

NÃO INCLUIR
- Pessoas, personagens ou monstros.
- Textos, letras em placas, grades, molduras ou botões.
```

## Armas da segunda mão e de duas mãos (0.6.0)

- Anexar: `artes/armas-progressao-nivel-1-a-30.jpeg`
- Salvar como: `artes/armas-segunda-mao.jpeg`

```text
Crie uma folha de itens para um RPG 2D, proporção 16:9, na maior resolução possível.

A imagem anexada mostra as armas do jogo. Use exatamente o mesmo traço: contorno escuro, sombreado suave, luz vinda de cima à esquerda e os mesmos materiais.

GRADE
- 10 itens, em 2 linhas de 5. Um único item por célula, inteiro, centralizado, sem encostar no vizinho nem na borda.
- Só os objetos: sem personagem e sem mãos.

LINHA 1, da esquerda para a direita
- Escudo de aço: médio, em forma de brasão, madeira escura com borda e centro de aço. De frente.
- Escudo ornado: mesma forma, maior e mais rico, aço polido com filetes de ouro e uma gema laranja no centro. De frente.
- Adaga gasta: lâmina curta e riscada, cabo de couro velho.
- Adaga de aço: lâmina curta de aço limpo, guarda de bronze e cabo de couro trançado.
- Espadão de duas mãos: lâmina larga e muito longa de aço, guarda larga e cabo comprido para duas mãos.

LINHA 2, da esquerda para a direita
- Varinha de galho: curta e fina, de madeira torcida, com a ponta em espiral.
- Varinha de cristal: curta, de madeira escura com anéis de prata e um pequeno cristal azul na ponta.
- Orbe: esfera de vidro azul com luz girando por dentro, presa numa pequena garra de prata. De frente.
- Livro de magia: fechado, em pé, capa de couro roxo com cantos e fecho de metal e uma estrela dourada na capa. Sem letras.
- Martelo de guerra de duas mãos: cabeça enorme de pedra e ferro e cabo muito comprido enrolado em couro.

POSIÇÃO
- Adagas, varinhas, espadão e martelo na diagonal, com a ponta ou a cabeça para o canto SUPERIOR DIREITO, como na imagem anexada.
- Escudos, orbe e livro retos, de frente.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem.
- Sem sombra no chão, sem linhas de grade, sem textos e sem números. Nada de rosa ou magenta nos itens.
```

## Golpe: Ladino com adaga

- Anexar: `artes/golpe-rogue.jpeg` e `artes/personagens-poses-animacao.jpeg`
- Salvar como: `artes/golpe-rogue-adaga.jpeg`

```text
Crie uma folha de sprites para um RPG 2D, proporção 16:9, na maior resolução possível.

A primeira imagem anexada mostra o formato que eu quero: mesma disposição dos quadros, mesmo traço, mesmo tamanho de personagem e mesmo fundo.
O personagem é o Ladino encapuzado das duas imagens. Mantenha exatamente o mesmo rosto, máscara, capuz, roupa e proporções.

ARMAS
- Uma adaga em cada mão, nos 6 quadros.
- O arco fica preso nas costas, junto da aljava. Ele não segura o arco em nenhum quadro.

GRADE
- 6 quadros, na mesma disposição da primeira imagem.
- Um único desenho por célula, inteiro, centralizado, sem encostar no vizinho nem na borda.
- Mesmo tamanho de personagem e mesma linha do chão em todos os quadros.

QUADROS
- Quadro 1: em guarda, joelhos flexionados, adagas à frente.
- Quadro 2: agachado, corpo recuado, preparando o bote.
- Quadro 3: impulso para a DIREITA, corpo inclinado e baixo.
- Quadro 4: primeiro corte, com a adaga da frente, de baixo para cima.
- Quadro 5: segundo corte, com a outra adaga, cruzando de cima para baixo. É o auge do golpe.
- Quadro 6: voltando para a guarda.

ESTILO
- Desenho de fantasia com contorno escuro e sombreado suave, igual às imagens anexadas.
- Virado para a direita, em vista de três quartos.
- Rastro das lâminas curto, branco azulado, com borda definida e dentro da própria célula.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem.
- Sem sombra no chão, sem grade, sem linhas, sem textos e sem números.
- Nada de rosa ou magenta no personagem nem nos efeitos.
```

## Ações: slimes, níveis 1 a 5

- Anexar: `artes/inimigos-nivel-01-10.jpeg` e `artes/acoes-inimigos-nivel-01-10.jpeg`
- Salvar como: `artes/acoes-inimigos-slimes.jpeg`

```text
Crie uma folha de sprites para um RPG 2D, proporção 16:9, na maior resolução possível.

A primeira imagem anexada mostra os personagens. Use só os três slimes. Mantenha exatamente o mesmo desenho, cores e proporções.
A segunda imagem anexada mostra o formato que eu quero: mesma disposição, mesmo traço e mesmo fundo.

GRADE
- 3 linhas de altura igual e 5 colunas de largura igual.
- Uma linha por personagem, sempre o mesmo personagem na linha inteira.
- Um único desenho por célula, inteiro, centralizado, sem encostar no vizinho nem na borda.
- Deixe espaço vazio largo entre as células. Respingos e rastros não podem invadir a célula ao lado.
- Mesmo tamanho de personagem e mesma linha do chão nas 5 colunas.

LINHAS
- Linha 1: Slime Verde. Gelatina verde de olhos bravos. Ataca se esticando num bote para a frente. Derrotado vira uma poça verde.
- Linha 2: Slime Azul. Mesma forma, em azul. Ataca com um bote mais alto, de boca aberta. Derrotado vira uma poça azul.
- Linha 3: Slime Vermelho. Mesma forma, em vermelho, com brasas por dentro. Prepara o ataque inchando e brilhando em laranja; ataca cuspindo uma bola de fogo curta. Derrotado vira uma poça vermelha com brasas apagando.

COLUNAS
- Coluna 1: parado, em guarda.
- Coluna 2: recebendo dano, corpo jogado para trás, expressão de dor.
- Coluna 3: preparando o ataque, corpo achatado como mola.
- Coluna 4: no auge do ataque, golpeando para a ESQUERDA.
- Coluna 5: derrotado, desfeito em poça no chão.

ESTILO
- Desenho de fantasia com contorno escuro e sombreado suave, igual às imagens anexadas.
- Todos virados para a esquerda, em vista de três quartos.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem.
- Sem sombra no chão, sem grade, sem linhas, sem textos, sem nomes e sem números.
- Nada de rosa ou magenta nos personagens nem nos efeitos.
- Corpos opacos: nada de transparência que deixe o fundo aparecer.
- Brilhos e rastros com borda definida, sem névoa se misturando ao fundo.
```

## Ações: goblins Saltador e Mago (fase 2)

- Anexar: `artes/inimigos-nivel-01-10.jpeg` e `artes/acoes-inimigos-nivel-01-10.jpeg`
- Salvar como: `artes/acoes-inimigos-goblins.jpeg`

```text
Crie uma folha de sprites para um RPG 2D, proporção 16:9, na maior resolução possível.

A primeira imagem anexada mostra os personagens. Use só o HOPPER GOBLIN e o GOBLIN MAGE. Mantenha exatamente o mesmo desenho, roupas, cores e proporções.
A segunda imagem anexada mostra o formato que eu quero: mesma disposição, mesmo traço e mesmo fundo.

GRADE
- 2 linhas de altura igual e 5 colunas de largura igual: 10 células.
- Uma linha por personagem, sempre o mesmo personagem na linha inteira.
- Um único desenho por célula, inteiro, centralizado, sem encostar no vizinho nem na borda.
- Espaço vazio largo entre as células. Armas, efeitos e rastros não podem invadir a célula ao lado.
- Mesmo tamanho de personagem e mesma linha do chão nas 5 colunas.

LINHAS
- Linha 1: Goblin Saltador, com molas nos pés e uma faca curva em cada mão. Prepara o ataque agachado, com as molas comprimidas; ataca num salto, com as duas facas cortando para a esquerda.
- Linha 2: Goblin Mago, com capuz verde, capa e cajado de galho com cristal. Prepara o ataque erguendo o cajado, com uma brasa laranja acesa na ponta; ataca apontando o cajado para a esquerda, com uma chama laranja curta saindo dele.

COLUNAS
- Coluna 1: parado, em guarda.
- Coluna 2: recebendo dano, corpo jogado para trás, expressão de dor.
- Coluna 3: preparando o ataque.
- Coluna 4: no auge do ataque, golpeando para a ESQUERDA.
- Coluna 5: derrotado, caído no chão, com a arma ao lado.

ESTILO
- Desenho de fantasia com contorno escuro e sombreado suave, igual às imagens anexadas.
- Todos virados para a esquerda, em vista de três quartos.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem.
- Sem sombra no chão, sem grade, sem linhas, sem textos, sem nomes e sem números.
- Nada de rosa ou magenta nos personagens nem nos efeitos.
- Corpos opacos: nada de transparência que deixe o fundo aparecer.
```

## Ações: orcs, níveis 11 a 20

- Anexar: `artes/inimigos-nivel-11-20.jpeg` e `artes/acoes-inimigos-nivel-01-10.jpeg`
- Salvar como: `artes/acoes-inimigos-orcs.jpeg`

```text
Crie uma folha de sprites para um RPG 2D, proporção 16:9, na maior resolução possível.

A primeira imagem anexada mostra os personagens. Mantenha exatamente o mesmo desenho, cores, armas e proporções.
A segunda imagem anexada mostra o formato que eu quero: mesma disposição, mesmo traço e mesmo fundo.

GRADE
- 2 linhas de altura igual e 5 colunas de largura igual.
- Uma linha por personagem, sempre o mesmo personagem na linha inteira.
- Um único desenho por célula, inteiro, centralizado, sem encostar no vizinho nem na borda.
- Deixe espaço vazio largo entre as células. Armas e rastros não podem invadir a célula ao lado.
- Mesmo tamanho de personagem e mesma linha do chão nas 5 colunas.

LINHAS
- Linha 1: Orc Berserker. Dois machados, pintura de guerra vermelha. Ataca com os dois machados ao mesmo tempo. Caído com os machados ao lado.
- Linha 2: Orc Shaman. Cajado com caveira e penas, manto de peles. Ergue o cajado e ataca lançando energia verde curta. Caído com o cajado ao lado.

COLUNAS
- Coluna 1: parado, em guarda.
- Coluna 2: recebendo dano, corpo jogado para trás, expressão de dor.
- Coluna 3: preparando o ataque.
- Coluna 4: no auge do ataque, golpeando para a ESQUERDA.
- Coluna 5: derrotado, caído no chão.

ESTILO
- Desenho de fantasia com contorno escuro e sombreado suave, igual às imagens anexadas.
- Todos virados para a esquerda, em vista de três quartos.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem.
- Sem sombra no chão, sem grade, sem linhas, sem textos, sem nomes e sem números.
- Nada de rosa ou magenta nos personagens nem nos efeitos.
- Brilhos e rastros com borda definida, sem névoa se misturando ao fundo.
```

## Ações: golens, níveis 11 a 20

- Anexar: `artes/inimigos-nivel-11-20.jpeg` e `artes/acoes-inimigos-nivel-01-10.jpeg`
- Salvar como: `artes/acoes-inimigos-golens.jpeg`

```text
Crie uma folha de sprites para um RPG 2D, proporção 16:9, na maior resolução possível.

A primeira imagem anexada mostra os personagens. Mantenha exatamente o mesmo desenho, cores, armas e proporções.
A segunda imagem anexada mostra o formato que eu quero: mesma disposição, mesmo traço e mesmo fundo.

GRADE
- 3 linhas de altura igual e 5 colunas de largura igual.
- Uma linha por personagem, sempre o mesmo personagem na linha inteira.
- Um único desenho por célula, inteiro, centralizado, sem encostar no vizinho nem na borda.
- Deixe espaço vazio largo entre as células. Armas e rastros não podem invadir a célula ao lado.
- Mesmo tamanho de personagem e mesma linha do chão nas 5 colunas.

LINHAS
- Linha 1: Stone Golem. Pedra com runas amarelas. Ergue os punhos e dá um soco pesado. Derrotado vira um monte de pedras com as runas apagadas.
- Linha 2: Moss Golem. Pedra com musgo, cipós e runas verdes. Ataca com o braço envolto em cipós. Derrotado vira pedras cobertas de musgo.
- Linha 3: Iron Golem. Armadura de ferro com detalhes em laranja. Ataca com um soco de metal. Derrotado fica desmontado, com o visor apagado.

COLUNAS
- Coluna 1: parado, em guarda.
- Coluna 2: recebendo dano, corpo jogado para trás, expressão de dor.
- Coluna 3: preparando o ataque.
- Coluna 4: no auge do ataque, golpeando para a ESQUERDA.
- Coluna 5: derrotado, caído no chão.

ESTILO
- Desenho de fantasia com contorno escuro e sombreado suave, igual às imagens anexadas.
- Todos virados para a esquerda, em vista de três quartos.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem.
- Sem sombra no chão, sem grade, sem linhas, sem textos, sem nomes e sem números.
- Nada de rosa ou magenta nos personagens nem nos efeitos.
- Brilhos e rastros com borda definida, sem névoa se misturando ao fundo.
```

## Ações: espectros, níveis 11 a 20

- Anexar: `artes/inimigos-nivel-11-20.jpeg` e `artes/acoes-inimigos-nivel-01-10.jpeg`
- Salvar como: `artes/acoes-inimigos-espectros.jpeg`

```text
Crie uma folha de sprites para um RPG 2D, proporção 16:9, na maior resolução possível.

A primeira imagem anexada mostra os personagens. Mantenha exatamente o mesmo desenho, cores, armas e proporções.
A segunda imagem anexada mostra o formato que eu quero: mesma disposição, mesmo traço e mesmo fundo.

GRADE
- 3 linhas de altura igual e 5 colunas de largura igual.
- Uma linha por personagem, sempre o mesmo personagem na linha inteira.
- Um único desenho por célula, inteiro, centralizado, sem encostar no vizinho nem na borda.
- Deixe espaço vazio largo entre as células. Armas e rastros não podem invadir a célula ao lado.
- Mesmo tamanho de personagem e mesma linha do chão nas 5 colunas.

LINHAS
- Linha 1: Ghost Wraith. Manto azul com capuz e olhos claros, flutuando. Ataca com as garras. Derrotado vira um manto vazio no chão.
- Linha 2: Banshee. Mulher fantasma em lilás azulado, cabelo esvoaçante. Puxa o ar e ataca com um grito em ondas azuis curtas. Derrotada cai desfeita em tecido.
- Linha 3: Shadow Stalker. Criatura de sombra quase preta, olhos vermelhos. Ataca com as garras. Derrotado vira uma poça de sombra.

COLUNAS
- Coluna 1: parado, em guarda.
- Coluna 2: recebendo dano, corpo jogado para trás, expressão de dor.
- Coluna 3: preparando o ataque.
- Coluna 4: no auge do ataque, golpeando para a ESQUERDA.
- Coluna 5: derrotado, caído no chão.

ESTILO
- Desenho de fantasia com contorno escuro e sombreado suave, igual às imagens anexadas.
- Todos virados para a esquerda, em vista de três quartos.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem.
- Sem sombra no chão, sem grade, sem linhas, sem textos, sem nomes e sem números.
- Nada de rosa ou magenta nos personagens nem nos efeitos.
- Brilhos e rastros com borda definida, sem névoa se misturando ao fundo.
- Onde houver roxo, use violeta escuro azulado, bem diferente do magenta do fundo.
- Corpos opacos: nada de transparência que deixe o fundo aparecer.
```

## Ações: cavaleiros sombrios, níveis 21 a 30

- Anexar: `artes/inimigos-nivel-21-30.jpeg` e `artes/acoes-inimigos-nivel-01-10.jpeg`
- Salvar como: `artes/acoes-inimigos-cavaleiros.jpeg`

```text
Crie uma folha de sprites para um RPG 2D, proporção 16:9, na maior resolução possível.

A primeira imagem anexada mostra os personagens. Mantenha exatamente o mesmo desenho, cores, armas e proporções.
A segunda imagem anexada mostra o formato que eu quero: mesma disposição, mesmo traço e mesmo fundo.

GRADE
- 3 linhas de altura igual e 5 colunas de largura igual.
- Uma linha por personagem, sempre o mesmo personagem na linha inteira.
- Um único desenho por célula, inteiro, centralizado, sem encostar no vizinho nem na borda.
- Deixe espaço vazio largo entre as células. Armas e rastros não podem invadir a célula ao lado.
- Mesmo tamanho de personagem e mesma linha do chão nas 5 colunas.

LINHAS
- Linha 1: Dark Knight. Armadura negra com chifres e espada grande. Ataca com um corte de espada. Caído com a espada ao lado.
- Linha 2: Dark Paladin. Armadura negra, maça com espinhos e escudo. Ataca com a maça. Caído com a maça e o escudo ao lado.
- Linha 3: Death Reaper. Capuz preto, ossos na armadura e foice grande. Ataca com um corte largo de foice, dentro da própria célula. Caído com a foice ao lado.

COLUNAS
- Coluna 1: parado, em guarda.
- Coluna 2: recebendo dano, corpo jogado para trás, expressão de dor.
- Coluna 3: preparando o ataque.
- Coluna 4: no auge do ataque, golpeando para a ESQUERDA.
- Coluna 5: derrotado, caído no chão.

ESTILO
- Desenho de fantasia com contorno escuro e sombreado suave, igual às imagens anexadas.
- Todos virados para a esquerda, em vista de três quartos.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem.
- Sem sombra no chão, sem grade, sem linhas, sem textos, sem nomes e sem números.
- Nada de rosa ou magenta nos personagens nem nos efeitos.
- Brilhos e rastros com borda definida, sem névoa se misturando ao fundo.
- Onde houver roxo, use violeta escuro azulado, bem diferente do magenta do fundo.
```

## Ações: elementais de fogo, níveis 21 a 30

- Anexar: `artes/inimigos-nivel-21-30.jpeg` e `artes/acoes-inimigos-nivel-01-10.jpeg`
- Salvar como: `artes/acoes-inimigos-fogo.jpeg`

```text
Crie uma folha de sprites para um RPG 2D, proporção 16:9, na maior resolução possível.

A primeira imagem anexada mostra os personagens. Mantenha exatamente o mesmo desenho, cores, armas e proporções.
A segunda imagem anexada mostra o formato que eu quero: mesma disposição, mesmo traço e mesmo fundo.

GRADE
- 3 linhas de altura igual e 5 colunas de largura igual.
- Uma linha por personagem, sempre o mesmo personagem na linha inteira.
- Um único desenho por célula, inteiro, centralizado, sem encostar no vizinho nem na borda.
- Deixe espaço vazio largo entre as células. Armas e rastros não podem invadir a célula ao lado.
- Mesmo tamanho de personagem e mesma linha do chão nas 5 colunas.

LINHAS
- Linha 1: Fire Elemental. Corpo de chamas laranja. Ataca com um golpe de garra em chamas. Derrotado vira brasas e cinzas.
- Linha 2: Magma Elemental. Rocha escura com lava nas rachaduras. Ataca com um soco de rocha. Derrotado vira pedras com a lava apagando.
- Linha 3: Blue Flame Elemental. Corpo de chamas azuis. Ataca com um golpe de garra em chamas azuis. Derrotado vira brasas azuis.

COLUNAS
- Coluna 1: parado, em guarda.
- Coluna 2: recebendo dano, corpo jogado para trás, expressão de dor.
- Coluna 3: preparando o ataque.
- Coluna 4: no auge do ataque, golpeando para a ESQUERDA.
- Coluna 5: derrotado, caído no chão.

ESTILO
- Desenho de fantasia com contorno escuro e sombreado suave, igual às imagens anexadas.
- Todos virados para a esquerda, em vista de três quartos.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem.
- Sem sombra no chão, sem grade, sem linhas, sem textos, sem nomes e sem números.
- Nada de rosa ou magenta nos personagens nem nos efeitos.
- Brilhos e rastros com borda definida, sem névoa se misturando ao fundo.
```

## Ações: elementais de gelo, níveis 21 a 30

- Anexar: `artes/inimigos-nivel-21-30.jpeg` e `artes/acoes-inimigos-nivel-01-10.jpeg`
- Salvar como: `artes/acoes-inimigos-gelo.jpeg`

```text
Crie uma folha de sprites para um RPG 2D, proporção 16:9, na maior resolução possível.

A primeira imagem anexada mostra os personagens. Mantenha exatamente o mesmo desenho, cores, armas e proporções.
A segunda imagem anexada mostra o formato que eu quero: mesma disposição, mesmo traço e mesmo fundo.

GRADE
- 3 linhas de altura igual e 5 colunas de largura igual.
- Uma linha por personagem, sempre o mesmo personagem na linha inteira.
- Um único desenho por célula, inteiro, centralizado, sem encostar no vizinho nem na borda.
- Deixe espaço vazio largo entre as células. Armas e rastros não podem invadir a célula ao lado.
- Mesmo tamanho de personagem e mesma linha do chão nas 5 colunas.

LINHAS
- Linha 1: Ice Elemental. Corpo de cristais de gelo pontudos. Ataca com as garras de gelo. Derrotado vira cristais quebrados.
- Linha 2: Frost Mage Elemental. Figura esguia de gelo com manto e duas esferas azuis. Junta as esferas e ataca com uma rajada curta de gelo. Derrotada vira manto e cristais no chão.
- Linha 3: Glacier Golem. Golem de blocos de gelo. Ataca com um soco pesado. Derrotado vira um monte de blocos de gelo.

COLUNAS
- Coluna 1: parado, em guarda.
- Coluna 2: recebendo dano, corpo jogado para trás, expressão de dor.
- Coluna 3: preparando o ataque.
- Coluna 4: no auge do ataque, golpeando para a ESQUERDA.
- Coluna 5: derrotado, caído no chão.

ESTILO
- Desenho de fantasia com contorno escuro e sombreado suave, igual às imagens anexadas.
- Todos virados para a esquerda, em vista de três quartos.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem.
- Sem sombra no chão, sem grade, sem linhas, sem textos, sem nomes e sem números.
- Nada de rosa ou magenta nos personagens nem nos efeitos.
- Brilhos e rastros com borda definida, sem névoa se misturando ao fundo.
```

## Golpes dos slimes, versão 0.4.0 (três folhas, uma por slime)

- Anexar em cada pedido: `artes/inimigos-nivel-01-10.jpeg`
- Salvar como: `artes/golpes-slime-verde.png`, `artes/golpes-slime-azul.png` e `artes/golpes-slime-vermelho.png`

### Slime Verde

```text
Crie uma folha de sprites para um RPG 2D, proporção 16:9, na maior resolução possível.

A imagem anexada mostra os personagens. Use só o Slime Verde. Mantenha exatamente o mesmo desenho, cores e proporções.

GRADE
- 2 linhas de altura igual e 3 colunas de largura igual: 6 células.
- O mesmo personagem nas 6 células, um único desenho por célula, inteiro e centralizado.
- Espaço vazio largo entre as células. Nada encosta no vizinho nem na borda.
- Mesmo tamanho de corpo e mesma linha do chão nas 6 células.

CÉLULAS
- 1: parado, em guarda, olhos bravos.
- 2: recebendo dano, corpo jogado para trás, expressão de dor.
- 3: bochechas muito inchadas, boca fechada, prestes a cuspir.
- 4: cuspindo, corpo esticado para a esquerda, boca aberta com ácido verde-amarelo escorrendo. Sem o jato.
- 5: um braço de gosma grosso erguido para trás, como um chicote armado.
- 6: corpo inclinado para a esquerda com força, no fim da chicotada, sem o braço.

ESTILO
- Desenho de fantasia com contorno escuro e sombreado suave, igual à imagem anexada.
- Virado para a ESQUERDA, em vista de três quartos.
- Corpo opaco: nada de transparência que deixe o fundo aparecer.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem.
- Sem sombra no chão, sem linhas de grade, sem textos e sem números.
- Nada de rosa ou magenta no personagem.
```

### Slime Azul

```text
Crie uma folha de sprites para um RPG 2D, proporção 16:9, na maior resolução possível.

A imagem anexada mostra os personagens. Use só o Slime Azul. Mantenha exatamente o mesmo desenho, cores e proporções.

GRADE
- 2 linhas de altura igual e 3 colunas de largura igual: 6 células.
- O mesmo personagem nas 6 células, um único desenho por célula, inteiro e centralizado.
- Espaço vazio largo entre as células. Nada encosta no vizinho nem na borda.
- Mesmo tamanho de corpo e mesma linha do chão nas 6 células.

CÉLULAS
- 1: parado, em guarda, olhos bravos.
- 2: recebendo dano, corpo jogado para trás, expressão de dor.
- 3: erguendo acima da cabeça um martelo enorme, feito da própria gosma azul e ligado ao corpo.
- 4: batendo esse martelo de gosma no chão, à esquerda dele.
- 5: boca gigante aberta para a esquerda, dentes de gosma, pronto para engolir alguém.
- 6: barriga redonda e muito cheia, boca fechada, cara satisfeita. Sem ninguém visível dentro.

ESTILO
- Desenho de fantasia com contorno escuro e sombreado suave, igual à imagem anexada.
- Virado para a ESQUERDA, em vista de três quartos.
- Corpo opaco: nada de transparência que deixe o fundo aparecer.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem.
- Sem sombra no chão, sem linhas de grade, sem textos e sem números.
- Nada de rosa ou magenta no personagem.
```

### Slime Vermelho

```text
Crie uma folha de sprites para um RPG 2D, proporção 16:9, na maior resolução possível.

A imagem anexada mostra os personagens. Use só o Slime Vermelho. Mantenha exatamente o mesmo desenho, cores e proporções.

GRADE
- 2 linhas de altura igual e 3 colunas de largura igual: 6 células.
- O mesmo personagem nas 6 células, um único desenho por célula, inteiro e centralizado.
- Espaço vazio largo entre as células. Nada encosta no vizinho nem na borda.
- Mesmo tamanho de corpo e mesma linha do chão nas 6 células.

CÉLULAS
- 1: parado, em guarda, com brasas por dentro.
- 2: recebendo dano, corpo jogado para trás, expressão de dor.
- 3: inchando e brilhando em laranja, prestes a cuspir fogo.
- 4: cuspindo fogo, boca aberta para a esquerda, com brasas na boca. Sem o jato.
- 5: erguendo um punho enorme de magma, ligado ao corpo por um braço grosso.
- 6: dois braços de magma erguidos para o céu, brasas saltando do topo do corpo.

ESTILO
- Desenho de fantasia com contorno escuro e sombreado suave, igual à imagem anexada.
- Virado para a ESQUERDA, em vista de três quartos.
- Corpo opaco: nada de transparência que deixe o fundo aparecer.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem.
- Sem sombra no chão, sem linhas de grade, sem textos e sem números.
- Nada de rosa ou magenta no personagem.
```

## Efeitos dos golpes dos slimes (0.4.0)

Na mesma conversa dos slimes, para manter o estilo. O recorte é de `ferramentas/recortar_golpes.py`.

### Efeitos: ácido

```text
Crie uma folha só de EFEITOS de golpe, sem nenhum personagem, em 16:9 e na maior resolução possível, para combinar com o Slime Verde desta conversa.

GRADE: 2 linhas de altura igual e 4 colunas de largura igual, 8 células.

- Linha 1: animação em 4 quadros de um jato de cuspe ácido verde-amarelo voando para a ESQUERDA. Massa de ácido comprida com a ponta grossa à esquerda, cauda escorrendo e gotas atrás. O formato ondula de um quadro para o outro. Mesmo tamanho nos 4.
- Linha 2: animação em 4 quadros do ácido estourando ao acertar: 1 impacto pequeno, 2 explosão grande de respingos, 3 respingos caindo com vapor verde, 4 poça borbulhando no chão.

ESTILO
- Mesmo desenho de fantasia das folhas dos slimes desta conversa: contorno escuro, sombreado suave, brilho de gosma.
- Corpo opaco, nada de transparência que deixe o fundo aparecer.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem. Espaço vazio largo entre as células, nada encosta no vizinho nem na borda.
- Sem personagem, sem rosto, sem textos, sem números, sem linhas de grade, sem sombra no chão. Nada de rosa ou magenta nos efeitos.
```

### Efeitos: gosma azul, punho de magma e brasa

```text
Crie outra folha só de EFEITOS de golpe, sem nenhum personagem, em 16:9 e na maior resolução possível, no mesmo estilo.

GRADE: 3 linhas de altura igual e 4 colunas de largura igual, 12 células.

- Linha 1: animação em 4 quadros de gosma AZUL estourando no chão depois de uma marretada: 1 impacto baixo e largo, 2 coroa alta de respingos, 3 respingos caindo, 4 poça azul se desfazendo.
- Linha 2: animação em 4 quadros de um PUNHO DE MAGMA voando para a ESQUERDA, igual ao punho do Slime Vermelho desta conversa: punho fechado de rocha com rachaduras de lava à esquerda e um braço grosso de magma derretido saindo dele para a direita. O braço ondula e as chamas mudam de um quadro para o outro. Mesmo tamanho nos 4.
- Linha 3: animação em 4 quadros de uma BRASA caindo do céu: 1 pedra em chamas descendo na vertical com cauda de fogo para cima, 2 a mesma com a cauda diferente, 3 explosão de fogo no chão, 4 brasas e fumaça no chão.

ESTILO
- Mesmo desenho de fantasia das folhas dos slimes desta conversa: contorno escuro, sombreado suave, brilho de gosma.
- Corpo opaco, nada de transparência que deixe o fundo aparecer.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem. Espaço vazio largo entre as células, nada encosta no vizinho nem na borda.
- Sem personagem, sem rosto, sem textos, sem números, sem linhas de grade, sem sombra no chão. Nada de rosa ou magenta nos efeitos.
```

### Efeitos: chicotes e fusão

```text
Crie uma folha só de EFEITOS de golpe, sem nenhum personagem, em 16:9 e na maior resolução possível, no mesmo estilo das outras desta conversa.

GRADE: 3 linhas de altura igual e 4 colunas de largura igual, 12 células.

- Linha 1: animação em 4 quadros de um CHICOTE DE GOSMA VERDE esticado na HORIZONTAL: um braço comprido e grosso de gosma, com a base larga na ponta DIREITA e a ponta em gancho, estalando, na ESQUERDA. O braço ocupa quase toda a largura da célula e ondula de um quadro para o outro. Gotas escorrem por baixo.
- Linha 2: a mesma animação em 4 quadros, com o chicote em gosma AZUL.
- Linha 3: animação em 4 quadros da FUSÃO de duas gosmas, uma verde e uma azul: 1 redemoinho pequeno com as duas cores, 2 redemoinho grande, 3 explosão de respingos verdes e azuis, 4 anel de gosma verde-água se desfazendo.

ESTILO
- Contorno escuro, sombreado suave, brilho de gosma. Corpo opaco.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem. Espaço vazio entre as células, nada encosta no vizinho nem na borda.
- Sem personagem, sem rosto, sem textos, sem números, sem linhas de grade, sem sombra no chão. Nada de rosa ou magenta nos efeitos.
```

## Roupas nas poses de luta (0.4.0)

`ferramentas/folha_roupas.py` monta `artes/roupas/base-<herói>.png`. Para cada conjunto, anexe a base e depois `roupa-<herói>-<conjunto>.png`; a resposta vira `pronta-<herói>-<conjunto>.jpeg`.

```text
Edite a PRIMEIRA imagem anexada, uma folha de sprites com 13 poses do mesmo herói em fundo magenta. Troque SÓ A ROUPA dele, em todas as 13 poses, pela roupa que o personagem veste na SEGUNDA imagem anexada. Saída em 16:9, na maior resolução possível.

NÃO MUDE
- A posição, o tamanho e a pose de cada uma das 13 figuras: pés, mãos, cabeça e arma ficam exatamente no mesmo ponto da imagem original, como se a roupa nova fosse pintada por cima.
- As armas, os escudos, o fogo, os brilhos e os rastros.
- O fundo magenta puro #FF00FF, liso. Nada de textos, linhas ou sombras.

MUDE
- Cabeça, tronco, braços, mãos, pernas e pés vestidos igual à segunda imagem, com as mesmas cores, os mesmos enfeites e o mesmo rosto dela, em todas as poses.
- Tire a roupa antiga por inteiro, inclusive capa e peles que a segunda imagem não tem.
- Mesmo estilo de desenho da folha: contorno escuro e sombreado suave.
```

Mapa das partes do corpo, uma vez por herói, com `pronta-<herói>-10.jpeg` anexada; a resposta vira `partes-<herói>.jpeg`, e `ferramentas/recortar_roupas.py` corta as peças.

```text
Transforme a imagem anexada, uma folha de sprites com 13 poses do mesmo herói, num MAPA DE CORES CHAPADAS das partes do corpo. Saída em 16:9, na maior resolução possível.

Cada figura fica exatamente na mesma posição, no mesmo tamanho e na mesma pose, com a mesma silhueta. Pinte cada parte com UMA cor lisa, sem contorno, sem sombra, sem brilho e sem textura:
- Cabeça inteira (cabelo, barba, capuz, elmo, rosto, pescoço): vermelho #FF0000
- Tronco, ombros, braços até o cotovelo, cinto e saia da roupa: verde #00FF00
- Antebraços, luvas e mãos: azul #0000FF
- Coxas e joelhos: amarelo #FFFF00
- Canelas, botas e pés: ciano #00FFFF
- Armas, escudos, aljava, flechas, fogo, magia e rastros: branco #FFFFFF
- Fundo: preto #000000

Faça isso nas 13 figuras, sem esquecer nenhuma. Nada de textos nem linhas.
```

## Abertura: a oficina do ferreiro, no nosso mundo (0.6.2)

- Anexar: `artes/cidades/cidade-1-niveis-01-05-vila.jpeg`
- Salvar como: `artes/oficina.jpeg`

```text
Crie uma imagem de cenário para a abertura de um RPG 2D, proporção 16:9, na maior resolução possível.

Use a imagem anexada só como referência de estilo: mesmo traço, mesmo contorno escuro e mesmo sombreado. O lugar é outro.

LUGAR
- Oficina de um ferreiro artesão, no nosso mundo, nos dias de hoje, à noite. Vista de dentro, na altura dos olhos.
- No centro, uma forja de tijolos com carvão em brasa e fogo laranja, a única luz forte da cena.
- Na frente da forja, uma bigorna sobre um tronco, com uma espada inacabada em cima e um martelo encostado.
- Sinais do nosso mundo: lâmpada pendurada e apagada no teto, furadeira de bancada, tomada na parede, garrafa térmica, avental de couro num gancho, janela com postes e prédios de uma cidade ao longe.
- Paredes com ferramentas, facas e lâminas penduradas.

COMPOSIÇÃO
- Forja e bigorna no centro. A faixa de baixo, um quinto da altura, é só chão escuro, para o texto do jogo.

CORES
- Laranja quente perto do fogo; azul-escuro e cinza no resto.

NÃO INCLUIR
- Pessoas, personagens ou monstros.
- Textos, letras, marcas, números, molduras ou botões.
```

## Ações: esqueletos de Duas Mãos e Mago (fases 3 e 4)

- Anexar: `artes/inimigos-nivel-01-10.jpeg` e `artes/acoes-inimigos-nivel-01-10.jpeg`
- Salvar como: `artes/acoes-inimigos-esqueletos.jpeg`

```text
Crie uma folha de sprites para um RPG 2D, proporção 16:9, na maior resolução possível.

A primeira imagem anexada mostra os personagens. Use só o TWO-HANDED SKELETON e o SKELETON MAGE. Mantenha exatamente o mesmo desenho, roupas, armas, cores e proporções.
A segunda imagem anexada mostra o formato que eu quero: mesma disposição, mesmo traço e mesmo fundo.

GRADE
- 2 linhas de altura igual e 5 colunas de largura igual: 10 células.
- Uma linha por personagem, sempre o mesmo personagem na linha inteira.
- Um único desenho por célula, inteiro, centralizado, sem encostar no vizinho nem na borda.
- Espaço vazio largo entre as células. Armas, efeitos e rastros não podem invadir a célula ao lado.
- Mesmo tamanho de personagem e mesma linha do chão nas 5 colunas.

LINHAS
- Linha 1: Esqueleto de Duas Mãos, com a espada grande. Prepara o ataque erguendo a espada com as duas mãos acima da cabeça; ataca descendo a espada para a esquerda.
- Linha 2: Esqueleto Mago, com o cajado. Prepara o ataque erguendo o cajado, com a chama azul da ponta mais forte; ataca apontando o cajado para a esquerda, com um raio azul curto saindo dele.

COLUNAS
- Coluna 1: parado, em guarda.
- Coluna 2: recebendo dano, corpo jogado para trás.
- Coluna 3: preparando o ataque.
- Coluna 4: no auge do ataque, golpeando para a ESQUERDA.
- Coluna 5: derrotado, ossos caídos no chão, com a arma ao lado.

ESTILO
- Desenho de fantasia com contorno escuro e sombreado suave, igual às imagens anexadas.
- Todos virados para a esquerda, em vista de três quartos.

FUNDO
- Magenta puro #FF00FF, liso, em toda a imagem.
- Sem sombra no chão, sem grade, sem linhas, sem textos, sem nomes e sem números.
- Nada de rosa ou magenta nos personagens nem nos efeitos.
- Corpos opacos: nada de transparência que deixe o fundo aparecer.
```
