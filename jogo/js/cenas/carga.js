// Carrega artes, sons e fontes, monta as animações e abre o título.
import { CLASSES, INIMIGOS, LUGARES } from '../dados.js';
import { L, A, COR } from '../cores.js';
import { POSES, EFEITO_DE, FX_MAGIA, PROJETEIS } from '../combate.js';
import { ITENS, ROUPAS } from '../itens.js';
import { RUNAS, GOLPES_RUNICOS } from '../runas.js';
import { carregarPecas, carregarRoupas } from '../pecas.js';
import { carregarIcones } from '../icones.js';
import { carregarVestido, prepararVestido, naAbertura, baixarResto } from '../vestido.js';
import { quadrosParado, TAXA } from '../parado.js';
import { FX_MONSTROS, POSES_MONSTROS } from '../golpes.js';
import { VERSAO } from '../versao.js';
import { carregarSons } from '../som.js';
import { AURAS } from '../habilidades.js';
import { guardarParaOffline } from '../aparelho.js';
import { MORADORES } from '../falas.js';
import { CIDADES } from '../cidades.js';
import { gancho } from '../progresso.js';
import { andaPorPasso, quadrosPasso } from '../passo.js';

// cada desenho uma vez só: dois heróis podem usar o mesmo efeito, e um tiro pode reaproveitar o de outro
const EFEITOS = () => [...new Set(Object.values(EFEITO_DE).map((e) => e.nome))];
const TIROS = () => Object.keys(PROJETEIS).filter((p) => !PROJETEIS[p].arte);

