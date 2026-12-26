// Andar pelo cenário: o primeiro do grupo (`quem`) na frente e os outros no rastro dele. Usado pela vila e pelo mapa.
import { criarHeroi } from './combate.js';

export class Caminhada {
  // livre(x, y): pode pisar ali? | alt: altura dos heróis | fila: distância entre um e outro, em px
  constructor(scene, x, y, { livre, alt, fila, vel, quem = 'warrior' }) {
    Object.assign(this, { scene, x, y, livre, alt, fila, vel, quem, destino: null, andando: false, seguindo: [] });
    this.lider = criarHeroi(scene, quem, x, y, quem === 'dwarf' ? this.altura(quem) : alt);
    this.rastro = Array.from({ length: 60 }, (_, i) => ({ x: x - (59 - i) * 4, y: y + (59 - i) * 0.8 }));
    this.teclas = scene.input.keyboard.addKeys('W,A,S,D,UP,LEFT,DOWN,RIGHT,SPACE,ENTER');
  }
  altura(cls) { return this.alt * (cls === 'dwarf' ? 0.87 : 0.98); }
  juntar(cls, u = null) {
    const p = this.vaga(this.seguindo.length);
    this.seguindo.push(u ?? criarHeroi(this.scene, cls, p.x, p.y, this.altura(cls)));
  }
  dist(p) { return Math.hypot(p.x - this.x, p.y - this.y); }

  // Lugar do companheiro `i` na fila. O rastro guarda um ponto a cada 4 px.
  vaga(i) { return this.rastro[Math.max(0, this.rastro.length - 1 - Math.round((i + 1) * this.fila / 4))]; }
  acompanhar(dt) {
    this.seguindo.forEach((u, i) => {
      const p = this.vaga(i), s = u.spr, dx = p.x - s.x, dy = p.y - s.y, d = Math.hypot(dx, dy);
      const anda = d > (u.anda ? 3 : 14);
      if (anda) {
        const passo = Math.min(d, this.vel * 1.15 * Math.min(dt, 50));
        s.setPosition(s.x + dx / d * passo, s.y + dy / d * passo).setDepth(s.y);
        if (Math.abs(dx) > 2) s.setFlipX(dx < 0);
      }
      if (anda !== !!u.anda) { u.anda = anda; s.play(`${u.cls}-${anda ? 'walk' : 'idle'}`); }
    });
  }
  parar() { this.destino = null; if (this.andando) { this.andando = false; this.lider.spr.play(`${this.quem}-idle`); } }

  // Lido a cada quadro, para a tecla que avança a conversa não ficar guardada e abrir outra depois.
  acao() { return [this.teclas.SPACE, this.teclas.ENTER].map((k) => Phaser.Input.Keyboard.JustDown(k)).some(Boolean); }
  // Direção do teclado, ou null.
  direcao() {
    const t = this.teclas;
    const dx = (t.D.isDown || t.RIGHT.isDown) - (t.A.isDown || t.LEFT.isDown), dy = (t.S.isDown || t.DOWN.isDown) - (t.W.isDown || t.UP.isDown);
    return dx || dy ? [dx, dy] : null;
  }
  // Quina que fecha o passo: o passo para o lado que abre o caminho à frente, a até 20 px (a casa da grade do caminho), ou null.
  desvio(fx, fy, p) {
    for (let d = 1; d <= 20; d++) for (const l of [d, -d]) {
      const x = this.x - fy * l, y = this.y + fx * l, v = Math.min(p, d) / d, q = { x: this.x + (x - this.x) * v, y: this.y + (y - this.y) * v };
      if (this.livre(x, y) && this.livre(x + fx * p, y + fy * p) && this.livre(q.x, q.y)) return q;
    }
    return null;
  }
  // contorna: o destino veio de um caminho já conferido, então quina se desvia em vez de parar.
  passo(dt, contorna = false) {
    let [dx, dy] = this.direcao() ?? [0, 0];
    if (dx || dy) this.destino = null;
    else if (this.destino) {
      dx = this.destino.x - this.x; dy = this.destino.y - this.y;
      if (Math.hypot(dx, dy) < 6) { this.parar(); return; }
    }
    const m = Math.hypot(dx, dy);
    if (!m) { this.parar(); return; }
    const p = this.destino ? Math.min(m, this.vel * Math.min(dt, 50)) : this.vel * Math.min(dt, 50), px = dx / m * p, py = dy / m * p;
    let { x, y } = this;
    // na borda do chão, desliza pelo eixo que ainda estiver livre
    if (this.livre(x + px, y + py)) { x += px; y += py; } else if (Math.abs(px) > 0.2 && this.livre(x + px, y)) x += px; else if (Math.abs(py) > 0.2 && this.livre(x, y + py)) y += py;
    if (contorna && this.destino && x === this.x && y === this.y) ({ x, y } = this.desvio(dx / m, dy / m, p) ?? this);
    if (x === this.x && y === this.y) { this.parar(); return; }
    this.x = x; this.y = y;
    const { spr } = this.lider, u = this.rastro.at(-1), d = Math.hypot(x - u.x, y - u.y);
    spr.setPosition(x, y).setDepth(y);
    for (let k = 4; k <= d; k += 4) this.rastro.push({ x: u.x + (x - u.x) * k / d, y: u.y + (y - u.y) * k / d });
    if (this.rastro.length > 120) this.rastro.splice(0, this.rastro.length - 60);
    if (Math.abs(px) > 0.3) spr.setFlipX(px < 0);
    if (!this.andando) { this.andando = true; spr.play(`${this.quem}-walk`); }
  }
}
