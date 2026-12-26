// Antes da luta contra o Golem de Ferro: a conversa das brasas (uma vez) e a escolha de quem as leva. Recebe o grupo em campo e devolve a classe.
import { L, A, COR } from './cores.js';
import { texto, painel, botao, conversar } from './interface.js';
import { chapa } from './chapas.js';

// Vale para o jogo em andamento, e não vai para o salvo: quem repete a luta depois de perder vai direto à tela. Jogo novo e troca de
// conta passam pelo título, que desfaz a marca.
let ouvida = false;

export async function escolherPortador(scene, grupo) {
  if (grupo.length < 2) return grupo[0]; // sozinho, não há o que conversar nem escolher
  if (!ouvida) {
    await conversar(scene, 'f5-brasas');
    ouvida = true;
    scene.scene.get('Titulo').events.once('start', () => { ouvida = false; });
  }
  return new Promise((ok) => {
    const PASSO = 224, x0 = L / 2 - ((grupo.length - 1) * PASSO) / 2, y = A / 2;
    // o véu pega o toque, para nada do que está por baixo responder
    const veu = scene.add.rectangle(L / 2, A / 2, L, A, COR.noite, 0.72).setDepth(8000).setInteractive();
    const caixa = painel(scene, L / 2, y, Math.max(560, grupo.length * PASSO + 60), 470).setDepth(8001);
    const titulo = texto(scene, L / 2, y - 180, 'Quem leva as brasas?', 40, { titulo: true, color: COR.ouro }).setDepth(8002);
    let escolhido = null;
    const filete = scene.add.graphics().setDepth(8004);
    const cartas = grupo.map((cls, i) => {
      const x = x0 + i * PASSO;
      const carta = scene.add.image(x, y - 12, chapa(scene, 200, 240, 'comum')).setDepth(8002).setInteractive({ useHandCursor: true });
      const retrato = scene.add.image(x, y + 98, `retrato-${cls}`).setOrigin(0.5, 1).setDepth(8003);
      retrato.setScale(Math.min(210 / retrato.height, 188 / retrato.width));
      carta.on('pointerdown', () => {
        escolhido = cls;
        filete.clear().lineStyle(6, COR.ouroN, 1).strokeRect(x - 103, y - 135, 206, 246);
        levar.ligar(true);
      });
      return { cls, carta, retrato };
    });
    const levar = botao(scene, L / 2, y + 172, 320, 84, 'Levar', () => {
      for (const o of [veu, caixa, titulo, filete, levar, ...cartas.flatMap((c) => [c.carta, c.retrato])]) o.destroy();
      scene.escolha = null;
      ok(escolhido);
    }, { principal: true, tam: 34, prof: 8003 }).ligar(false);
    scene.escolha = { cartas, levar, titulo }; // o teste lê daqui
  });
}
