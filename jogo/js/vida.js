// A vida da cidade (cenas/cidade.js): os moradores passeiam perto de casa e os bichos do cercado se mexem. Tudo pelo `update` da cena,
// sem timer solto.
const RAIO = 70, PARA = 125, FOLGA = 55; // px: até onde o morador se afasta do lugar; o grupo a essa distância o faz parar; entre um e outro
const BICHOS = { // pausa em ms (mínima e sorteada a mais), passo em px (alcance) e px por ms, sobe e desce do passo, corpo (para não se amontoarem)
  galinha: { pausa: [500, 2000], alcance: 34, vel: 0.055, pulo: 2.5, corpo: 12 },
  ovelha: { pausa: [3000, 5000], alcance: 24, vel: 0.012, pulo: 1, corpo: 22 },
};

const sorte = ([de, mais]) => de + Math.random() * mais;
const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const volta = (raio) => { const g = Math.random() * Math.PI * 2, d = (0.35 + Math.random() * 0.65) * raio; return [Math.cos(g) * d, Math.sin(g) * d]; };

// Anda um quadro na direção de `m.rumo` e devolve o próximo ponto; chegando, zera o rumo.
function proximo(m, de, vel, dt) {
  const d = dist(de, m.rumo), k = d ? Math.min(1, vel * dt / d) : 1;
  const p = { x: de.x + (m.rumo.x - de.x) * k, y: de.y + (m.rumo.y - de.y) * k };
  if (k === 1) m.rumo = null;
  return p;
}

export class Vida {
  constructor(cena) {
    this.cena = cena;
    // quem espera na praça para entrar no grupo (`u`) fica como está
    this.moradores = cena.pontos.filter((p) => !p.u).map((p) => ({ p, casa: { x: p.x, y: p.y }, rumo: null, espera: sorte([500, 4000]), passo: 0 }));
    const { bichos, escala: k } = cena.cfg;
    this.cercado = bichos && new Phaser.Geom.Polygon(bichos.cercado.flatMap(([x, y]) => [x * k, y * k]));
    this.bichos = (bichos?.lista ?? []).map(([nome, ax, ay, olha]) => {
      const x = ax * k, y = ay * k, jeito = BICHOS[nome.split('-')[0]];
      const spr = cena.add.image(x, y, nome).setOrigin(0.5, 1).setDepth(y);
      const pe = spr.height * 0.1; // a sombra fica entre as patas de trás e as da frente
      const sombra = cena.add.ellipse(x, y - pe, spr.width * 0.72, spr.width * 0.24, 0x3a2a10, 0.22).setDepth(y - 1);
      return { nome, jeito, spr, sombra, pe, x, y, olha, lado: olha, rumo: null, bica: 0, passo: 0, espera: sorte([0, 2500]) };
    });
  }

  passar(dt) {
    const t = Math.min(dt, 50);
    for (const m of this.moradores) if (this.cena.pontos.includes(m.p)) this.morador(m, t);
    for (const b of this.bichos) this.bicho(b, t);
  }

  morador(m, dt) {
    const { p } = m, cena = this.cena, eu = cena.passeio, perto = cena.alvo === p || eu.dist(p) < PARA;
    if (perto || cena.falando) {
      m.rumo = null;
      p.spr.setAngle(0).setY(p.y);
      if (perto) p.spr.setFlipX(eu.x < p.x);
      return;
    }
    if (!m.rumo) {
      if ((m.espera -= dt) > 0) return;
      m.espera = sorte([2000, 4000]);
      m.rumo = this.destino(m);
      // sem para onde ir (atrás de um balcão ou apertado), só se vira
      if (!m.rumo) p.spr.setFlipX(!p.spr.flipX);
      return;
    }
    const q = proximo(m, p, 0.03, dt);
    if (!cena.livre(q.x, q.y) || this.apertado(m, q, p)) { m.rumo = null; p.spr.setAngle(0).setY(p.y); return; }
    if (Math.abs(q.x - p.x) > 0.05) p.spr.setFlipX(q.x < p.x);
    Object.assign(p, q);
    m.passo = m.rumo ? m.passo + dt / 110 : 0;
    p.spr.setPosition(p.x, p.y - Math.abs(Math.sin(m.passo)) * 3).setAngle(Math.sin(m.passo) * 2.5).setDepth(p.y);
    p.zona.setPosition(p.x, p.y - p.alt / 2).setDepth(p.y);
    p.sinal?.setPosition(p.x, p.y - p.alt - 14);
  }
  // Ponto livre perto de casa, alcançável em linha reta; às vezes, a própria casa.
  destino(m) {
    const cena = this.cena;
    for (let i = 0; i < 12; i++) {
      const [dx, dy] = volta(RAIO), q = !i && Math.random() < 0.3 ? { ...m.casa } : { x: m.casa.x + dx, y: m.casa.y + dy };
      if (dist(m.p, q) > 8 && cena.passeio.dist(q) >= PARA && cena.livre(q.x, q.y) && cena.reto(m.p, q) && !this.apertado(m, q, m.p)) return q;
    }
    return null;
  }
  // Em `q` encostaria em outro (ou no lugar para onde ele vai)? Afastar-se de quem já está junto pode.
  apertado(m, q, de) {
    return this.cena.pontos.some((o) => {
      if (o === m.p) return false;
      const rumo = this.moradores.find((x) => x.p === o)?.rumo;
      return [o, rumo].some((r) => r && dist(q, r) < FOLGA && dist(q, r) < dist(de, r));
    });
  }

  bicho(b, dt) {
    const { jeito, spr } = b;
    if (b.bica > 0) { // cisca: a cabeça vai ao chão três vezes
      b.bica = Math.max(0, b.bica - dt);
      spr.setAngle(b.lado * 22 * Math.abs(Math.sin(b.bica / 900 * Math.PI * 3)));
      return;
    }
    if (!b.rumo) {
      if ((b.espera -= dt) > 0) return;
      b.espera = sorte(jeito.pausa);
      if (b.nome.startsWith('galinha') && Math.random() < 0.5) { b.bica = 900; return; }
      for (let i = 0; i < 8 && !b.rumo; i++) {
        const [dx, dy] = volta(jeito.alcance), q = { x: b.x + dx, y: b.y + dy / 2 };
        const junto = this.bichos.some((o) => o !== b && [o, o.rumo].some((r) => r && dist(q, r) < jeito.corpo + o.jeito.corpo && dist(q, r) < dist(b, r)));
        if (this.cercado.contains(q.x, q.y) && !junto) b.rumo = q;
      }
      return;
    }
    const q = proximo(b, b, jeito.vel, dt);
    if (Math.abs(q.x - b.x) > 0.005) b.lado = q.x < b.x ? -1 : 1;
    // a linha entre dois pontos de dentro pode cortar uma quina do cercado
    if (!this.cercado.contains(q.x, q.y)) { b.rumo = null; spr.setY(b.y); return; }
    Object.assign(b, q);
    b.passo = b.rumo ? b.passo + dt / (jeito.vel > 0.03 ? 45 : 160) : 0;
    spr.setPosition(b.x, b.y - Math.abs(Math.sin(b.passo)) * jeito.pulo).setAngle(0).setFlipX(b.lado !== b.olha).setDepth(b.y);
    b.sombra.setPosition(b.x, b.y - b.pe).setDepth(b.y - 1);
  }
}
