// Menu da luta por turnos: a câmera chega perto de quem age, os comandos saem em leque ao lado do herói e a ordem das vezes fica no alto.
// O cenário fica na câmera principal, que se move; o que é menu fica numa segunda câmera, parada (`naTela`).
import { L, A, COR } from './cores.js';
import { texto } from './interface.js';
import { chapa } from './chapas.js';
import { porIcone } from './icones.js';
import { desenharCusto } from './cargas.js';
import { tocar } from './som.js';

const cada = (o, f) => { f(o); o.list?.forEach((x) => cada(x, f)); };

export function prepararPalco(scene) {
  const cam = scene.cameras.main, menu = scene.cameras.add(0, 0, L, A, false, 'menu');
  const soNoCenario = (o) => { o.cameraFilter |= menu.id; };
  scene.children.list.forEach((o) => cada(o, soNoCenario));
  scene.events.on('addedtoscene', soNoCenario);
  scene.events.once('shutdown', () => scene.events.off('addedtoscene', soNoCenario));
  menu.fadeIn(350, 10, 7, 8);
  cam.on('camerafadeoutstart', () => menu.fadeOut(300, 10, 7, 8));
  let indo = null;
  return {
    naTela: (o) => { cada(o, (x) => { x.cameraFilter = cam.id; }); return o; },
    // `x`, `y`: canto de cima à esquerda do pedaço do cenário que aparece. Sem nada, volta à tela inteira.
    focar({ x = 0, y = 0, zoom = 1 } = {}, ms = 320) {
      const w = L / zoom, h = A / zoom, em = (v, max) => Math.min(max, Math.max(0, v));
      indo?.remove();
      indo = scene.tweens.add({ targets: cam, zoom, scrollX: em(x, L - w) + w / 2 - L / 2, scrollY: em(y, A - h) + h / 2 - A / 2, duration: ms, ease: 'Cubic.easeOut' });
      return { x: em(x, L - w), y: em(y, A - h), zoom }; // onde a câmera vai parar
    },
  };
}

// Tarja inclinada que some para a direita, desenhada uma vez por estado e tamanho.
const TARJAS = {
  comum: { corpo: [36, 22, 28], fim: 0.3, fio: '#c98f45' }, principal: { corpo: [168, 62, 20], fim: 0.35, fio: '#ffd98a' },
  sobre: { corpo: [240, 196, 107], fim: 0.75, fio: '#fff1cf' }, desligado: { corpo: [26, 20, 23], fim: 0.25, fio: '#4d3d33' },
};
const QUINA = 20;
function tarja(scene, w, h, tipo) {
  const nome = `tarja-${tipo}-${w}x${h}`;
  if (scene.textures.exists(nome)) return nome;
  const tex = scene.textures.createCanvas(nome, w, h), g = tex.getContext(), { corpo, fim, fio } = TARJAS[tipo];
  const cor = (a) => `rgba(${corpo.join()},${a})`, d = g.createLinearGradient(0, 0, w, 0);
  d.addColorStop(0, cor(0.96)); d.addColorStop(0.62, cor(0.9)); d.addColorStop(1, cor(fim));
  g.beginPath(); g.moveTo(QUINA, 0); g.lineTo(w, 0); g.lineTo(w - QUINA, h); g.lineTo(0, h); g.closePath();
  g.fillStyle = d; g.fill();
  const f = g.createLinearGradient(0, 0, w, 0);
  f.addColorStop(0, fio); f.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = f; g.fillRect(QUINA, 0, w - QUINA, 2); g.fillRect(0, h - 3, w - QUINA, 3);
  tex.refresh();
  return nome;
}

