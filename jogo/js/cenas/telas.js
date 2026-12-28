// Telas fora do mapa e das lutas: título, introdução, diálogo e grupo.
import { VERSAO } from '../versao.js';
import { ITENS, nomeDe } from '../itens.js';
import { HEROIS, INIMIGOS, DIFICULDADES, lugarDaEtapa, ETAPAS, XP_NIVEL, lutaSolta, alcanceDe, atributos, NO_CAMPO } from '../dados.js';
import { INTRO, CONVERSAS, MORADORES } from '../falas.js';
import { jogo, lerSalvo, comecarNovo, continuar, mudarDificuldade, gancho, condicao, fimPendente, trazer, retomarLuta, nivelDoHeroi, turmaCompleta } from '../progresso.js';
import { L, A, COR, RARIDADE } from '../cores.js';
import { texto, fundo, painel, barra, botao, trocarCena, telaCheia, entrar } from '../interface.js';
import { chapa } from '../chapas.js';
import { abas } from '../pecas.js';
import { clima, tocar, botaoSom } from '../som.js';
import { parar } from '../partidas.js';
import { lutaDoMapa, lutaDaEmboscada, lutaDeRevanche } from './mapa.js';
import { lutaDoBando } from './cidade.js';
import { versaoNoAr, podeInstalar } from '../aparelho.js';
import { guardarCopia, escolherCopia } from '../copia.js';
import { botaoInstalar } from '../instalar.js';
import { apelido } from '../conta.js';
import { telaEntrar, criarConta, telaConta, telaRanking } from '../telas-conta.js';

// O fim de cada fase se conta no lugar (cenas/vila.js); no resto, o jogo volta para o mapa assim que a turma está completa.
export const aposLuta = () => (!turmaCompleta() || fimPendente() ? 'Vila' : 'Mapa');

// "Continuar" no título: com uma luta interrompida, recomeça-a; sem ela, o de sempre.
function continuarDeOndeParou(scene) {
  const foto = retomarLuta();
  if (!foto) trocarCena(scene, aposLuta());
  else if (foto.solta?.cidade) trocarCena(scene, 'Turnos', lutaDoBando(foto.solta.cidade, foto.solta.n, foto.solta.onde, foto.solta));
  else if (foto.solta?.capitao) trocarCena(scene, 'Turnos', lutaDeRevanche(lutaSolta(foto.solta.grupo, foto.solta.regiao, foto.solta)));
  else if (foto.solta?.emboscada) trocarCena(scene, 'Turnos', lutaDaEmboscada(foto.solta.grupo, foto.solta.regiao, foto.solta));
  else if (foto.solta) trocarCena(scene, 'Turnos', lutaDoMapa(foto.solta.n, foto.solta.grupo, foto.solta.regiao, foto.solta));
  else if (foto.defesa) trocarCena(scene, 'Tatico', { defesa: foto.defesa });
  else if (foto.torre) trocarCena(scene, 'Tatico', { chefe: 'torre-arco' });
  else trocarCena(scene, ETAPAS[jogo.etapa].chefe ? 'Tatico' : 'Turnos');
}

