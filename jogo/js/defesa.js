// A luta de defesa de um posto (postos.js): a obra, as torres do jogador e as ondas. São métodos da cena Tatico (`this` é a cena), como os da torre.
import { LUGARES, POR_NIVEL, fatorNaLuta, rolar } from './dados.js';
import { DEFESA, POSTOS, OBRAS } from './postos.js';
import { jogo, gancho, vencer, lutaDaDefesa, postoDe, emCampo } from './progresso.js';
import { vencerNaConta } from './conta.js';
import { trocarCena, espera, tween } from './interface.js';
import { ferir, pular, dispensar } from './combate.js';
import { tocar } from './som.js';
import { terminarLuta } from './partidas.js';
import { dist, chave, OY, C } from './grade.js';
import { COR } from './cores.js';
import { derrota } from './cenas/turnos.js';
import { VERSAO } from './versao.js';

// Ninguém nasce logo abaixo de outro: a barra de vida de quem está em cima cobriria o rosto do de baixo. Vale para as ondas
// e para as casas das torres (DEFESA.torres): a torre tem mais de duas casas de altura, e as das duas primeiras ficam atrás dos heróis.
export const HEROIS_NA_DEFESA = { warrior: [3, 2], dwarf: [3, 4], mage: [2, 2], rogue: [2, 4], priestess: [2, 0], necromancer: [2, 6], paladin: [3, 6] };
const ENTRADAS = [[11, 3], [11, 1], [11, 5], [10, 2], [10, 4], [10, 0], [10, 6], [11, 0], [11, 2], [11, 4], [11, 6], [10, 1], [10, 3], [10, 5]];
const ENTRADAS_DO_GRANDE = [...ENTRADAS, [9, 1], [9, 3], [9, 5]]; // oito de uma vez pedem mais casas com folga
const OBRA_EM = [0, 2], PASSOS = 3;
const ARTE = { obra: { larg: 168, alt: 190 }, torre: { alt: 165, recuo: 16 } }; // bem maior que um herói (perto de 95); `recuo`: na coluna 1, chega para o lado para não cobrir quem está à direita

// A obra atacada: { lugar, tipo, nivel }, ou null sem ataque.
function obraAtacada(regiao) {
  const p = postoDe(regiao), o = p?.ataque && p.obras[p.ataque.lugar];
  return o && Object.hasOwn(OBRAS, o.tipo) ? { lugar: p.ataque.lugar, tipo: o.tipo, nivel: o.nivel } : null;
}
const artes = ({ tipo, nivel }) => [`${tipo}-${nivel}`, `${tipo}-danificada`];
// `lugar`: o fundo da luta e o da tela de vitória (na Floresta, a clareira do Goblin Mago; nos Campos, o campo do Slime Vermelho).
export const fundoDaDefesa = (regiao) => { const { lugar } = POSTOS[regiao].defesa; return { modo: 'defesa', obst: [], lugar, ...LUGARES[lugar] }; };

