// Luta em 2x: acelera o relógio, os tweens e as animações da cena de luta. A escolha fica no aparelho, fora do jogo salvo.
// `normal(true)` volta a 1x enquanto o golpe de um monstro está no ar, para o tempo do aparo ser sempre o mesmo.
import { botao } from './interface.js';

const CHAVE = 'a-ultima-forja-ritmo';

// O botão fica logo à esquerda do de som.
export function controleDeRitmo(scene) {
  let dobro = false, segurado = false;
  try { dobro = localStorage.getItem(CHAVE) === '2'; } catch { /* sem armazenamento: 1x */ }
  const aplicar = () => {
    const k = dobro && !segurado ? 2 : 1;
    scene.time.timeScale = k;
    scene.tweens.timeScale = k;
    if (scene.anims) scene.anims.globalTimeScale = k; // as animações são do jogo inteiro: volta a 1 ao sair da luta
  };
  const rotulo = () => (dobro ? '2x' : '1x');
  const b = botao(scene, 1170, 50, 56, 60, rotulo(), () => {
    dobro = !dobro;
    try { localStorage.setItem(CHAVE, dobro ? '2' : '1'); } catch { /* sem armazenamento */ }
    b.rotular(rotulo()).marcar(dobro);
    aplicar();
  });
  b.marcar(dobro);
  scene.events?.once('shutdown', () => { if (scene.anims) scene.anims.globalTimeScale = 1; });
  aplicar();
  return { botao: b, normal(v) { segurado = v; aplicar(); } };
}
