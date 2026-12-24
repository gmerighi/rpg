// Cópia do progresso: o jogo salvo vai para um arquivo .json e volta dele. O Safari apaga o que o site guardou depois de dias sem uso.
import { lerSalvo, lerArquivo } from './progresso.js';

const NOME = 'a-ultima-forja.json', MAXIMO = 200 * 1024; // um jogo com a bolsa cheia passa longe disso

// Onde o aparelho sabe compartilhar arquivo (iPhone, Android), abre o compartilhar; senão, baixa.
export async function guardarCopia() {
  const salvo = lerSalvo();
  if (!salvo) return;
  const arquivo = new File([JSON.stringify(salvo)], NOME, { type: 'application/json' });
  if (navigator.canShare?.({ files: [arquivo] })) {
    try { await navigator.share({ files: [arquivo] }); return; } catch (e) { if (e.name === 'AbortError') return; } // recusou o tipo: baixa
  }
  const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(arquivo), download: NOME });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
}

// Precisa vir de um toque. `aoLer` recebe o progresso já conferido; arquivo que não serve não faz nada.
export function escolherCopia(aoLer) {
  document.getElementById('copia')?.remove();
  const campo = Object.assign(document.createElement('input'), { id: 'copia', type: 'file', accept: '.json,application/json', hidden: true });
  campo.addEventListener('change', async () => {
    const arquivo = campo.files[0];
    campo.remove();
    if (!arquivo || arquivo.size > MAXIMO) return;
    const d = lerArquivo(await arquivo.text().catch(() => ''));
    if (d) aoLer(d);
  });
  document.body.append(campo);
  campo.click();
}