export class Carga extends Phaser.Scene {
  constructor() { super('Carga'); }
  preload() {
    const barra = this.add.rectangle(L / 2 - 200, A / 2, 1, 8, COR.brasa).setOrigin(0, 0.5);
    this.load.on('progress', (p) => { barra.width = 400 * p; });
    // lidas como dado, e não por CSS: a política do site só aceita fonte de fora, e estas precisam abrir sem internet
    this.fontes = Promise.all([['Marcellus SC', 'marcellus-sc'], ['Alegreya Sans', 'alegreya-sans-500']].map(async ([nome, arq]) => {
      const r = await fetch(`fontes/${arq}.woff2`);
      document.fonts.add(await new FontFace(nome, await r.arrayBuffer()).load());
    })).catch(() => {});
    carregarSons(this);
    this.load.json('mapa', 'dados/mapa.json');
    // a versão no endereço faz a arte nova aparecer na hora: o servidor manda guardar imagem por 7 dias
    const img = (pasta, ...chaves) => chaves.forEach((k) => this.load.image(k, `img/${pasta}/${k}.webp?v=${VERSAO}`));
    const serie = (nome, n) => Array.from({ length: n }, (_, i) => `${nome}-${i + 1}`);
    img('cenarios', 'batalha-1', 'oficina', 'lugar-2', 'lugar-3', 'lugar-4', 'cidade-3', 'cidade-4', 'cidade-6', 'vila', 'vila-forja-apagada', 'cidade-ruinas', 'cidade-ruinas-forja-acesa', 'cidade-mina', 'cidade-montanha', 'cidade-arcana', 'cidade-vulcao', 'cidade-mina-forja-apagada', 'cidade-montanha-forja-apagada', 'cidade-arcana-forja-apagada', 'cidade-vulcao-forja-apagada', 'floresta', 'floresta-2', 'floresta-3', 'ruinas', 'ruinas-2', 'ruinas-3', 'templo', 'templo-2', 'templo-3', 'mina', 'mina-2', 'mina-3', 'mina-orcs', 'mina-orcs-2', 'mina-orcs-3', 'montanha', 'montanha-2', 'montanha-3', 'ponte', 'regiao-montanha', 'regiao-arcana', 'regiao-vulcao');
    img('npcs', ...Object.keys(MORADORES).flatMap((q) => [q, `retrato-${q}`]), 'retrato-goblin-mage', 'retrato-skeleton-mage', 'retrato-orc-shaman', 'retrato-iron-golem', 'retrato-ghost-wraith', 'retrato-glacial-golem', 'retrato-voz', 'tenda-orc');
    img('bichos', ...CIDADES.vila.bichos.lista.map(([nome]) => nome));
    img('mapa', 'mapa', 'torre-nossa', 'baus-frente', ...['floresta', 'ruinas', 'mina', 'montanha', 'arcana', 'vulcao'].map((r) => `veu-${r}`), ...LUGARES.map((l, i) => `lugar-mapa-${i}`), ...['ruinas', 'mina', 'montanha', 'arcana', 'vulcao'].map((r) => `cidade-mapa-${r}`));
    img('inimigos', ...Object.keys(INIMIGOS).flatMap((m) => [m, ...(POSES_MONSTROS[m] ?? []).map((p) => `${m}-${p}`)]));
    img('inimigos', 'arqueiro-torre', 'arqueiro-torre-atirar', 'arqueiro-torre-caido');
    img('efeitos', ...['musgo', 'cinzas'].flatMap((g) => ['grossa', 'media', 'laco', 'chao'].map((p) => `fx-raiz-${g}-${p}`))); // as raízes do Cipó
    img('efeitos', 'flecha-torre', 'chuva-flechas', 'flechas-chao', 'torre-fogo', 'aro', ...AURAS);
    img('itens', 'vela', ...new Set(Object.values(ITENS).filter((i) => i.tipo === 'Armas' || i.tipo === 'Acessórios').map((i) => i.img)), ...Object.values(ITENS).filter((i) => i.de === 'necromancer' && i.tipo === 'Armas').map((i) => `${i.img}-mao`));
    img('itens', ...Object.keys(RUNAS).map((r) => `runa-${r}`));
    img('efeitos', ...Object.keys(GOLPES_RUNICOS).map((g) => `runico-${g}`));
    const cedo = naAbertura();
    carregarVestido(this, cedo);
    carregarPecas(this);
    carregarIcones(this);
    carregarRoupas(this, ROUPAS, cedo);
    for (const e of EFEITOS()) img('efeitos', ...serie(`fx-${e}`, 5));
    for (const n of Object.keys(FX_MAGIA)) img('efeitos', ...serie(`fx-${n}`, 4));
    for (const p of [...TIROS(), ...Object.keys(FX_MONSTROS)]) img('efeitos', ...serie(`fx-${p}`, 4));
  }
  create() {
    gancho.mapa = this.cache.json.get('mapa'); // a derrota numa emboscada acha o ponto do capitão por ele
    const vestidos = prepararVestido(this);
    const quadros = (k, n) => Array.from({ length: n }, (_, i) => ({ key: `${k}-${i + 1}` }));
    const taxa = { idle: TAXA, walk: 9, defend: 4 };
    for (const c of CLASSES) for (const [p, n] of Object.entries(POSES)) {
      this.anims.create({ key: `${c}-${p}`, frames: p === 'idle' ? quadrosParado(`${c}-idle-1`) : p === 'walk' && andaPorPasso(c) ? quadrosPasso(c) : quadros(`${c}-${p}`, n), frameRate: taxa[p], repeat: p === 'idle' || p === 'walk' ? -1 : 0 });
    }
    for (const [n, { quadros: taxaFx }] of Object.entries(FX_MAGIA)) this.anims.create({ key: `fx-${n}`, frames: quadros(`fx-${n}`, 4), frameRate: taxaFx });
    for (const e of EFEITOS()) this.anims.create({ key: `fx-${e}`, frames: quadros(`fx-${e}`, 5), frameRate: 16 });
    for (const p of TIROS()) this.anims.create({ key: `fx-${p}`, frames: quadros(`fx-${p}`, 4), frameRate: 14, repeat: -1 });
    for (const [n, taxaFx] of Object.entries(FX_MONSTROS)) this.anims.create({ key: `fx-${n}`, frames: quadros(`fx-${n}`, 4), frameRate: taxaFx });
    // o texto do jogo é desenhado uma vez: a fonte precisa ter chegado antes. Se falhar, segue com a do aparelho.
    Promise.all([vestidos, Promise.race([this.fontes, new Promise((ok) => { setTimeout(ok, 3000); })])]).then(() => {
      this.scene.start('Titulo');
      if (window.catalogo) return;
      guardarParaOffline(true);
      const resto = () => baixarResto(this.game).then((tudo) => guardarParaOffline(!tudo)); // de novo, agora com o que veio depois do título
      resto();
      window.addEventListener('online', resto); // o que faltou sem internet
    });
  }
}
