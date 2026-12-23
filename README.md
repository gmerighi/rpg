# A Última Forja

RPG 2D para navegador, feito com [Phaser](https://phaser.io) 4 e criado com IA.

- Jogar: https://forja.glamos.online/jogar/
- Site: https://forja.glamos.online
- História e fases: [historia.md](historia.md)
- Versões: [CHANGELOG.md](CHANGELOG.md)

## Rodar

Precisa só do Python 3. O jogo não tem etapa de build.

```bash
git clone https://github.com/gmerighi/rpg.git
cd rpg/jogo
python3 -m http.server 8766
```

Abra http://127.0.0.1:8766.

## Onde fica cada coisa

| Pasta | O que tem |
|---|---|
| `jogo/` | O jogo |
| `jogo/js/dados.js` | Heróis, inimigos, itens, lutas e níveis |
| `jogo/js/falas.js` | Falas |
| `jogo/js/cenas/` | As telas: título, vila, mapa, turnos e tático |
| `jogo/js/habilidades.js` | Habilidades no modo tático |
| `jogo/js/comando.js` | Menu da luta por turnos: câmera, comandos, ordem das vezes e o anel de aparar |
| `jogo/js/interface.js`, `chapas.js`, `pecas.js` | Design system: botões, painéis, barras, casas de item, abas e baús; catálogo em `jogo/design.html` e em https://forja.glamos.online/design/ |
| `jogo/img/` | Imagens leves, separadas por tipo |
| `jogo/dados/mapa.json` | Regiões, estradas, lugares e slimes do mapa |
| `jogo/testes/` | Testes no Chrome e medição de dificuldade |
| `artes/`, `sprites/` | Artes originais e recortadas |
| `ferramentas/` | Scripts que geram as imagens e os sons do jogo |
| `landing/` | O site |
| `prototipos/` | Testes antigos de mecânica |

## Colaborar

- **Ideia ou erro:** abra uma [issue](https://github.com/gmerighi/rpg/issues).
- **Código:** faça um fork, crie um branch e abra um pull request para `main`.
- **Mudança grande, fala nova ou arte nova:** abra uma issue antes, para combinar.

Antes do pull request, rode os testes. Eles usam o Google Chrome, o [uv](https://docs.astral.sh/uv/) e o Node 24:

```bash
uv run --with playwright python jogo/testes/testar.py /tmp/telas
node jogo/testes/medir.mjs
```

## Licença

- **Código:** [MIT](LICENSE).
- **Artes, sons, história, falas, personagens e o nome "A Última Forja":** direitos reservados. Veja [LICENCA-ARTES.md](LICENCA-ARTES.md).
- **Bibliotecas:** Phaser ([MIT](jogo/lib/LICENSE-phaser.md)) e GSAP ([licença própria](https://gsap.com/standard-license)). As fontes em `jogo/fontes/` usam a licença [OFL](https://openfontlicense.org).

O código enviado por pull request entra sob a mesma licença MIT.
