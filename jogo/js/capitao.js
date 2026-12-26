// O desenho do capitão e do Elite Superior, no mapa e na luta, todo por código: a coroa, o anel no chão, a aura e o brilho do corpo.
// Só desenha; a regra está em dados.js (CAPITAO) e progresso.js. Com "reduzir movimento", parado e sem fagulhas.
import { COR } from './cores.js';
import { COR_RUNA } from './runas.js';
import { texturasFumaca } from './pecas.js';

const AURA = [[0xffc23a, 0.45], [0xff7a1f, 0.65], [0xff2d20, 0.85]]; // [cor, força], por vitória
const VOLTA = [[1, 0], [0.7, 0.7], [0, 1], [-0.7, 0.7], [-1, 0], [-0.7, -0.7], [0, -1], [0.7, -0.7]]; // para onde vai cada cópia do brilho

// A coroa, desenhada uma vez para cada número de pontas acesas.
function coroa(scene, v) {
  const nome = `coroa-${v}`;
  if (scene.textures.exists(nome)) return nome;
  const t = scene.textures.createCanvas(nome, 64, 48), c = t.getContext();
  c.lineJoin = 'round';
  c.beginPath();
  [[6, 44], [6, 14], [20, 27], [32, 8], [44, 27], [58, 14], [58, 44]].forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
  c.closePath();
  c.fillStyle = '#e8b13c'; c.fill();
  c.lineWidth = 4; c.strokeStyle = '#1a0f08'; c.stroke();
  c.fillStyle = '#fff0b0'; c.fillRect(9, 35, 46, 4);
  [[6, 13], [32, 8], [58, 13]].forEach(([x, y], i) => {
    const acesa = i < v;
    if (acesa) { const d = c.createRadialGradient(x, y, 2, x, y, 11); d.addColorStop(0, 'rgba(255,240,200,1)'); d.addColorStop(1, 'rgba(255,90,30,0)'); c.fillStyle = d; c.fillRect(x - 11, y - 11, 22, 22); }
    c.beginPath(); c.arc(x, y, 6, 0, Math.PI * 2);
    c.fillStyle = acesa ? '#fff6d8' : '#5a4630'; c.fill();
    c.lineWidth = 2.5; c.strokeStyle = acesa ? '#ff5a1f' : '#1a0f08'; c.stroke();
  });
  t.refresh();
  return nome;
}

// Põe o enfeite no monstro `u` e o mantém com ele. `v`: vitórias do capitão. `elite`: a cor da pedra, para o Elite Superior.
// `mapa`: anel no chão. `topo`: onde a base da coroa senta, em alturas do monstro; na luta, desce para não ficar atrás dos anúncios de golpe.
export function enfeitar(scene, u, { v, elite = null, mapa = false, topo = 0.9 }) {
  texturasFumaca(scene);
  const parado = matchMedia('(prefers-reduced-motion: reduce)').matches, s = u.spr, k = u.alt / 140;
  const [cor, forca] = AURA[v - 1], brilho = elite && COR_RUNA[elite];
  const larg = Math.max(34, Math.min(60, u.alt * 0.34));
  const c = scene.add.image(s.x, s.y, coroa(scene, v)).setOrigin(0.5, 1);
  c.setScale(larg / c.width);
  const anel = mapa ? scene.add.ellipse(s.x, s.y, u.alt * 0.95, u.alt * 0.34, cor, 0.18).setStrokeStyle(4, cor, 0.95) : null;
  const aura = brilho ? null : scene.add.image(s.x, s.y, 'fx-fagulha').setBlendMode('ADD').setTint(cor);
  // o brilho do Elite Superior: o próprio desenho repetido por trás, somando luz
  const copias = brilho ? VOLTA.map(() => scene.add.image(s.x, s.y, s.texture.key).setTintMode(Phaser.TintModes.FILL).setTint(brilho).setBlendMode('ADD')) : [];
  const fagulhas = brilho && !parado ? scene.add.particles(s.x, s.y, 'fx-fagulha', {
    x: { min: -u.alt * 0.45, max: u.alt * 0.45 }, y: { min: -u.alt * 0.9, max: 0 }, speedY: { min: -60 * k, max: -25 * k }, speedX: { min: -8, max: 8 },
    scale: { start: 1.1 * k + 0.2, end: 0 }, alpha: { start: 1, end: 0 }, tint: [brilho, 0xffffff], lifespan: 900, frequency: 85, advance: 900, blendMode: 'ADD',
  }) : null;
  const pecas = [c, anel, aura, ...copias, fagulhas].filter(Boolean);
  const seguir = () => {
    if (!s.active) return pecas.forEach((o) => o.setVisible(false));
    const some = !s.visible || u.caido, alfa = s.alpha, pulso = parado ? 0.5 : 0.5 + 0.5 * Math.sin(scene.time.now / 260);
    const alt = s.displayHeight, chao = s.y, fundo = s.depth - 0.5;
    pecas.forEach((o) => o.setVisible(!some));
    c.setPosition(s.x, chao - alt * topo + (parado ? 0 : pulso * 3)).setDepth(s.depth + 1).setAlpha(alfa);
    anel?.setPosition(s.x, chao - 5).setDepth(fundo - 0.2).setScale(0.92 + 0.16 * pulso).setAlpha(alfa * (0.65 + 0.35 * pulso));
    aura?.setPosition(s.x, chao - alt * 0.45).setDepth(fundo).setDisplaySize(u.alt * (1.35 + v * 0.1 + 0.08 * pulso), alt * (1.3 + v * 0.1 + 0.08 * pulso)).setAlpha(alfa * forca);
    const raio = (3.5 + 3 * pulso) * Math.max(0.7, k);
    copias.forEach((o, i) => {
      if (o.texture.key !== s.texture.key || o.frame.name !== s.frame.name) o.setTexture(s.texture.key, s.frame.name);
      o.setOrigin(s.originX, s.originY).setFlipX(s.flipX).setAngle(s.angle).setScale(s.scaleX, s.scaleY)
        .setPosition(s.x + VOLTA[i][0] * raio, chao + VOLTA[i][1] * raio).setDepth(fundo).setAlpha(alfa * (0.34 + 0.2 * pulso));
    });
    fagulhas?.setPosition(s.x, chao).setDepth(s.depth + 0.5).setAlpha(alfa);
    if (fagulhas) fagulhas.emitting = u.vivo && alfa > 0.5;
  };
  const parar = () => scene.events.off('postupdate', seguir);
  seguir();
  scene.events.on('postupdate', seguir);
  scene.events.once('shutdown', parar);
  return pecas;
}
