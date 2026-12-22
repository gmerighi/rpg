// Música em três camadas no mesmo compasso (as da landing), efeitos e o botão de ligar e desligar.
import { COR, L } from './cores.js';
import { chapa } from './chapas.js';

const CAMADAS = ['misterio', 'tensao', 'forja'];
const EFEITOS = ['espada', 'martelo', 'flecha', 'fogo', 'explosao', 'pulo', 'gosma', 'tapa', 'poca', 'nivel', 'item', 'derrota', 'toque', 'adaga'];
// volume de cada camada, na ordem de CAMADAS
const CLIMAS = { misterio: [1, 0, 0], luta: [0.7, 0.75, 0], chefe: [0.45, 1, 0], forja: [0, 0, 1] };
const VOLUME = 0.5, FADE = 1400; // ms para uma camada entrar ou sair por completo
const CHAVE = 'a-ultima-forja-som';

let faixas = null, alvo = [0, 0, 0];
// guardado aqui porque o Phaser só atualiza sound.mute depois do primeiro toque na página
export let mudo = false;
try { mudo = localStorage.getItem(CHAVE) === '0'; } catch { /* sem armazenamento: começa ligado */ }

export function carregarSons(scene) {
  for (const n of [...CAMADAS, ...EFEITOS]) scene.load.audio(`som-${n}`, `som/${n}.mp3`);
}

// Muda o clima aos poucos. A música é do jogo, e não da cena, então atravessa as trocas de tela sem recomeçar.
export function clima(scene, nome) {
  alvo = CLIMAS[nome].map((v) => v * VOLUME);
  if (faixas) return;
  const { sound, events } = scene.game;
  sound.setMute(mudo);
  faixas = CAMADAS.map((n) => {
    const f = sound.add(`som-${n}`);
    // o arquivo tem 0,25 s de sobra em cada ponta, para o corte do MP3 não aparecer na emenda
    f.addMarker({ name: 'laco', start: 0.25, duration: 48, config: { loop: true, volume: 0 } });
    f.play('laco');
    return f;
  });
  events.on('step', (t, dt) => faixas.forEach((f, i) => {
    const d = alvo[i] - f.volume, passo = Math.min(dt, 100) / FADE * VOLUME;
    if (d) f.setVolume(Math.abs(d) <= passo ? alvo[i] : f.volume + Math.sign(d) * passo);
  }));
}

const ultimo = {};
export function tocar(scene, nome, volume = 0.6) {
  const agora = performance.now();
  if (agora - (ultimo[nome] ?? -1e9) < 60) return; // golpe em grupo acerta todos juntos: um som só
  ultimo[nome] = agora;
  scene.sound.play(`som-${nome}`, { volume, detune: ['nivel', 'item', 'derrota'].includes(nome) ? 0 : Math.random() * 240 - 120 });
}

export function botaoSom(scene, x = L - 50, y = 50) {
  const ct = scene.add.container(x, y).setDepth(7000);
  const f = scene.add.image(0, 0, chapa(scene, 60, 60, 'comum')), g = scene.add.graphics();
  ct.add([f, g]);
  const desenhar = () => {
    g.clear().fillStyle(COR.ouroN, 1).fillRect(-14, -5, 7, 10).fillTriangle(-9, 0, 1, -11, 1, 11).lineStyle(3, COR.ouroN, 1);
    if (mudo) g.lineBetween(6, -5, 15, 5).lineBetween(15, -5, 6, 5);
    else for (const r of [7, 13]) g.beginPath().arc(2, 0, r, -0.8, 0.8).strokePath();
  };
  desenhar();
  f.setInteractive({ useHandCursor: true }).on('pointerdown', (p, lx, ly, ev) => {
    ev.stopPropagation();
    mudo = !mudo;
    scene.sound.setMute(mudo);
    try { localStorage.setItem(CHAVE, mudo ? '0' : '1'); } catch { /* sem armazenamento */ }
    desenhar();
  });
  return ct;
}