export class Titulo extends Phaser.Scene {
  constructor() { super('Titulo'); }
  create() {
    entrar(this);
    parar();
    fundo(this, 'cidade-6', 0x8a6a62);
    this.add.rectangle(L / 2, A / 2, L, A, COR.noite, 0.35);
    clima(this, 'misterio');
    botaoSom(this);
    texto(this, L / 2, 230, 'A Última Forja', 104, { titulo: true, color: COR.ouro });
    this.versao();
    this.conta();
    const salvo = lerSalvo(), niveis = Object.keys(DIFICULDADES);
    abas(this, L / 2 - 231, salvo?.intro ? 640 : 600, niveis.map((d) => DIFICULDADES[d].nome), (i) => mudarDificuldade(niveis[i]), { ativa: niveis.indexOf((salvo ?? jogo).dificuldade) });
    const inicio = () => { telaCheia(); comecarNovo(); trocarCena(this, 'Intro'); };
    const menu = [];
    if (salvo?.intro) {
      menu.push(botao(this, L / 2, 440, 320, 76, 'Continuar', () => { telaCheia(); continuar(); continuarDeOndeParou(this); }, { principal: true, tam: 34 }));
      menu.push(botao(this, L / 2, 540, 320, 76, 'Novo jogo', () => {
        menu.forEach((b) => b.setVisible(false));
        texto(this, L / 2, 420, 'Apagar o progresso salvo?', 34);
        botao(this, L / 2 - 130, 510, 220, 76, 'Apagar', inicio, { perigo: true, tam: 32 });
        botao(this, L / 2 + 130, 510, 220, 76, 'Voltar', () => this.scene.restart(), { principal: true, tam: 32 });
      }, { tam: 34 }));
    } else menu.push(botao(this, L / 2, 480, 320, 84, 'Novo jogo', inicio, { principal: true, tam: 36 }));
    this.copia(menu, salvo?.intro);
    if (podeInstalar()) botaoInstalar(this);
  }
  // Levar o progresso para um arquivo e trazer de volta. `menu`: os botões que somem enquanto se confirma a troca.
  copia(menu, temJogo) {
    const trocar = (d) => {
      if (!this.scene.isActive()) return; // o arquivo chega depois: a tela pode ter mudado
      const aplicar = () => { if (!apelido()) trazer(d); this.scene.restart(); }; // e a conta pode ter aberto
      if (!temJogo) { aplicar(); return; }
      menu.forEach((b) => b.setVisible(false));
      texto(this, L / 2, 420, 'Trocar o jogo deste aparelho?', 34);
      botao(this, L / 2 - 130, 510, 220, 76, 'Trocar', aplicar, { perigo: true, tam: 32 });
      botao(this, L / 2 + 130, 510, 220, 76, 'Voltar', () => this.scene.restart(), { principal: true, tam: 32 });
    };
    if (temJogo) menu.push(botao(this, 180, 590, 280, 60, 'Guardar progresso', guardarCopia, { tam: 26 }));
    // com a conta o progresso vem do servidor: um arquivo não entra
    if (!apelido()) menu.push(botao(this, 180, 674, 280, 60, 'Trazer progresso', () => escolherCopia(trocar), { tam: 26 }));
  }
  // Entrar, criar conta e o ranking; com a conta aberta, o apelido abre a tela dela.
  conta() {
    const quem = apelido();
    if (quem) botao(this, 170, 50, 300, 60, quem, telaConta, { tam: 26 });
    else {
      botao(this, 100, 50, 160, 60, 'Entrar', telaEntrar, { tam: 26 });
      botao(this, 295, 50, 210, 60, 'Criar conta', criarConta, { tam: 26 });
    }
    botao(this, quem ? 420 : 500, 50, 180, 60, 'Ranking', telaRanking, { tam: 26 });
  }
  // Número da versão e o botão que confere se há outra no servidor: se houver, abre a nova; se não, o número ganha um visto.
  versao() {
    const numero = texto(this, L - 270, A - 46, VERSAO, 24).setOrigin(1, 0.5), visto = this.add.graphics().setVisible(false);
    visto.lineStyle(5, 0x8ee07a).beginPath().moveTo(L - 262, A - 46).lineTo(L - 255, A - 38).lineTo(L - 242, A - 56).strokePath();
    const conferir = async () => {
      if (this.vendo) return;
      this.vendo = true;
      visto.setVisible(false);
      try {
        const nova = await versaoNoAr();
        if (nova !== VERSAO) { location.reload(); return; }
        if (numero.active) { numero.setText(VERSAO); visto.setVisible(true); }
      } catch { if (numero.active) numero.setText('Sem conexão'); }
      this.vendo = false;
    };
    this.vendo = false;
    botao(this, L - 130, A - 46, 210, 60, 'Verificar versão', conferir, { tam: 25 });
  }
}

