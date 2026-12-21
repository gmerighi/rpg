"""Gera galeria.html a partir de sprites/catalogo.json (página local de conferência).

Uso: python3 -I ferramentas/gerar_galeria.py <pasta do rpg>
"""
import json
import re
import sys
from pathlib import Path

RAIZ = Path(sys.argv[1])
catalogo = json.loads((RAIZ / "sprites" / "catalogo.json").read_text())


def listar_cidades():
    """Lê artes/cidades/cidade-N-niveis-AA-BB-tema.jpeg, em ordem."""
    cidades = []
    for arq in sorted((RAIZ / "artes" / "cidades").glob("cidade-*.jpeg")):
        m = re.fullmatch(r"cidade-(\d+)-niveis-(\d+)-(\d+)-(.+)", arq.stem)
        if m:
            cidades.append(dict(n=int(m[1]), de=int(m[2]), ate=int(m[3]), tema=m[4],
                                arquivo=f"artes/cidades/{arq.name}"))
    return cidades


catalogo["cidades"] = listar_cidades()

HTML = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>RPG — artes</title>
<style>
  :root { color-scheme: dark; --fundo: #14181f; --cartao: #1e2430; --borda: #2c3442; --texto: #d8dee9; --suave: #8b95a7; }
  * { box-sizing: border-box; }
  body { margin: 0; font: 15px/1.4 system-ui, sans-serif; background: var(--fundo); color: var(--texto); }
  main { max-width: 1500px; margin: 0 auto; padding: 24px; }
  h1 { font-size: 26px; margin: 0 0 8px; }
  h2 { font-size: 19px; margin: 40px 0 14px; border-bottom: 1px solid var(--borda); padding-bottom: 6px; }
  nav a { color: var(--suave); margin-right: 16px; }
  .xadrez { background: repeating-conic-gradient(#262d3a 0 25%, #1c222c 0 50%) 0 0 / 16px 16px; }
  .videos { display: grid; grid-template-columns: repeat(2, 1fr); gap: 16px; }
  .videos figure { margin: 0; background: var(--cartao); border: 1px solid var(--borda); border-radius: 8px; padding: 10px; }
  .videos img, .videos video { width: 100%; display: block; border-radius: 4px; }
  figcaption { color: var(--suave); font-size: 13px; margin-top: 6px; }
  .tabela { display: grid; gap: 8px; align-items: center; }
  .tabela .cab { color: var(--suave); font-size: 13px; text-align: center; }
  .tabela .lin { color: var(--suave); font-size: 13px; text-transform: uppercase; }
  .cel { border-radius: 8px; border: 1px solid var(--borda); aspect-ratio: 1; display: grid; place-items: center; padding: 6px; }
  .cel img { max-width: 100%; max-height: 100%; }
  .anim { display: grid; grid-template-columns: 110px repeat(4, 1fr); gap: 8px; align-items: center; }
  .anim .cel { aspect-ratio: 4 / 5; }
  .anim img { image-rendering: auto; }
  .ampliar { cursor: zoom-in; }
  dialog { background: var(--cartao); border: 1px solid var(--borda); border-radius: 10px; padding: 12px; }
  dialog img { max-width: 80vw; max-height: 80vh; display: block; }
  dialog::backdrop { background: #000a; }
</style>
</head>
<body>
<main>
  <h1>RPG — artes</h1>
  <nav><a href="#golpes">Golpes</a><a href="#efeitos">Efeitos</a><a href="#projeteis">Projéteis</a><a href="#animacoes">Animações</a><a href="#poses">Poses</a><a href="#armaduras">Armaduras</a><a href="#armas">Armas</a><a href="#inimigos">Inimigos</a><a href="#acoes">Ações dos inimigos</a><a href="#cidades">Cidades</a><a href="#gifs">GIFs</a></nav>

  <h2 id="golpes">Golpes</h2>
  <div class="anim" id="tab-golpes" style="grid-template-columns: repeat(4, 1fr)"></div>

  <h2 id="efeitos">Efeitos</h2>
  <div class="tabela" id="tab-efeitos"></div>

  <h2 id="projeteis">Projéteis</h2>
  <div class="tabela" id="tab-projeteis"></div>

  <h2 id="animacoes">Animações</h2>
  <div class="anim" id="anim"></div>

  <h2 id="poses">Poses</h2>
  <div class="tabela" id="tab-poses"></div>

  <h2 id="armaduras">Armaduras</h2>
  <div class="tabela" id="tab-armaduras"></div>

  <h2 id="armas">Armas</h2>
  <div class="tabela" id="tab-armas"></div>

  <h2 id="inimigos">Inimigos</h2>
  <div class="tabela" id="tab-inimigos"></div>

  <h2 id="acoes">Ações dos inimigos</h2>
  <div class="tabela" id="tab-acoes"></div>

  <h2 id="cidades">Cidades</h2>
  <div class="videos" id="tab-cidades"></div>

  <h2 id="gifs">GIFs</h2>
  <div class="videos">
    <figure><img src="artes/animacao-gemini-1.gif"><figcaption>Original</figcaption></figure>
    <figure><video src="artes/melhorados/animacao-1.mp4" autoplay loop muted playsinline></video><figcaption>Melhorado</figcaption></figure>
    <figure><img src="artes/animacao-gemini-2.gif"><figcaption>Original</figcaption></figure>
    <figure><video src="artes/melhorados/animacao-2.mp4" autoplay loop muted playsinline></video><figcaption>Melhorado</figcaption></figure>
  </div>
</main>
<dialog id="zoom"><img alt=""></dialog>
<script>
const CAT = __CATALOGO__;
const CLASSES = ["warrior", "mage", "rogue", "dwarf"];
const NOME = { warrior: "Guerreiro", mage: "Mago", rogue: "Ladino", dwarf: "Anão" };
const POSE = { idle: "Parado", walk: "Andando", attack: "Atacando", defend: "Defendendo" };
const POSES = ["idle", "walk", "attack", "defend"];

function el(tag, cls, txt) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (txt != null) e.textContent = txt;
  return e;
}
function celula(src) {
  const c = el("div", "cel xadrez");
  const i = el("img", "ampliar");
  i.src = src; i.loading = "lazy";
  c.append(i);
  return c;
}

// animações montadas com os quadros recortados
const anim = document.getElementById("anim");
anim.append(el("div"));
POSES.forEach(p => anim.append(el("div", "cab", POSE[p])));
const animados = [];
CLASSES.forEach(cl => {
  anim.append(el("div", "lin", NOME[cl]));
  POSES.forEach(p => {
    const item = CAT.poses.find(x => x.classe === cl && x.pose === p);
    const c = celula(item.quadros[0]);
    animados.push({ img: c.querySelector("img"), quadros: item.quadros, i: 0 });
    anim.append(c);
  });
});
setInterval(() => animados.forEach(a => { a.i = (a.i + 1) % a.quadros.length; a.img.src = a.quadros[a.i]; }), 220);

// golpes: 6 quadros por classe, em ciclo
const tg = document.getElementById("tab-golpes");
CLASSES.forEach(cl => tg.append(el("div", "cab", NOME[cl])));
CLASSES.forEach(cl => {
  const item = CAT.golpes.find(x => x.classe === cl);
  if (!item) { tg.append(el("div")); return; }
  const c = celula(item.quadros[0]);
  animados.push({ img: c.querySelector("img"), quadros: item.quadros, i: 0 });
  tg.append(c);
});

// poses: cada quadro separado
const tp = document.getElementById("tab-poses");
tp.style.gridTemplateColumns = "110px repeat(10, 1fr)";
tp.append(el("div"));
POSES.forEach(p => {
  const n = CAT.poses.find(x => x.pose === p).quadros.length;
  for (let k = 1; k <= n; k++) tp.append(el("div", "cab", POSE[p] + " " + k));
});
CLASSES.forEach(cl => {
  tp.append(el("div", "lin", NOME[cl]));
  POSES.forEach(p => CAT.poses.find(x => x.classe === cl && x.pose === p).quadros.forEach(q => tp.append(celula(q))));
});

// armaduras e armas: classe x nível
function grade(id, lista) {
  const t = document.getElementById(id);
  const niveis = [...new Set(lista.map(x => x.nivel))];
  t.style.gridTemplateColumns = "110px repeat(" + niveis.length + ", 1fr)";
  t.append(el("div"));
  niveis.forEach(n => t.append(el("div", "cab", "Nível " + n)));
  CLASSES.forEach(cl => {
    t.append(el("div", "lin", NOME[cl]));
    niveis.forEach(n => t.append(celula(lista.find(x => x.classe === cl && x.nivel === n).arquivo)));
  });
}
grade("tab-armaduras", CAT.armaduras);
grade("tab-armas", CAT.armas);

// inimigos: uma linha por faixa de nível, nome embaixo de cada um
const ti = document.getElementById("tab-inimigos");
ti.style.gridTemplateColumns = "110px repeat(9, 1fr)";
[1, 11, 21].forEach(f => {
  ti.append(el("div", "lin", "Nível " + f + "–" + (f + 9)));
  CAT.inimigos.filter(x => x.faixa === f).forEach(x => {
    const b = el("div");
    b.append(celula(x.arquivo), el("div", "cab", x.nome.replace(/-/g, " ")));
    ti.append(b);
  });
});

// linhas com a animação em ciclo na primeira célula e os quadros separados em seguida
function linhas(id, lista, cabecalho) {
  const t = document.getElementById(id);
  t.style.gridTemplateColumns = "150px repeat(" + (cabecalho.length + 1) + ", 1fr)";
  t.append(el("div"), el("div", "cab", "Animação"));
  cabecalho.forEach(c => t.append(el("div", "cab", c)));
  lista.forEach(x => {
    const c = celula(x.quadros[0]);
    animados.push({ img: c.querySelector("img"), quadros: x.quadros, i: 0 });
    t.append(el("div", "lin", x.nome.replace(/-/g, " ")), c);
    x.quadros.forEach(q => t.append(celula(q)));
  });
}
const ACAO = { parado: "Parado", dano: "Dano", preparo: "Preparo", golpe: "Golpe", derrotado: "Derrotado" };
linhas("tab-efeitos", CAT.efeitos, ["1", "2", "3", "4", "5"]);
linhas("tab-projeteis", CAT.projeteis, ["1", "2", "3", "4"]);
linhas("tab-acoes", CAT.inimigos_acoes, CAT.inimigos_acoes[0].acoes.map(a => ACAO[a]));

// cidades
CAT.cidades.forEach(c => {
  const f = el("figure");
  const i = el("img", "ampliar");
  i.src = c.arquivo; i.loading = "lazy";
  f.append(i, el("figcaption", null, "Cidade " + c.n + " · " + c.tema + " · níveis " + c.de + "–" + c.ate));
  document.getElementById("tab-cidades").append(f);
});

// clique amplia
const zoom = document.getElementById("zoom");
document.addEventListener("click", e => {
  if (e.target.classList.contains("ampliar")) { zoom.querySelector("img").src = e.target.src; zoom.showModal(); }
  else if (e.target === zoom || e.target.closest("dialog")) zoom.close();
});
</script>
</body>
</html>
"""

(RAIZ / "galeria.html").write_text(HTML.replace("__CATALOGO__", json.dumps(catalogo)))
print("ok:", RAIZ / "galeria.html")
