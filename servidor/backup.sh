#!/bin/bash
# Backup diário da lista de inscritos e das contas do jogo. Na VPS: /root/scripts/backup_forja.sh, chamado por /etc/cron.d/forja-backup.
# Não há retenção automática: nada aqui apaga cópia antiga. Podar, só com autorização.
set -u
umask 077
DEST=/root/backups-forja
mkdir -p "$DEST"
falhou=0

copiar() {  # $1: banco em /var/lib/forja; $2: nome da cópia
  local saida="$DEST/$2_$(date +%F).db"
  [ -e "$saida.gz" ] && { echo "$(date +%FT%T) $2: já existe a cópia de hoje"; return; }
  # sem o arquivo, o sqlite3 criaria um vazio, do root, que o serviço não abriria
  [ -e "/var/lib/forja/$1" ] || { echo "$(date +%FT%T) $2: ainda não existe"; return; }
  # só na cópia: sessões, links e cadastros pela metade não servem para restaurar, e sobrariam nela depois de vencidos
  local tirar=''
  [ "$1" = contas.db ] && tirar='DELETE FROM sessoes; DELETE FROM links; DELETE FROM pendentes; VACUUM;'
  if sqlite3 "/var/lib/forja/$1" ".backup $saida" && sqlite3 "$saida" "$tirar" && [ "$(sqlite3 "$saida" 'PRAGMA integrity_check;')" = ok ]; then
    gzip "$saida" && echo "$(date +%FT%T) $2: banco OK"
  else
    echo "$(date +%FT%T) $2: banco FALHOU"; falhou=1
  fi
}

copiar inscritos.db inscritos
copiar contas.db contas
exit $falhou
