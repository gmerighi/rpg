// Traz de volta o progresso de um arquivo .json, guardado até a 0.14.0. Dali em diante, quem guarda o progresso fora do aparelho é a conta.
import { lerArquivo } from './progresso.js';

const MAXIMO = 200 * 1024; // um jogo com a bolsa cheia passa longe disso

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