const TOQUE = 84; // altura mínima para o dedo, a mesma de `botao`
const losango = (g, x, y, r) => g.fillPoints([{ x, y: y - r }, { x: x + r, y }, { x, y: y + r }, { x: x - r, y }], true);
// Comando do leque. A posição é a da ponta esquerda, no meio da altura. `opc.icone`: nome em icones.js.
export function comando(scene, w, rotulo, cb, opc = {}) {
  const h = opc.alt ?? 62, ct = scene.add.container(0, 0).setDepth(7000).setRotation(opc.reto ? 0 : -0.05);
  let tipo = opc.principal ? 'principal' : 'comum';
  const f = scene.add.image(0, 0, tarja(scene, w, h, tipo)).setOrigin(0, 0.5), g = scene.add.graphics();
  const t = texto(scene, 66, -2, rotulo, opc.tam ?? 33, { titulo: true }).setOrigin(0, 0.5);
  const im = scene.add.image(0, 0, '__DEFAULT').setVisible(false); // o ícone passa um pouco da borda do losango
  const custo = scene.add.graphics(); // os losangos de quem gasta mais de uma ação
  ct.add([f, g, t, custo, im]); // a imagem segue sendo a última
  let icone = opc.icone, aceso = false, apertado = false;
  const pintar = () => {
    f.setTexture(tarja(scene, w, h, !ct.ligado ? 'desligado' : aceso ? 'sobre' : tipo)).setX(aceso ? 12 : 0);
    t.setColor(aceso ? '#241318' : COR.osso).setStroke(aceso ? '#f7d99a' : '#0a0708', aceso ? 0 : 4).setAlpha(ct.ligado ? 1 : 0.45).setX(aceso ? 78 : 66);
    const x = aceso ? 40 : 28;
    g.clear().fillStyle(COR.noite, 1); losango(g, x, 0, 35);
    g.fillStyle(ct.ligado ? COR.ouroN : 0x6d5a45, 1); losango(g, x, 0, 31);
    g.fillStyle(0x24161b, 1); losango(g, x, 0, 27);
    if (icone) porIcone(im, icone, x, 0, 50).setVisible(true).setAlpha(ct.ligado ? 1 : 0.45);
    custo.setAlpha(ct.ligado ? 1 : 0.45);
  };
  ct.ligado = true;
  f.setInteractive({ hitArea: new Phaser.Geom.Rectangle(0, (h - TOQUE) / 2, w, TOQUE), hitAreaCallback: Phaser.Geom.Rectangle.Contains, useHandCursor: true });
  const acender = (v) => { aceso = v && ct.ligado; pintar(); opc.aoAcender?.(aceso); };
  f.on('pointerover', (p) => { if (!p.wasTouch) acender(true); });
  f.on('pointerout', () => { apertado = false; acender(false); });
  f.on('pointerdown', (p, lx, ly, ev) => { ev.stopPropagation(); if (ct.ligado) { apertado = true; acender(true); } });
  f.on('pointerup', (p, lx, ly, ev) => { ev.stopPropagation(); const vale = apertado && ct.ligado; apertado = false; acender(false); if (vale) { tocar(scene, 'toque', 0.35); cb(); } });
  ct.ligar = (v) => { ct.ligado = v; if (!v) aceso = false; pintar(); return ct; };
  ct.rotular = (s) => { t.setText(s); t.setScale(Math.min(1, (w - 96) / t.width)); return ct; };
  ct.gasta = (acoes) => { desenharCusto(custo.clear(), w - 40, 20, acoes); return ct; };
  ct.desenho = (id) => { icone = id; pintar(); return ct; };
  ct.realcar = (v) => { tipo = v ? 'principal' : 'comum'; pintar(); return ct; };
  // aparece deslizando, um depois do outro
  ct.surgir = (x, y, i = 0) => {
    scene.tweens.killTweensOf(ct);
    ct.setVisible(true).setPosition(x - 46, y).setAlpha(0);
    scene.tweens.add({ targets: ct, x, alpha: 1, delay: i * 45, duration: 200, ease: 'Cubic.easeOut' });
    return ct;
  };
  pintar();
  return ct;
}

// Leque de comandos com a ponta esquerda em `x`, em torno da altura `y`. Os do meio avançam mais.
export function emLeque(lista, x, y, passo = 86) {
  const meio = (lista.length - 1) / 2, cy = Math.min(A - 58 - meio * passo, Math.max(150 + meio * passo, y));
  return lista.map((b, i) => { const p = { x: x + 34 * (1 - (meio ? (i - meio) / meio : 0) ** 2), y: cy + (i - meio) * passo }; b.surgir(p.x, p.y, i); return p; });
}

// Anel que fecha sobre quem vai receber o golpe e chega junto com ele, em `ms`. Fica dourado na hora de aparar.
export function anelDoGolpe(scene, alvo, ms, janela) {
  const g = scene.add.graphics().setDepth(8600), r = 34, hora = Math.min(ms, 650);
  let fim = false;
  scene.time.delayedCall(ms - hora, () => {
    if (fim) return;
    scene.tweens.addCounter({ from: 0, to: hora, duration: hora, onUpdate: (t) => {
      if (fim) return;
      const falta = hora - t.getValue(), x = alvo.spr.x, y = alvo.spr.y - alvo.alt / 2, ja = falta <= janela, cor = ja ? COR.ouroN : 0xffffff;
      g.clear().lineStyle(9, COR.noite, 0.7).strokeCircle(x, y, r).lineStyle(5, cor, 1).strokeCircle(x, y, r);
      g.lineStyle(ja ? 8 : 5, cor, ja ? 1 : 0.75).strokeCircle(x, y, r + falta * 0.16);
    } });
  });
  return () => { fim = true; g.destroy(); };
}

// Ordem das vezes: quem age agora, maior, e os próximos.
export function ordemDaLuta(scene, naTela, vagas = 7) {
  let dito = null;
  const casas = Array.from({ length: vagas }, (_, i) => {
    const lado = i ? 48 : 64, ct = scene.add.container(i ? 58 + i * 56 : 48, 48).setDepth(6900);
    const f = scene.add.image(0, 0, chapa(scene, lado, lado, 'casa')), rosto = scene.add.image(0, 0, 'retrato-warrior');
    ct.add([f, rosto]);
    return naTela(Object.assign(ct, { f, rosto, lado }));
  });
  return (lista) => {
    const chave = lista.map((u) => u.cls ?? `${u.tex}${u.casa.y}`).join();
    if (chave === dito) return;
    dito = chave;
    casas.forEach((c, i) => {
      const u = lista[i];
      c.setVisible(!!u);
      if (!u) return;
      c.f.setTexture(chapa(scene, c.lado, c.lado, 'casa-cheia', i ? (u.heroi ? '#c98f45' : '#a3303a') : '#ff7a2a'));
      c.rosto.setTexture(u.heroi ? `retrato-${u.cls}` : u.tex);
      const { width: w, height: h } = c.rosto.frame, r = u.heroi ? 0.46 : 1; // do herói, só a cabeça e os ombros
      c.rosto.setOrigin(0.5, u.heroi ? r / 2 : 0.5).setScale((c.lado * 0.82) / (Math.max(w, h) * r)).setCrop(w * (1 - r) / 2, 0, w * r, h * r);
    });
  };
}
