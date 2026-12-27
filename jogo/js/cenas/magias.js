// As magias de um herói, abertas pela mochila: as que ele leva para a luta e as guardadas. Toca numa e na outra para trocar.
import { jogo, conhecidas, magiasEmUso, espacosDoHeroi, trocarMagia } from '../progresso.js';
import { descricaoDe } from '../magias.js';
import { HEROIS, lugarDaEtapa } from '../dados.js';
import { L, COR } from '../cores.js';
import { texto, fundo, painel, botao, trocarCena, entrar } from '../interface.js';
import { casaItem } from '../pecas.js';
import { textura } from '../icones.js';
import { tocar } from '../som.js';

// O nome do ícone em icones.js: sem o campo, é o próprio id (muralha e provocar). A Tenda usa o mesmo.
export const iconeDe = (m) => m.icone ?? m.id;

export class Magias extends Phaser.Scene {
  constructor() { super('Magias'); }
  // `volta`: o estado da mochila, para ela reabrir onde estava
  create({ cls, volta }) {
    entrar(this);
    fundo(this, lugarDaEtapa(jogo.etapa).fundo, 0x39426b);
    texto(this, L / 2, 42, 'Magias', 44, { titulo: true, color: COR.ouro });
    botao(this, 1170, 42, 160, 60, 'Voltar', () => trocarCena(this, 'Mochila', volta), { principal: true });
    painel(this, L / 2, 395, 940, 610);
    casaItem(this, 252, 156, { lado: 96, img: `retrato-${cls}` });
    texto(this, 318, 156, HEROIS[cls].nome, 34, { titulo: true, color: COR.ouro }).setOrigin(0, 0.5);
    this.estado = { cls, sai: null, entra: null, foco: null };
    this.conteudo = this.add.container();
    this.desenhar();
  }
  desenhar() {
    const s = this.estado, por = (o) => { this.conteudo.add(o); return o; };
    this.conteudo.removeAll(true);
    const uso = magiasEmUso(s.cls), guardadas = conhecidas(s.cls).filter((m) => !uso.some((u) => u.id === m.id));
    // tocar escolhe a que sai ou a que entra, conforme a fileira
    const fileira = (rotulo, y, lista, casas, campo) => {
      por(texto(this, 205, y - 78, rotulo, 30, { titulo: true, color: COR.ouro }).setOrigin(0, 0.5));
      for (let i = 0; i < casas; i++) {
        const m = lista[i];
        por(casaItem(this, 265 + i * 130, y, { lado: 108, img: m && textura(iconeDe(m)), cb: m && (() => { s[campo] = m.id; s.foco = m.id; this.desenhar(); }) })).focar(!!m && s[campo] === m.id);
      }
    };
    fileira('Em uso', 320, uso, espacosDoHeroi(s.cls), 'sai');
    fileira('Guardadas', 484, guardadas, guardadas.length, 'entra');
    const m = [...uso, ...guardadas].find((x) => x.id === s.foco);
    if (m) {
      por(texto(this, 205, 580, m.nome, 32, { titulo: true, color: COR.ouro }).setOrigin(0, 0.5));
      por(texto(this, 205, 636, descricaoDe(m), 27, { wordWrap: { width: 640 } }).setOrigin(0, 0.5));
    }
    por(botao(this, 990, 628, 210, 84, 'Trocar', () => this.trocar(), { principal: true, tam: 30 }).ligar(!!s.sai && !!s.entra));
  }
  trocar() {
    const s = this.estado;
    if (!trocarMagia(s.cls, s.sai, s.entra)) return;
    tocar(this, 'item', 0.4);
    Object.assign(s, { sai: null, foco: s.entra, entra: null });
    this.desenhar();
  }
}
