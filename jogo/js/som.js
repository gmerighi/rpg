// Música: as de vitória e derrota (três de cada, sorteadas), a do mapa e a da forja (no mesmo compasso, as da landing), as de cada região (três, sorteadas), a das lutas e a do chefe; efeitos, os volumes e o botão do som.
import { COR, L } from './cores.js';
import { chapa } from './chapas.js';

const CAMADAS = { misterio: 48, forja: 48, luta: 24 * 240 / 130, chefe: 48 * 240 / 150 }; // duração do laço, em s (compassos inteiros)
const EFEITOS = ['espada', 'martelo', 'flecha', 'fogo', 'explosao', 'pulo', 'gosma', 'tapa', 'poca', 'nivel', 'item', 'derrota', 'toque', 'adaga', 'cuspe', 'chicote', 'marreta', 'engolir', 'chiado', 'sino-lanca', 'sino-acerta', 'lanterna', 'flecha-acerta', 'defesa', 'critico', 'erra', 'melhorar', 'livro', 'comprar', 'equipar'];
// Os monstros com som próprio: `<nome>-ataque`, `-dano` e `-queda`.
export const SOM_DE = { 'ghost-wraith': 'espectro', 'ice-elemental': 'gelo', 'dark-knight': 'cavaleiro', 'shadow-stalker': 'espreitador', 'fire-elemental': 'fogo', 'blue-flame-elemental': 'azul', 'glacial-golem': 'gelo' };
EFEITOS.push(...[...new Set(Object.values(SOM_DE))].flatMap((n) => ['ataque', 'dano', 'queda'].map((q) => `${n}-${q}`)));
// Uma por magia (`som-m-<id>`); as que não têm arquivo próprio usam o de outra, em outro tom.
const DAS_MAGIAS = ['golpe-forte', 'muralha', 'provocar', 'quebra-guarda', 'redemoinho', 'chama', 'lanca', 'manto', 'furia', 'meteoro', 'fumaca', 'flecha-dupla', 'veneno', 'sombras', 'marcar', 'chuva',
  'martelada', 'casca', 'abalo', 'reforjar', 'terremoto', 'cura', 'levantar', 'luz', 'dreno'];
const EMPRESTADO = { fonte: ['cura', 0.9], bencao: ['cura', 1.12], purificar: ['cura', 1.25], favor: ['dreno', 0.82],
  'golpe-de-luz': ['luz', 1.1], guardar: ['muralha', 1.12], escudada: ['quebra-guarda', 0.88], clarao: ['luz', 0.85] };
const FINAIS = ['vitoria', 'derrota'], VERSOES = 3; // músicas da tela de resultado
const REGIOES = { floresta: [72, 72, 72], ruinas: [68.57, 54.86, 54.86] }, VOLTAS = 2; // região com música própria: duração do laço de cada uma, em s, e quantas voltas até sortear outra
const VOLUME = 0.5, FADE = 1400; // ms para uma camada entrar ou sair por completo
const CHAVE = 'a-ultima-forja-som', CHAVE_VOLUMES = 'a-ultima-forja-volumes';
export const NIVEIS = 5;

let faixas = null, atual = null;
// guardado aqui porque o Phaser só atualiza sound.mute depois do primeiro toque na página
export let mudo = false;
try { mudo = localStorage.getItem(CHAVE) === '0'; } catch { /* sem armazenamento: começa ligado */ }
// de 0 a NIVEIS; sem registro, o máximo, que é como o jogo sempre tocou
export const volumes = { musica: NIVEIS, efeitos: NIVEIS };
try {
  const v = JSON.parse(localStorage.getItem(CHAVE_VOLUMES));
  for (const k of Object.keys(volumes)) if (Number.isInteger(v?.[k]) && v[k] >= 0 && v[k] <= NIVEIS) volumes[k] = v[k];
} catch { /* sem armazenamento ou registro estragado */ }
const daMusica = () => VOLUME * volumes.musica / NIVEIS;
export function porVolume(qual, n) {
  volumes[qual] = n;
  try { localStorage.setItem(CHAVE_VOLUMES, JSON.stringify(volumes)); } catch { /* sem armazenamento */ }
}
export function alternarSom(scene) {
  mudo = !mudo;
  scene.sound.setMute(mudo);
  try { localStorage.setItem(CHAVE, mudo ? '0' : '1'); } catch { /* sem armazenamento */ }
}

