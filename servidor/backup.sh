#!/bin/bash
# Backup diário da lista de inscritos e das contas do jogo. Na VPS: /root/scripts/backup_forja.sh, chamado por /etc/cron.d/forja-backup.
# Só as cópias das contas têm prazo, 30 dias, para quem apagou a conta não continuar nelas (autorizado em 25/12/2026).
# As dos inscritos nunca saem daqui: podar, só com autorização.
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
# sem uma cópia boa de hoje, nenhuma antiga sai
if [ $falhou = 0 ] && [ -e "$DEST/contas_$(date +%F).db.gz" ]; then
  find "$DEST" -maxdepth 1 -type f -name 'contas_[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9].db.gz' -mtime +30 -print -delete
fi
exit $falhou