export class Intro extends Phaser.Scene {
  constructor() { super('Intro'); }
  create() {
    entrar(this);
    this.i = -1;
    this.imagem = null;
    clima(this, 'misterio');
    botaoSom(this, L - 205, 44);
    this.add.rectangle(L / 2, A - 80, L, 160, COR.noite, 0.82).setDepth(10);
    this.legenda = texto(this, L / 2, A - 80, '', 34, { wordWrap: { width: 1080 }, align: 'center' }).setDepth(11);
    botao(this, L - 90, 44, 140, 52, 'Pular', () => this.terminar(), { tam: 24 });
    this.input.on('pointerdown', () => this.avancar());
    this.input.keyboard.on('keydown', (e) => { if (!e.repeat && ['Space', 'Enter'].includes(e.code)) this.avancar(); });
    this.avancar();
  }
  avancar() {
    if (this.saindo) return;
    const q = INTRO[++this.i];
    if (!q) { this.terminar(); return; }
    const velha = this.imagem;
    if (velha) this.tweens.add({ targets: velha, alpha: 0, duration: 600, onComplete: () => velha.destroy() });
    this.imagem = fundo(this, q.fundo).setAlpha(0);
    this.tweens.add({ targets: this.imagem, alpha: 1, duration: 600 });
    this.tweens.add({ targets: this.imagem, scale: this.imagem.scale * 1.06, duration: 9000 });
    if (q.apaga) { // a luz some: as forjas se apagando
      const im = this.imagem, de = Phaser.Display.Color.ValueToColor(0xffffff), ate = Phaser.Display.Color.ValueToColor(0x4a5688);
      this.tweens.addCounter({ from: 0, to: 100, delay: 500, duration: 1400, onUpdate: (t) => {
        if (!im.active) return;
        const c = Phaser.Display.Color.Interpolate.ColorWithColor(de, ate, 100, t.getValue());
        im.setTint(Phaser.Display.Color.GetColor(c.r, c.g, c.b));
      } });
    }
    this.legenda.setText(q.texto);
  }
  terminar() {
    if (this.saindo) return;
    gancho.contar('intro');
    trocarCena(this, 'Vila');
  }
}

export class Dialogo extends Phaser.Scene {
  constructor() { super('Dialogo'); }
  create({ chave, fim }) {
    this.linhas = Array.isArray(chave) ? chave : CONVERSAS[chave]; this.fim = fim; this.i = -1; this.digitando = null;
    this.input.enabled = true;
    painel(this, L / 2, A - 110, L - 80, 180);
    this.semRosto = this.add.image(170, A - 32, 'retrato-voz').setOrigin(0.5, 1); // a silhueta de quem não tem rosto
    this.semRosto.setScale(250 / this.semRosto.height);
    this.retrato = this.add.image(170, A - 32, 'retrato-warrior').setOrigin(0.5, 1);
    this.nome = texto(this, 320, A - 170, '', 28, { titulo: true, color: COR.ouro }).setOrigin(0, 0.5);
    this.corpo = texto(this, 320, A - 142, '', 32, { wordWrap: { width: 850 }, align: 'left' }).setOrigin(0, 0);
    this.seta = this.add.triangle(L - 80, A - 45, 0, 0, 24, 0, 12, 16, COR.ouroN);
    this.tweens.add({ targets: this.seta, y: A - 37, duration: 400, yoyo: true, repeat: -1 });
    this.input.on('pointerdown', () => this.avancar());
    this.input.keyboard.on('keydown', (e) => { if (!e.repeat && ['Space', 'Enter'].includes(e.code)) this.avancar(); });
    this.avancar();
  }
  avancar() {
    if (this.digitando) { this.completar(); return; } // primeiro toque completa a frase
    const linha = this.linhas[++this.i];
    if (!linha) { const f = this.fim; this.scene.stop(); f(); return; }
    const [quem, frase] = linha;
    this.frase = frase;
    const voz = quem === 'voz'; // o anel: tem nome e não tem retrato
    this.semRosto.setVisible(voz);
    this.retrato.setVisible(!voz);
    if (!voz) this.retrato.setTexture(`retrato-${quem}`).setScale(250 / this.retrato.height);
    this.nome.setText(voz ? 'Voz' : (HEROIS[quem] ?? MORADORES[quem] ?? INIMIGOS[quem])?.nome ?? '');
    this.seta.setVisible(false);
    let n = 0;
    this.digitando = this.time.addEvent({ delay: 22, repeat: this.frase.length - 1, callback: () => {
      this.corpo.setText(this.frase.slice(0, ++n));
      if (n >= this.frase.length) this.completar();
    } });
  }
  completar() { this.digitando?.remove(); this.digitando = null; this.corpo.setText(this.frase); this.seta.setVisible(true); }
}

