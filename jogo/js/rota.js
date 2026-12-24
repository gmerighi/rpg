// Caminho pelas estradas do mapa (dados/mapa.json): entra na estrada no ponto mais perto, segue por ela e sai no ponto mais perto do destino.
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
// O ponto do trecho [a, b] mais perto de `p`.
function noTrecho(p, [a, b]) {
  const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.min(1, Math.max(0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy || 1)));
  return [a[0] + dx * t, a[1] + dy * t];
}

// `de`, `ate`: [x, y]; devolve os pontos a seguir, { x, y }. `livre` deixa de fora a estrada de região ainda fechada.
export function caminho(estradas, de, ate, livre) {
  const direto = [{ x: ate[0], y: ate[1] }];
  const trechos = estradas.flatMap((l) => l.slice(1).map((b, i) => [l[i], b])).filter(([a, b]) => livre(...a) && livre(...b));
  if (!trechos.length) return direto;
  const perto = (p) => trechos.map((t) => ({ t, em: noTrecho(p, t) })).reduce((a, b) => (dist(p, b.em) < dist(p, a.em) ? b : a));
  const entra = perto(de), sai = perto(ate);
  if (dist(de, ate) <= dist(de, entra.em)) return direto;
  const nos = new Map(), no = (p) => nos.get(`${p}`) ?? nos.set(`${p}`, { p, liga: [], custo: Infinity }).get(`${p}`);
  const ligar = (a, b) => { a.liga.push(b); b.liga.push(a); };
  for (const [a, b] of trechos) ligar(no(a), no(b));
  const inicio = { p: entra.em, liga: [], custo: 0 }, fim = { p: sai.em, liga: [], custo: Infinity };
  for (const p of entra.t) ligar(inicio, no(p));
  for (const p of sai.t) ligar(fim, no(p));
  if (entra.t === sai.t) ligar(inicio, fim);
  const abertos = new Set([inicio]);
  while (abertos.size) { // menor caminho; são poucas dezenas de pontos
    const u = [...abertos].reduce((a, b) => (b.custo < a.custo ? b : a));
    abertos.delete(u);
    for (const v of u.liga) {
      const c = u.custo + dist(u.p, v.p);
      if (c < v.custo) { Object.assign(v, { custo: c, antes: u }); abertos.add(v); }
    }
  }
  if (!fim.antes) return direto;
  const pontos = [];
  for (let n = fim; n; n = n.antes) pontos.unshift({ x: n.p[0], y: n.p[1] });
  return [...pontos, ...direto];
}
