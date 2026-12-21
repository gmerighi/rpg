#!/bin/bash
# Serve a raiz do rpg (para alcançar ../../sprites/) e abre o menu das prévias.
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$RAIZ" || exit 1
# Só este Mac acessa. Para testar no celular, na mesma rede: ./rodar.sh --rede
ENDERECO=127.0.0.1
[ "$1" = "--rede" ] && ENDERECO=0.0.0.0
python3 -m http.server 8765 --bind "$ENDERECO" &
PID=$!
trap 'kill $PID 2>/dev/null' EXIT INT TERM
sleep 1
open "http://127.0.0.1:8765/prototipos/phaser/"
wait $PID
