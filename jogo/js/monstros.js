// Como os monstros decidem na luta por turnos. Só escolhe: quem executa é turnos.js.
import { INIMIGOS, GOLPES } from './dados.js';

const sorte = (p) => Math.random() < p;
// O melhor da lista na maior parte das vezes; às vezes outro, para o grupo não ser previsível demais.
const quase = (lista, nota) => { const l = [...lista].sort((a, b) => nota(b) - nota(a)); return l.length > 1 && sorte(0.25) ? l[1] : l[0]; };
const fraco = (h) => 1 - h.vida / h.max + (h.vida < 30 ? 0.3 : 0);
const mira = (e) => (e.golpe?.alvo?.vivo ? e.golpe.alvo : null);

// o Grito só sai se for servir a alguém; o Musgo, com o golem ferido e sem o de antes
const podeGritar = (e, monstros = []) => monstros.some((m) => m !== e && !m.grito);
const podeMusgo = (e) => !e.musgo && e.vida <= e.max * GOLPES.musgo.ferido;
// o Sugar alma vai em quem tem mais MP; sem ninguém com MP, não sai
const comMp = (herois) => herois.filter((h) => h.mp > 0).sort((a, b) => b.mp - a.mp)[0];
// o Quebra-escudo procura quem está se defendendo
const quebra = (herois, alvo) => { const d = herois.find((h) => h.defendendo); return { id: 'quebra', alvo: d && sorte(GOLPES.quebra.chance) ? d : alvo }; };

// `herois`: os que podem ser atingidos (vivos e fora da barriga de um slime); `monstros`: os vivos; `moedas`: as que dá para roubar.
export function decidir(e, { herois, monstros, fundiu, moedas = 0 }) {
  const outros = monstros.filter((m) => m !== e), focados = outros.map(mira).filter((h) => h && herois.includes(h));
  const fragil = () => quase(herois, (h) => fraco(h) + (focados.includes(h) ? 0.4 : 0));
  if (e.golpes.includes('machadada')) return podeGritar(e, monstros) && sorte(GOLPES.grito.chance) ? { id: 'grito' } : { id: 'machadada', alvo: fragil() };
  if (e.golpes.includes('machados')) return { id: 'machados', alvo: fragil() };
  if (e.golpes.includes('soco')) return { id: sorte(0.45) ? 'soco' : 'tremor', alvo: fragil() };
  if (e.golpes.includes('cipo')) return podeMusgo(e) && sorte(GOLPES.musgo.chance) ? { id: 'musgo' } : { id: 'cipo', alvo: fragil() };
  if (e.golpes.includes('facada')) return { id: moedas > 0 && !e.saco && sorte(0.4) ? 'roubo' : 'facada', alvo: fragil() };
  if (e.golpes.includes('salto')) return { id: sorte(0.45) ? 'salto' : 'duplo', alvo: fragil() };
  if (e.golpes.includes('escudo')) return !e.escudo && sorte(0.35) ? { id: 'escudo' } : { id: 'espadada', alvo: fragil() }; // com o escudo ainda erguido, ele bate
  if (e.golpes.includes('espectral')) return comMp(herois) && sorte(GOLPES.sugar.chance) ? { id: 'sugar', alvo: comMp(herois) } : { id: 'espectral', alvo: fragil() };
  if (e.golpes.includes('geada')) return { id: sorte(0.45) ? 'congelar' : 'geada', alvo: fragil() };
  if (e.golpes.includes('quebra')) { // quem está se defendendo vem antes do Montante
    const g = quebra(herois, fragil());
    return !g.alvo.defendendo && sorte(0.45) ? { id: 'montante', alvo: g.alvo } : g;
  }
  if (e.golpes.includes('rasgo')) return !e.sombra && sorte(GOLPES.sombra.chance) ? { id: 'sombra' } : { id: 'rasgo', alvo: fragil() };
  if (e.golpes.includes('labareda')) return { id: sorte(0.45) ? 'explosao' : 'labareda', alvo: fragil() };
  if (e.golpes.includes('chama-azul')) return podeGritar(e, monstros) && sorte(GOLPES.avivar.chance) ? { id: 'avivar' } : { id: 'chama-azul', alvo: fragil() };
  if (e.golpes.includes('montante')) return { id: sorte(0.45) ? 'montante' : 'varrida', alvo: fragil() };
  if (!fundiu && !INIMIGOS[e.tex].elite) { // fusão e engolir, só entre slimes; o elite não se funde
    const ferido = (m) => m.vida <= m.max * GOLPES.fusao.ferido && !m.dentro;
    const par = ferido(e) && outros.find((m) => m.tex !== e.tex && !INIMIGOS[m.tex].corpo && !INIMIGOS[m.tex].elite && ferido(m) && m.golpe?.id !== 'fusao');
    if (par) return { id: 'fusao', par };
  }
  const tem = (id) => e.golpes.includes(id);
  // engolir tira um herói da luta: só um por vez, e nunca deixa o grupo com menos de dois livres
  const podeEngolir = tem('engolir') && herois.length > 2 && !monstros.some((m) => m.dentro || (m !== e && m.golpe?.id === 'engolir'));
  if (podeEngolir && sorte(0.4)) return { id: 'engolir', alvo: quase(herois, (h) => h.atk / 20 - (h.defendendo ? 1 : 0)) };
  // quem se defende só sente o chicote
  const defensor = tem('chicote') && herois.find((h) => h.defendendo);
  if (defensor && sorte(0.6)) return { id: 'chicote', alvo: defensor };
  const secos = herois.filter((h) => !h.acido);
  // o ácido abre caminho para o golpe do companheiro
  if (tem('acido') && secos.length && sorte(0.55)) return { id: 'acido', alvo: quase(secos, (h) => fraco(h) + (focados.includes(h) ? 0.8 : 0)) };
  const id = tem('martelo') && (!tem('chicote') || sorte(0.5)) ? 'martelo' : 'chicote';
  return { id, alvo: quase(herois, (h) => fraco(h) + (h.acido ? 0.6 : 0) + (focados.includes(h) ? 0.4 : 0)) };
}

