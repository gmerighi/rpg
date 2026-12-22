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
- Taverna e pousada: dois andares, varanda com mesas, chaminé com fumaça.
- Ferreiro simples: oficina aberta, com forja, bigorna e ferramentas de fazenda.
- Loja de poções: barraca com toldo listrado, frascos coloridos e ervas penduradas.
- Celeiro vermelho com feno e um moinho de vento.

ARREDORES
- Plantações de trigo dourado, horta com abóboras e repolhos, cercas de madeira.
- Galinhas e ovelhas num cercado pequeno.
- Riacho com ponte de madeira.
- Portão simples de madeira na parte de baixo, à direita, com a estrada saindo da vila.
- Ao fundo, colinas verdes e o começo da floresta.

CORES
- Verdes claros, dourado do trigo, madeira quente e telhados de palha.

NÃO INCLUIR
- Pessoas, personagens ou monstros.
- Textos, letras em placas, nomes, molduras ou botões.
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
