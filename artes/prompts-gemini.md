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
