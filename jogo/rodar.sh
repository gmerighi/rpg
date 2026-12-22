#!/bin/bash
# Abre o jogo no navegador. Só este Mac acessa; para testar no celular, na mesma rede: ./rodar.sh --rede
cd "$(dirname "$0")" || exit 1
ENDERECO=127.0.0.1
[ "$1" = "--rede" ] && ENDERECO=0.0.0.0
python3 -m http.server 8766 --bind "$ENDERECO" &
PID=$!
trap 'kill $PID 2>/dev/null' EXIT INT TERM
sleep 1
open "http://127.0.0.1:8766/"
wait $PID
