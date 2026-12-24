// Como os monstros decidem na luta por turnos. Só escolhe: quem executa é turnos.js.
import { INIMIGOS, GOLPES } from './dados.js';

const sorte = (p) => Math.random() < p;
// O melhor da lista na maior parte das vezes; às vezes outro, para o grupo não ser previsível demais.
const quase = (lista, nota) => { const l = [...lista].sort((a, b) => nota(b) - nota(a)); return l.length > 1 && sorte(0.25) ? l[1] : l[0]; };
const fraco = (h) => 1 - h.vida / h.max + (h.vida < 30 ? 0.3 : 0);
const mira = (e) => (e.golpe?.alvo?.vivo ? e.golpe.alvo : null);

// `herois`: os que podem ser atingidos (vivos e fora da barriga de um slime); `monstros`: os vivos; `moedas`: as que dá para roubar.
export function decidir(e, { herois, monstros, fundiu, moedas = 0 }) {
  const outros = monstros.filter((m) => m !== e), focados = outros.map(mira).filter((h) => h && herois.includes(h));
  const fragil = () => quase(herois, (h) => fraco(h) + (focados.includes(h) ? 0.4 : 0));
  if (e.golpes.includes('facada')) return { id: moedas > 0 && !e.saco && sorte(0.4) ? 'roubo' : 'facada', alvo: fragil() };
  if (e.golpes.includes('salto')) return { id: sorte(0.45) ? 'salto' : 'duplo', alvo: fragil() };
  if (e.golpes.includes('escudo')) return !e.escudo && sorte(0.35) ? { id: 'escudo' } : { id: 'espadada', alvo: fragil() }; // com o escudo ainda erguido, ele bate
  if (e.golpes.includes('montante')) return { id: sorte(0.45) ? 'montante' : 'varrida', alvo: fragil() };
  if (!fundiu) { // fusão e engolir, só entre slimes
    const ferido = (m) => m.vida <= m.max * GOLPES.fusao.ferido && !m.dentro;
    const par = ferido(e) && outros.find((m) => m.tex !== e.tex && !INIMIGOS[m.tex].corpo && ferido(m) && m.golpe?.id !== 'fusao');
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
