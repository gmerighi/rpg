// Só nas lutas soltas do mapa, em turnos: fugir e lutar no automático. Os botões ficam no alto, à esquerda do 1x.
import { HEROIS, PARTES, ataquesDe, daTempo } from './dados.js';
import { fugir } from './progresso.js';
import { runicoPronto } from './runas.js';
import { botao, trocarCena } from './interface.js';

export const AUTO = { mp: 0.6, defende: 0.35, desliga: 0.3 }; // frações do MP e da vida

export function controlesDaSolta(s, naTela) {
  s.auto = false; // não fica guardada: toda luta começa na mão
  const bFugir = naTela(botao(s, 976, 50, 100, 60, 'Fugir', () => escapar(s)));
  const bAuto = naTela(botao(s, 1084, 50, 100, 60, 'Auto', () => {
    s.auto = !s.auto;
    bAuto.marcar(s.auto);
    // ligada com o menu aberto ou escolhendo o alvo, já joga esta vez
    if (s.auto && ([...s.bs, ...s.bMagias].some((b) => b.visible) || s.aoEscolher || s.frascos)) jogarSozinho(s);
  }));
  return {
    bFugir, bAuto,
    atualizar() {
      const fraco = s.herois.some((h) => h.vida < h.max * AUTO.desliga);
      if (fraco && s.auto) { s.auto = false; bAuto.marcar(false); }
      bAuto.ligar(!fraco);
      const ver = !s.fim && !s.ficha; // a ficha do monstro ocupa o alto da tela
      bFugir.setVisible(ver); bAuto.setVisible(ver);
    },
  };
}

// Ataque comum no monstro de menor vida; golpe rúnico assim que carrega; habilidade com MP de sobra; defende quando é o alvo e está fraco. Sem poção e sem apoio.
export function jogarSozinho(s) {
  const u = s.ativo, vivos = s.vivos(false).sort((a, b) => a.vida - b.vida);
  s.esconder();
  if (u.vida < u.max * AUTO.defende && vivos.some((e) => e.golpe?.alvo === u && !e.dentro)) return s.defender();
  if (u.runico && runicoPronto(u.carga)) return s.runico(u, vivos[0]);
  const hab = u.magias.find((m) => m.id === HEROIS[u.cls].hab?.id), golpe = hab && daTempo(u, hab) && u.mp >= hab.custo && u.mp >= u.mpMax * AUTO.mp ? hab : ataquesDe(u.cls).at(-1);
  if (golpe.todos) return s.agir(u, vivos, golpe);
  const parte = Object.keys(PARTES).sort((a, b) => (b === 'nucleo') - (a === 'nucleo')).find((p) => !vivos[0].fechadas.has(p)) ?? 'nucleo';
  return s.agir(u, [vivos[0]], golpe, parte);
}

// Foge sempre que se toca. A cena para onde está: nada do que estava em curso acontece depois.
function escapar(s) {
  if (s.fim || !s.vivos(true).length || !s.vivos(false).length) return;
  s.fim = true;
  s.time.removeAllEvents();
  s.tweens.killAll();
  fugir(s.herois);
  s.volta.aoFugir?.();
  if (s.volta.cidade) trocarCena(s, 'Cidade', s.volta.cidade); else trocarCena(s, 'Mapa');
}
