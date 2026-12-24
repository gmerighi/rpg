// Aparar na luta do chefe: vale para o golpe de um alvo só (o do chefe e o dos ajudantes), não para as áreas marcadas.
// Mesmo anel e mesma janela das lutas em turnos.
import { APARAR, HEROIS, ataquesDe, rolarGolpe } from './dados.js';
import { forcaDosMonstros, rende } from './progresso.js';
import { espera } from './interface.js';
import { posar, ferir, golpear, adagar, aDistancia, PROJETEIS } from './combate.js';
import { anelDoGolpe } from './comando.js';
import { atkDe } from './habilidades.js';
import { dist } from './grade.js';
import { Turnos, CHEGA } from './cenas/turnos.js';

const PUNHO = 845; // ms do salto do Slime Vermelho até o punho cair, depois de erguido
const AVISO = 650; // o mínimo que o anel fica na tela antes da bola de fogo chegar

export function prepararAparo(s) {
  s.toque = null; s.guarda = false;
  const tocou = () => { if (s.guarda && s.toque === null) s.toque = s.time.now; }; // vale só o primeiro toque de cada golpe
  s.input.on('pointerdown', tocou);
  s.input.keyboard?.on('keydown-SPACE', tocou);
}

// Arma o aparo de um golpe de `e` em `alvo`, desde o começo dele até acertar, sempre em 1x.
export function armarAparo(s, e, alvo) {
  const { aparar: janela } = forcaDosMonstros();
  let fechar = null, aparou = false;
  s.ritmo?.normal(true);
  s.toque = null; s.guarda = true;
  const anel = (ms) => {
    s.anelAte = s.time.now + ms; // quando o anel fecha: o teste compara com a hora em que o golpe acerta
    fechar = anelDoGolpe(s, alvo, ms, janela);
  };
  return {
    anel,
    punho() { anel(PUNHO); },
    investida(goblin) { anel(goblin ? CHEGA.facada : CHEGA.chicote); },
    // a bola de fogo leva o tempo da distância: de perto, o Mago segura o cajado antes de soltar
    async fogo() {
      const p = { x: alvo.spr.x, y: alvo.spr.y - alvo.alt / 2 }, lado = p.x > e.spr.x + 4 ? 1 : -1;
      const voo = Math.max(140, Math.hypot(p.x - (e.spr.x + lado * e.alt * 0.25), p.y - (e.spr.y - e.alt * 0.65)) / PROJETEIS['bola-de-fogo'].vel);
      anel(Math.max(AVISO, voo) + 25);
      if (voo >= AVISO) return;
      e.base = 'erguer'; posar(e);
      await espera(s, AVISO - voo);
    },
    // Na hora do golpe: diz se foi aparado.
    aparou() {
      if (!s.guarda) return aparou;
      s.guarda = false; fechar?.();
      s.ritmo?.normal(false);
      aparou = s.toque !== null && s.time.now - s.toque <= janela;
      if (aparou) Turnos.prototype.mostrarAparo.call(s, alvo);
      return aparou;
    },
    // Quem aparou revida, se o monstro estiver ao alcance.
    async revidar() {
      if (!aparou || !e.vivo || !alvo.vivo || dist(alvo, e) > alvo.alc) return;
      const lista = ataquesDe(alvo.cls), perto = dist(alvo, e) === 1;
      const golpe = { ...(lista.find((g) => !!g.perto === perto) ?? lista[0]), mult: APARAR.contra, critico: null };
      const dx = e.spr.x - alvo.spr.x, dy = e.spr.y - alvo.spr.y, avanco = { dx: dx * 0.35, dy: dy * 0.35 };
      const acertar = (a) => ferir(s, a, rolarGolpe(atkDe(alvo, golpe), golpe).dano * rende(a.tex, HEROIS[alvo.cls].tipo));
      if (dx) alvo.spr.setFlipX(dx < 0);
      if (golpe.perto) await adagar(s, alvo, e, acertar, avanco);
      else await golpear(s, alvo, [e], acertar, aDistancia(alvo.cls) ? null : avanco);
    },
  };
}
