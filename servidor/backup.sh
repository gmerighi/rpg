#!/bin/bash
# Backup diário da lista de inscritos do jogo. Na VPS: /root/scripts/backup_forja.sh, chamado por /etc/cron.d/forja-backup.
# Não há retenção automática: nada aqui apaga cópia antiga. Podar, só com autorização.
set -u
umask 077
DEST=/root/backups-forja
saida="$DEST/inscritos_$(date +%F).db"
mkdir -p "$DEST"
[ -e "$saida.gz" ] && { echo "$(date +%FT%T) já existe a cópia de hoje"; exit 0; }
if sqlite3 /var/lib/forja/inscritos.db ".backup $saida" && [ "$(sqlite3 "$saida" 'PRAGMA integrity_check;')" = ok ]; then
  gzip "$saida" && echo "$(date +%FT%T) banco OK"
else
  echo "$(date +%FT%T) banco FALHOU"; exit 1
fi
