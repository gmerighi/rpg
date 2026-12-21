#!/bin/bash
# Serve a raiz do rpg (para alcançar ../../sprites/) e abre o menu das prévias.
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$RAIZ" || exit 1
python3 -m http.server 8765 &
PID=$!
trap 'kill $PID 2>/dev/null' EXIT INT TERM
sleep 1
open "http://localhost:8765/prototipos/phaser/"
wait $PID