export function carregarSons(scene) {
  for (const n of [...Object.keys(CAMADAS), ...EFEITOS, ...DAS_MAGIAS.map((m) => `m-${m}`)]) scene.load.audio(`som-${n}`, `som/${n}.mp3`);
  // estas ficam guardadas comprimidas e só abrem na hora de tocar: as seis abertas ocupariam uns 60 MB
  for (const n of FINAIS) for (let i = 1; i <= VERSOES; i++) scene.load.binary(`final-${n}-${i}`, `som/${n}-${i}.mp3`);
  for (const n of Object.keys(REGIOES)) for (let i = 1; i <= VERSOES; i++) scene.load.binary(`regiao-${n}-${i}`, `som/${n}-${i}.mp3`);
}
export const temMusica = (regiao) => Object.hasOwn(REGIOES, regiao);

// Muda o clima aos poucos. A música é do jogo, e não da cena, então atravessa as trocas de tela sem recomeçar.
export function clima(scene, nome) {
  pararFinal(scene);
  // a luta entra sempre do começo da música dela; as outras seguem de onde estavam
  if (temMusica(nome) && scene.game.sound.context) { atual = nome; musicaRegiao(scene, nome); if (faixas) return; }
  if (faixas && nome !== atual && (nome === 'luta' || nome === 'chefe') && !faixas[nome].volume) faixas[nome].play('laco');
  atual = nome;
  if (faixas) return;
  const { sound, events } = scene.game;
  sound.setMute(mudo);
  faixas = Object.fromEntries(Object.entries(CAMADAS).map(([n, duration]) => {
    const f = sound.add(`som-${n}`);
    // o arquivo tem 0,25 s de sobra em cada ponta, para o corte do MP3 não aparecer na emenda
    f.addMarker({ name: 'laco', start: 0.25, duration, config: { loop: true, volume: 0 } });
    f.play('laco');
    return [n, f];
  }));
  events.on('step', (t, dt) => Object.entries(faixas).forEach(([n, f]) => {
    const alvo = n === atual ? daMusica() : 0, d = alvo - f.volume, passo = Math.min(dt, 100) / FADE * VOLUME;
    if (d) f.setVolume(Math.abs(d) <= passo ? alvo : f.volume + Math.sign(d) * passo);
  }));
}

// Uma das três versões, sem repetir a anterior.
const anterior = {};
function sortear(nome) {
  return anterior[nome] = Phaser.Utils.Array.GetRandom(Array.from({ length: VERSOES }, (_, i) => i + 1).filter((i) => i !== anterior[nome]));
}

// Música da região: abre só a sorteada (aberta, cada uma ocupa uns 30 MB) e, depois de VOLTAS, abaixa e sorteia outra.
// Quem sai da região faz a música abaixar; se voltar antes do silêncio, ela sobe de novo.
let regiao = null;
function musicaRegiao(scene, nome) {
  if (regiao?.nome === nome) return;
  const { sound, cache, events } = scene.game, versao = sortear(nome), chave = `regiao-${nome}-${versao}`, dado = cache.binary.get(chave);
  if (!dado) return;
  const esta = regiao = { nome, chave, som: null };
  const largar = () => { if (regiao === esta) regiao = null; };
  sound.context.decodeAudioData(dado.slice(0)).then((aberta) => {
    if (atual !== nome || regiao !== esta) { largar(); return; } // já saiu de lá
    cache.audio.add(chave, aberta);
    const som = esta.som = sound.add(chave);
    let voltas = 0;
    som.on('looped', () => voltas++);
    som.addMarker({ name: 'laco', start: 0.25, duration: REGIOES[nome][versao - 1], config: { loop: true, volume: 0 } });
    som.play('laco');
    const passar = (t, dt) => {
      // `regiao !== esta`: já se passou a outra região; voltando antes do silêncio, a antiga não sobe junto da nova
      const minha = regiao === esta, quer = minha && atual === nome && voltas < VOLTAS, alvo = quer ? daMusica() : 0, d = alvo - som.volume, passo = Math.min(dt, 100) / FADE * VOLUME;
      if (d) som.setVolume(Math.abs(d) <= passo ? alvo : som.volume + Math.sign(d) * passo);
      if (som.volume || quer) return;
      events.off('step', passar);
      som.destroy();
      cache.audio.remove(chave);
      largar();
      if (minha && atual === nome) musicaRegiao(scene, nome);
    };
    events.on('step', passar);
  }).catch(largar);
}
export const regiaoTocando = () => (regiao?.som?.isPlaying ? regiao.chave : null);