// Golpes pesados. Fusão e engolir tomam a vez inteira. Os de `prepara` saem no fim da vez, depois dos leves: erguer ou agachar gasta o que sobrou,
// e o golpe cai na vez seguinte, com tempo de interromper. Depois de erguido, bater gasta uma carga só.
export const PESADOS = ['martelo', 'montante', 'soco', 'salto', 'congelar', 'explosao', 'fusao', 'engolir'];
export const tomaVez = (g) => PESADOS.includes(g.id) && !g.erguido;
export const prepara = (g) => ['martelo', 'montante', 'soco', 'salto', 'congelar', 'explosao'].includes(g.id) && !g.erguido;
// Os golpes leves que completam a vez, além de `e.golpe`: um por carga que sobra.
export function completar(e, { herois, monstros, moedas = 0 }) {
  const lista = [e.golpe], tem = (id) => e.golpes.includes(id), ja = (id) => lista.some((g) => g.id === id);
  while (lista.length < e.cargasMax) {
    const alvo = quase(herois, fraco), secos = herois.filter((h) => !h.acido);
    if (tem('machadada')) lista.push(!ja('grito') && podeGritar(e, monstros) && sorte(GOLPES.grito.chance) ? { id: 'grito' } : { id: 'machadada', alvo });
    else if (tem('machados')) lista.push({ id: 'machados', alvo });
    else if (tem('soco')) lista.push({ id: 'tremor', alvo });
    else if (tem('cipo')) lista.push(!ja('musgo') && podeMusgo(e) && sorte(GOLPES.musgo.chance) ? { id: 'musgo' } : { id: 'cipo', alvo });
    else if (tem('facada')) lista.push({ id: moedas > 0 && !e.saco && !ja('roubo') && sorte(0.4) ? 'roubo' : 'facada', alvo });
    else if (tem('salto')) lista.push({ id: 'duplo', alvo });
    else if (tem('escudo')) lista.push(!e.escudo && !ja('escudo') && sorte(0.35) ? { id: 'escudo' } : { id: 'espadada', alvo });
    else if (tem('espectral')) lista.push(!ja('sugar') && comMp(herois) && sorte(GOLPES.sugar.chance) ? { id: 'sugar', alvo: comMp(herois) } : { id: 'espectral', alvo });
    else if (tem('geada')) lista.push({ id: 'geada', alvo });
    else if (tem('quebra')) lista.push(quebra(herois, alvo));
    else if (tem('rasgo')) lista.push(!e.sombra && !ja('sombra') && sorte(GOLPES.sombra.chance) ? { id: 'sombra' } : { id: 'rasgo', alvo });
    else if (tem('labareda')) lista.push({ id: 'labareda', alvo });
    else if (tem('chama-azul')) lista.push(!ja('avivar') && podeGritar(e, monstros) && sorte(GOLPES.avivar.chance) ? { id: 'avivar' } : { id: 'chama-azul', alvo });
    else if (tem('montante')) lista.push({ id: 'varrida', alvo });
    else if (tem('acido') && !ja('acido') && secos.length && sorte(0.55)) lista.push({ id: 'acido', alvo: quase(secos, fraco) });
    else lista.push({ id: 'chicote', alvo });
  }
  return lista.slice(1);
}
