#!/bin/bash
# Gera os quadros no Synfig no dobro do tamanho e reduz, para o contorno sair liso. Uso: gerar.sh <pasta dos quadros>
set -euo pipefail
aqui="$(cd "$(dirname "$0")" && pwd)"; saida="$1"; mkdir -p "$saida/dobro"
cd "${SYNFIG:?aponte SYNFIG para a pasta Contents/Resources do SynfigStudio.app}"  # só funciona chamado de dentro dela
for a in parado golpe; do
  python3 "$aqui/synfig.py" "$aqui/camadas" $a "$aqui/orc-$a.sif"
  ./bin/synfig "$aqui/orc-$a.sif" -t png -w 1280 -h 840 --sequence-separator=- -o "$saida/dobro/$a.png" > "$saida/$a.log" 2>&1 &
done
wait
uv run -q --with pillow python -c '
import glob, os, sys
from PIL import Image
for f in glob.glob(sys.argv[1] + "/dobro/*.png"): Image.open(f).convert("RGBA").resize((640, 420), Image.LANCZOS).save(sys.argv[1] + "/" + os.path.basename(f))' "$saida"
