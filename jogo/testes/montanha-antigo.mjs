// Uso: node jogo/testes/montanha-antigo.mjs
// O jogo antigo ainda no cache (0.16.0) não perde nem reescreve o progresso de quem passou da etapa 24. Roda o progresso.js
// daquela versão, tirado da etiqueta v0.16.0 do git para uma pasta temporária, sobre o mesmo armazenamento do jogo atual.
// Com conta, quem segura é o servidor: servidor/testar_atos.py montanha.
import { strict as assert } from 'node:assert';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const raiz = fileURLToPath(new URL('../..', import.meta.url)), pasta = mkdtempSync(join(tmpdir(), 'forja-antigo-'));
const prazo = setTimeout(() => { console.error('passou do prazo'); rmSync(pasta, { recursive: true, force: true }); process.exit(1); }, 60000);
const guardado = new Map();
Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: { getItem: (k) => guardado.get(k) ?? null, setItem: (k, v) => guardado.set(k, v), removeItem: (k) => guardado.delete(k) } });
try {
  const pacote = execFileSync('git', ['-C', raiz, 'archive', 'v0.16.0', 'jogo/js'], { maxBuffer: 1 << 28, timeout: 30000 });
  execFileSync('tar', ['-x', '-C', pasta], { input: pacote, timeout: 30000 });
} catch (e) { rmSync(pasta, { recursive: true, force: true }); throw e; }
let n = 0; // cada abertura do jogo é um módulo novo, como recarregar a página
const abrir = async (dir) => import(`${pathToFileURL(join(dir, 'progresso.js')).href}?v=${n++}`);
const antigo = () => abrir(join(pasta, 'jogo/js')), atual = () => abrir(join(raiz, 'jogo/js'));
try {
  const turma = ['warrior', 'mage', 'rogue', 'dwarf'];
  const na24 = JSON.stringify({ versao: 6, liberados: turma, grupo: turma, etapa: 24, brasas: 3, moedas: 900, fim6Contado: true, xp: Object.fromEntries(turma.map((c) => [c, 14000])) });
  guardado.set('a-ultima-forja-6', na24); // o que a 0.16.0 deixou

  let J = await atual();
  assert.deepEqual([J.jogo.etapa, J.jogo.moedas, J.jogo.brasas], [24, 900, 3], 'o salvo da 0.16.0 abre');
  J.trazer(J.lerArquivo(JSON.stringify({ ...J.jogo, etapa: 27, moedas: 1234 }))); // passou três lutas da Montanha
  const novo = guardado.get('a-ultima-forja-7');
  assert.equal(JSON.parse(novo).etapa, 27);
  assert.equal(guardado.get('a-ultima-forja-6'), na24, 'a chave antiga fica como estava');

  // sem internet, o aparelho abre a versão antiga do cache: ela lê a chave dela, e grava só nela
  const V = await antigo();
  assert.deepEqual([V.jogo.etapa, V.jogo.moedas], [24, 900]);
  V.trazer(V.lerArquivo(JSON.stringify({ ...V.jogo, moedas: 5 })));
  V.comecarNovo();
  assert.equal(guardado.get('a-ultima-forja-7'), novo, 'a antiga não mexe no progresso novo, nem com Novo jogo');
  J = await atual();
  assert.deepEqual([J.jogo.etapa, J.jogo.moedas], [27, 1234], 'de volta ao atual, está tudo lá');

  // por que a chave mudou: a 0.16.0 lê a etapa que não conhece como começo de jogo
  assert.equal(V.lerArquivo(novo).etapa, 0);
  console.log('jogo antigo em cache: ok');
} finally {
  clearTimeout(prazo);
  rmSync(pasta, { recursive: true, force: true });
}