// Ficha do grupo.
export class Grupo extends Phaser.Scene {
  constructor() { super('Grupo'); }
  create({ de = 'Vila', n: lugar, pagina = 0 } = {}) {
    this.volta = { de, n: lugar, pagina };
    entrar(this);
    fundo(this, lugarDaEtapa(jogo.etapa).fundo, 0x39426b);
    texto(this, 60, 60, 'Grupo', 56, { titulo: true, color: COR.ouro }).setOrigin(0, 0.5);
    botao(this, 1170, 60, 160, 60, 'Voltar', () => trocarCena(this, de, { n: lugar }), { principal: true });
    // todos os que entraram na história, quatro por página
    const paginas = Math.ceil(jogo.liberados.length / NO_CAMPO), virar = (p) => this.scene.restart({ de, n: lugar, pagina: p });
    if (paginas > 1) {
      botao(this, 520, 60, 110, 60, '‹', () => virar(pagina - 1), { tam: 34 }).ligar(pagina > 0);
      texto(this, 640, 60, `${pagina + 1}/${paginas}`, 30);
      botao(this, 760, 60, 110, 60, '›', () => virar(pagina + 1), { tam: 34 }).ligar(pagina < paginas - 1);
    }
    jogo.liberados.slice(pagina * NO_CAMPO, (pagina + 1) * NO_CAMPO).forEach((c, i) => this.ficha(c, 175 + i * 310));
  }
  ficha(c, x) {
    const n = nivelDoHeroi(c), prox = XP_NIVEL[n];
    painel(this, x, 410, 290, 560);
    const h = this.add.sprite(x, 300, `${c}-idle-1`).setOrigin(0.5, 1).play(`${c}-idle`);
    h.setScale(150 / h.height);
    texto(this, x, 324, HEROIS[c].nome, 32, { titulo: true, color: jogo.grupo.includes(c) ? COR.ouro : '#9a939f' }); // apagado: fora do grupo
    texto(this, x, 355, `Nível ${n}    XP ${jogo.xp[c]}${prox ? `/${prox}` : ''}`, 23);
    const at = atributos(c, n, jogo.veste[c]), agora = condicao(c);
    const ataque = at.atkPerto === undefined ? [['Ataque', at.atk]] : [['Arco', at.atk], ['Adaga', at.atkPerto]]; // o Ladino tem os dois
    const linhas = [['Vida', `${agora.vida}/${at.vida}`], ['MP', `${agora.mp}/${at.mp}`], ...ataque, ['Armadura', at.armadura], ['Velocidade', at.vel], ['Alcance', alcanceDe(c, n)]];
    const passo = linhas.length > 6 ? 22 : 24; // sete linhas ainda cabem acima da arma
    linhas.forEach(([r, v], k) => {
      texto(this, x - 110, 386 + k * passo, r, 24).setOrigin(0, 0.5);
      texto(this, x + 110, 386 + k * passo, String(v), 24, { color: COR.ouro }).setOrigin(1, 0.5);
    });
    // tocar na arma abre a mochila deste herói; `volta` guarda para onde o Grupo volta depois
    const { id, r } = jogo.veste[c].arma, arma = ITENS[id];
    this.add.image(x, 606, chapa(this, 250, 144, 'casa-cheia', RARIDADE[r].cor)).setInteractive({ useHandCursor: true })
      .on('pointerup', () => { tocar(this, 'toque', 0.35); trocarCena(this, 'Mochila', { de: 'Grupo', cls: c, volta: this.volta }); });
    const im = this.add.image(x, 588, arma.img);
    im.setScale(86 / im.height);
    texto(this, x, 655, nomeDe(jogo.veste[c].arma), 23);
  }
}
