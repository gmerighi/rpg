"""Gera fases.html, a página com as 10 fases da história. Uso: python3 -I ferramentas/gerar_fases.py <raiz>"""
import sys
from html import escape
from pathlib import Path

RAIZ = Path(sys.argv[1]).resolve()
C = {n: next((RAIZ / 'artes/cidades').glob(f'cidade-{n}-*'), None) for n in range(1, 7)}
# número, título, níveis, lugar, cidade, resumo, inimigos, chefe, nome do chefe, brasa
FASES = [
    (1, 'A noite sem fogo', '1–3', 'Vila', 1, 'A forja da vila se apaga e os slimes saem da mata.', ['green-slime', 'blue-slime'], 'red-slime', 'Slime Vermelho gigante', 0),
    (2, 'A estrada da floresta', '4–5', 'Vila', 1, 'Goblins saqueiam a colheita.', ['goblin-scout', 'hopper-goblin'], 'goblin-mage', 'Goblin Mago', 1),
    (3, 'Os mortos acordam', '6–8', 'Ruínas', 2, 'Sem a chama, os mortos não descansam.', ['skeleton-warrior'], 'two-handed-skeleton', 'Esqueleto de Duas Mãos', 0),
    (4, 'O templo enterrado', '9–10', 'Ruínas', 2, 'Surge o nome do Ceifador.', ['skeleton-warrior', 'two-handed-skeleton'], 'skeleton-mage', 'Esqueleto Mago', 2),
    (5, 'Os guardiões de pedra', '11–13', 'Mina', 3, 'Os golens da mina perdem o controle.', ['stone-golem', 'moss-golem'], 'iron-golem', 'Golem de Ferro', 0),
    (6, 'O exército na mina', '14–15', 'Mina', 3, 'Os orcs tomam os túneis.', ['orc-warrior', 'orc-berserker'], 'orc-shaman', 'Orc Xamã', 3),
    (7, 'O inverno sem fim', '16–20', 'Montanha', 4, 'Espectros e gelo cercam a cidade.', ['ghost-wraith', 'banshee', 'shadow-stalker', 'ice-elemental', 'frost-mage-elemental'], 'glacier-golem', 'Golem Glacial', 4),
    (8, 'A cidade que se rendeu', '21–25', 'Cidade arcana', 5, 'O Ceifador foi o primeiro guardião da chama. Ele a roubou para não morrer.', ['dark-knight'], 'dark-paladin', 'Paladino Sombrio', 5),
    (9, 'O caminho de lava', '26–28', 'Vulcão', 6, 'A subida até a origem da chama.', ['fire-elemental', 'blue-flame-elemental'], 'magma-elemental', 'Elemental de Magma', 0),
    (10, 'A última forja', '29–30', 'Vulcão', 6, 'O jogador escolhe qual herói será o novo guardião.', [], 'death-reaper', 'Ceifador', 6),
]


def cartao(f):
    n, titulo, niveis, lugar, cid, resumo, inimigos, chefe, nome, brasa = f
    for s in [*inimigos, chefe]:
        assert (RAIZ / f'sprites/inimigos/{s}.png').exists(), s
    img = f'<img class="fundo" src="{C[cid].relative_to(RAIZ)}" alt="">' if C[cid] else ''
    ini = ''.join(f'<img src="sprites/inimigos/{s}.png" alt="">' for s in inimigos)
    br = f'<span class="brasa">{brasa}ª brasa</span>' if brasa else ''
    return f'''<article>{img}<div class="txt"><p class="meta">Fase {n} · {escape(lugar)} · níveis {niveis}</p>
<h2>{escape(titulo)}</h2><p>{escape(resumo)}</p><div class="ini">{ini}</div></div>
<figure><img src="sprites/inimigos/{chefe}.png" alt=""><figcaption>{escape(nome)}{br}</figcaption></figure></article>'''


html = f'''<!DOCTYPE html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>A Última Forja</title><style>
*{{box-sizing:border-box;margin:0}}body{{background:#0d0f1a;color:#f1ece0;font:17px/1.5 system-ui,sans-serif}}
main{{max-width:1160px;margin:auto;padding:48px 20px;display:grid;gap:22px}}
h1{{font:700 clamp(38px,7vw,72px)/1.05 Copperplate,Georgia,serif;color:#f6d98a;text-align:center;margin-bottom:22px}}
article{{position:relative;overflow:hidden;border-radius:16px;min-height:330px;display:flex;justify-content:space-between;align-items:flex-end;gap:20px;padding:26px;isolation:isolate;background:linear-gradient(120deg,#1a2030,#28351f)}}
article::after{{content:"";position:absolute;inset:0;z-index:-1;background:linear-gradient(90deg,#090b14f2 0,#090b14b0 48%,#090b1455)}}
.fundo{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;z-index:-2}}
.txt{{max-width:560px}}.meta{{color:#f0a45e;font-weight:600}}h2{{font:700 34px/1.15 Copperplate,Georgia,serif;margin:4px 0 8px}}
.ini{{display:flex;flex-wrap:wrap;gap:12px;align-items:flex-end;margin-top:16px;min-height:84px}}.ini img{{height:84px}}
figure{{text-align:center;flex:none;width:270px}}figure img{{height:210px;max-width:100%;object-fit:contain;filter:drop-shadow(0 8px 14px #000)}}
figcaption{{font-weight:700;text-shadow:0 2px 6px #000}}.brasa{{display:table;margin:6px auto 0;background:#d9531e;border-radius:99px;padding:2px 14px;font-size:15px}}
@media(max-width:700px){{article{{flex-direction:column;align-items:flex-start}}figure{{align-self:center}}}}
</style><main><h1>A Última Forja</h1>{''.join(map(cartao, FASES))}</main></html>'''
(RAIZ / 'fases.html').write_text(html, encoding='utf-8')
print('fases.html', len(FASES))
