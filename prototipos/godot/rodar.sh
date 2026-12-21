#!/bin/bash
# Uso: ./rodar.sh          abre o jogo (menu)
#      ./rodar.sh -e       abre o projeto no editor
#      ./rodar.sh acao     abre direto uma prévia (acao | turnos | tatico | plataforma)
#      ./rodar.sh acao --toque   força os controles de toque no Mac
DIR="$(cd "$(dirname "$0")" && pwd)"
GODOT="${GODOT:-/Volumes/HD EXTERNO/Aplicativos/Godot.app/Contents/MacOS/Godot}"
if [ ! -x "$GODOT" ]; then echo "Godot não encontrado em: $GODOT (SSD ligado?)"; exit 1; fi
if [ "$1" = "-e" ]; then exec "$GODOT" --path "$DIR" -e; fi
CENA=""
if [ -n "$1" ] && [[ "$1" != --* ]]; then CENA="res://$1.tscn"; shift; fi
if [ -n "$1" ]; then exec "$GODOT" --path "$DIR" $CENA -- "$@"; fi
exec "$GODOT" --path "$DIR" $CENA