export const defesa = {
  // No `preload`: só a arte da obra atacada, e só quando há defesa. Devolve os monstros, para as folhas animadas.
  carregarDefesa(regiao) {
    const o = obraAtacada(regiao);
    if (!o) return [];
    for (const k of artes(o)) if (!this.textures.exists(`posto-${k}`)) this.load.image(`posto-${k}`, `img/postos/${k}.webp?v=${VERSAO}`);
    return lutaDaDefesa(regiao).inimigos;
  },
  // Antes de `fotografarLuta`: diz se há o que defender.
  podeDefender(regiao) { return !!obraAtacada(regiao); },
  // A força sobe com a média do grupo, a partir do piso; a dificuldade não mexe na obra nem na torre.
  montarDefesa(regiao, torres) {
    const luta = lutaDaDefesa(regiao), d = POSTOS[regiao].defesa, k = (1 + POR_NIVEL * (luta.piso - 1)) / (1 + POR_NIVEL * (d.piso - 1));
    Object.assign(this, { luta, regiao, onda: 0, fila: [], ondas: luta.ondas.map((monstros, i) => ({ n: i + 1, monstros })).filter((o) => o.monstros.length) });
    this.obra = this.erguerObra(obraAtacada(regiao), Math.round(d.obra * k));
    // as casas pedidas que forem marcadas; o que faltar vem das primeiras livres
    const quantas = Math.min(2, postoDe(regiao).torres), marcadas = DEFESA.torres.map(String);
    const pedidas = jogo.luta?.casas ?? torres; // ao retomar, as da foto
    const casas = [...new Set([...(Array.isArray(pedidas) ? pedidas.map(String) : []).filter((t) => marcadas.includes(t)), ...marcadas])].slice(0, quantas);
    this.vigias = casas.map((t) => this.erguerVigia(...t.split(',').map(Number), Math.round(d.torre * k)));
  },
  erguerObra(o, vida) {
    const p = this.pe({ tam: 2 }, ...OBRA_EM), [inteira, caida] = artes(o).map((a) => `posto-${a}`);
    // sem internet e sem a cópia da arte, a torre (que já veio na abertura) fica no lugar
    const spr = this.add.image(p.x, p.y, this.textures.exists(inteira) ? inteira : 'torre-nossa').setOrigin(0.5, 1).setDepth(p.y);
    spr.setScale(Math.min(ARTE.obra.larg / spr.width, ARTE.obra.alt / spr.height));
    const u = { tex: 'obra', heroi: false, vivo: true, aliado: true, spr, alt: spr.displayHeight, esc: spr.scaleY };
    u.estrutura = () => {
      if (u.vivo) { this.tweens.add({ targets: u.spr, x: p.x + 6, duration: 45, yoyo: true, repeat: 2 }); return; }
      if (this.textures.exists(caida)) u.spr.setTexture(caida);
      this.poeira(p.x, p.y - 40, 9);
      tocar(this, 'explosao', 0.9);
      this.cameras.main.shake(350, 0.01);
    };
    Object.defineProperty(u, 'provocado', { get: () => null, set() {} });
    return this.por(u, { vida, atk: 0 }, ...OBRA_EM, 2, 1, 0);
  },
  // A torre do jogador ocupa a casa e não é alvo: entra como obstáculo, e não como unidade.
  erguerVigia(c, r, atk) {
    const p = this.pe({ tam: 1 }, c, r), x = p.x - (c === 1 ? ARTE.torre.recuo : 0), k = ARTE.torre.alt / 104; // `k`: a sombra, na proporção
    // desenhada como se estivesse três linhas acima: quem anda atrás dela aparece na frente, e ninguém some
    const spr = this.add.image(x, p.y, 'torre-nossa').setOrigin(0.5, 1).setDepth(p.y - 3 * C);
    spr.setScale(ARTE.torre.alt / spr.height);
    // sombra escura atrás: sem ela a torre se confunde com a carroça do fundo
    const sombra = this.add.graphics().setDepth(spr.depth - 1), meio = p.y - ARTE.torre.alt * 0.45;
    for (let i = 0; i < 12; i++) sombra.fillStyle(COR.noite, 0.025).fillEllipse(x, meio, (104 - i * 5) * k, (128 - i * 5) * k); // em degraus finos, sem anéis à vista
    sombra.fillStyle(COR.noite, 0.35).fillEllipse(x, p.y - 4, 74 * k, 20 * k); // e a do chão
    this.obst.add(chave(c, r));
    return { c, r, atk, spr, sombra };
  },

  // Cada torre atira uma vez, no monstro mais perto da obra.
  async atirarVigias() {
    for (const v of this.vigias) {
      const alvo = this.vivos(false).sort((a, b) => dist(a, this.obra) - dist(b, this.obra) || a.vida - b.vida)[0];
      if (!alvo) return;
      await this.flecha(alvo.spr.x, alvo.spr.y - alvo.alt / 2, { x: v.spr.x, y: OY + (v.r + 1) * C - 10 - ARTE.torre.alt * 0.8 });
      await ferir(this, alvo, rolar(v.atk));
    }
  },

  // No começo de cada rodada do jogador: a onda da vez entra na fila, e a fila entra até o teto de vivos.
  async chegarOndas(rodada) {
    if (DEFESA.rodadas.includes(rodada) && this.ondas.length) {
      const { n, monstros } = this.ondas.shift();
      this.onda = n;
      this.nomeChefe.setText(`Onda ${n} de ${this.luta.ondas.length}`);
      this.fila.push(...monstros);
    }
    const entrando = [];
    const livre = ([c, r]) => !this.em(c, r) && !this.obst.has(chave(c, r)), folgada = ([c, r]) => !this.em(c, r - 1) && !this.em(c, r + 1);
    const grande = this.luta.grande ? POSTOS[this.regiao].defesa.grande : null, teto = grande?.vivos ?? DEFESA.vivos, casas = grande ? ENTRADAS_DO_GRANDE : ENTRADAS;
    while (this.fila.length && this.vivos(false).length < teto) {
      // primeiro a casa sem ninguém logo acima ou abaixo; as outras, só se não houver
      const casa = casas.find((q) => livre(q) && folgada(q)) ?? casas.find(livre);
      if (!casa) break;
      const [c, r] = casa, tex = this.fila.shift(), u = this.inimigo(tex, c, r, 1, PASSOS, undefined, fatorNaLuta({ ...this.luta, inimigos: [tex] }, 0) * ((grande ?? POSTOS[this.regiao].defesa).forca[jogo.dificuldade] ?? 1)), { x, y } = u.spr;
      u.spr.setPosition(x + 260, y);
      entrando.push(pular(this, u, x, y, 80));
    }
    await Promise.all(entrando);
  },

  // Vence sem onda por vir e sem monstro vivo; perde com a obra no chão ou sem herói de pé.
  acabouDefesa() {
    const perdeu = !this.obra.vivo || !this.vivos(true).length;
    if (!perdeu && (this.ondas.length || this.fila.length || this.vivos(false).length)) return false;
    this.fim = true; this.soltar();
    this.todos.forEach(dispensar); this.bFim.setVisible(false);
    if (perdeu) { derrota(this); return true; }
    terminarLuta('vitoria');
    const herois = this.todos.filter((u) => u.heroi), lugar = POSTOS[this.regiao].defesa.lugar, mostrar = (ganho) => this.time.delayedCall(900, () => trocarCena(this, 'Resultado', { ganho, lugar }));
    if (gancho.conta) vencerNaConta({ herois }).then(mostrar); else mostrar(vencer(this.luta, { herois }));
    return true;
  },
  // Quem o monstro procura sem provocação: o herói encostado mais fraco; senão, a obra.
  alvoNaDefesa(e) { return this.vivos(true).filter((h) => dist(e, h) === 1).sort((a, b) => a.vida - b.vida)[0] ?? this.obra; },
};