// Vitória ou derrota: sorteia uma das três, sem repetir a anterior, e toca até a próxima chamada de `clima`.
let final = null;
export function musicaFinal(scene, nome) {
  pararFinal(scene);
  atual = null; // as outras músicas abaixam sozinhas
  const { sound, cache } = scene.game, chave = `final-${nome}-${sortear(nome)}`, dado = cache.binary.get(chave);
  if (!dado || !sound.context) return; // sem Web Audio não há como abrir
  const este = final = { nome: chave, som: null };
  sound.context.decodeAudioData(dado.slice(0)).then((aberta) => {
    if (final !== este) return; // já saiu da tela
    cache.audio.add(chave, aberta);
    este.som = sound.add(chave);
    este.som.addMarker({ name: 'laco', start: 0.25, duration: aberta.duration - 0.5, config: { loop: true, volume: daMusica() } });
    este.som.play('laco');
  }).catch(() => {});
}
function pararFinal(scene) {
  const f = final;
  final = null;
  if (!f?.som) return;
  const { events, cache } = scene.game;
  const baixar = (t, dt) => {
    const v = f.som.volume - Math.min(dt, 100) / 600 * VOLUME;
    if (v > 0) { f.som.setVolume(v); return; }
    events.off('step', baixar);
    f.som.destroy();
    if (final?.nome !== f.nome) cache.audio.remove(f.nome);
  };
  events.on('step', baixar);
}
export const finalTocando = () => (final?.som?.isPlaying ? final.nome : null);

const ultimo = {};
export function tocar(scene, nome, volume = 0.6, tom = 1) {
  const agora = performance.now();
  if (agora - (ultimo[nome] ?? -1e9) < 60) return; // golpe em grupo acerta todos juntos: um som só
  ultimo[nome] = agora;
  scene.sound.play(`som-${nome}`, { volume: volume * volumes.efeitos / NIVEIS, rate: tom, detune: ['nivel', 'item', 'derrota'].includes(nome) ? 0 : Math.random() * 240 - 120 });
}

export function tocarMagia(scene, id) {
  const [nome, tom] = EMPRESTADO[id] ?? [id, 1];
  tocar(scene, `m-${nome}`, 0.7, tom);
}

export function desenharFalante(g, calado) {
  g.clear().fillStyle(COR.ouroN, 1).fillRect(-14, -5, 7, 10).fillTriangle(-9, 0, 1, -11, 1, 11).lineStyle(3, COR.ouroN, 1);
  if (calado) g.lineBetween(6, -5, 15, 5).lineBetween(15, -5, 6, 5);
  else for (const r of [7, 13]) g.beginPath().arc(2, 0, r, -0.8, 0.8).strokePath();
}

// Abre o painel do som (volumes.js) e para a cena por baixo até ele fechar.
export function botaoSom(scene, x = L - 50, y = 50) {
  const ct = scene.add.container(x, y).setDepth(7000);
  const f = scene.add.image(0, 0, chapa(scene, 60, 60, 'comum')), g = scene.add.graphics();
  ct.add([f, g]);
  desenharFalante(g, mudo);
  f.setInteractive({ useHandCursor: true }).on('pointerdown', (p, lx, ly, ev) => {
    ev.stopPropagation();
    scene.events.once('resume', () => desenharFalante(g, mudo));
    scene.scene.launch('Volumes', { de: scene.scene.key });
    scene.scene.bringToTop('Volumes');
    scene.scene.pause();
  });
  return ct;
}
