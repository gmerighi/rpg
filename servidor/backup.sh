#!/bin/bash
# Backup diário da lista de inscritos e das contas do jogo. Na VPS: /root/scripts/backup_forja.sh, chamado por /etc/cron.d/forja-backup.
# As duas cópias vão também, cifradas, para fora da máquina. A chave que abre nunca vem para cá: aqui só a pública.
# As cópias têm prazo de 30 dias, para quem apagou a conta ou cancelou a inscrição não continuar nelas (autorizado em 25/12/2026).
# As dos inscritos só começam a sair com o arquivo `poda-inscritos-liberada` em DEST, criado depois que o dono vê a lista do que sairia.
#
# FORJA_CHAVE: arquivo da chave pública do gpg. FORJA_REMOTO: "nome:pasta" de um remoto do `rclone listremotes`, usada só por estas cópias.
set -u
umask 077
DADOS=${FORJA_DADOS:-/var/lib/forja}
DEST=${FORJA_COPIAS:-/root/backups-forja}
CHAVE=${FORJA_CHAVE:-}
REMOTO=${FORJA_REMOTO:-}
HOJE=$(date +%F)
mkdir -p "$DEST"
TMP=$(mktemp -d "$DEST/.tmp.XXXXXX") || exit 1
trap 'rm -rf "$TMP"' EXIT  # só a pasta criada na linha acima
falhou=0

diz() { echo "$(date +%FT%T) $*"; }

fazer() {  # $1: inscritos ou contas. Deixa em $TMP/$1.db.gz uma cópia inteira e conferida
  local banco="$DADOS/$1.db" nova="$TMP/$1.db" tirar=''
  # só na cópia: sessões, links e cadastros pela metade não servem para restaurar, e sobrariam nela depois de vencidos
  [ "$1" = contas ] && tirar='DELETE FROM sessoes; DELETE FROM links; DELETE FROM pendentes; VACUUM;'
  # VACUUM INTO copia de uma vez só; o .backup recomeçava a cada gravação e, com o jogo em uso, podia não terminar.
  sqlite3 -bail -cmd '.timeout 30000' "$banco" "VACUUM INTO '$nova'" && sqlite3 -bail "$nova" "$tirar" &&
    [ "$(sqlite3 "$nova" 'PRAGMA integrity_check;')" = ok ] && gzip "$nova" && gzip -t "$nova.gz"
}

boa() {  # $1: inscritos ou contas; $2: a cópia. Só se não perdeu linhas demais desde a última boa; sendo boa, guarda a contagem
  local marca="$DEST/linhas-$1" antes=0 linhas
  gunzip -c "$2" > "$TMP/contar.db" || return 1
  linhas=$(sqlite3 "$TMP/contar.db" "SELECT count(*) FROM $1;" 2>/dev/null) || linhas=0  # banco recriado pode nem ter a tabela
  [ -e "$marca" ] && antes=$(cat "$marca")
  [[ $antes =~ ^[0-9]+$ ]] || { diz "$1: contagem guardada ilegível"; return 1; }
  # banco sumido e recriado vazio passa por todas as outras conferências
  if { [ "$linhas" -eq 0 ] && [ "$antes" -gt 0 ]; } || { [ "$antes" -ge 20 ] && [ $((linhas * 2)) -lt "$antes" ]; }; then
    diz "$1: SUSPEITA, caiu de $antes para $linhas linhas"; return 1
  fi
  echo "$linhas" > "$marca"
}

copiar() {  # $1: inscritos ou contas. Devolve 0: cópia boa; 1: não saiu cópia de um banco que devia existir; 2: cópia suspeita
  local banco="$DADOS/$1.db" feita="$DEST/$1_$HOJE.db.gz" antigas
  [ -d "$DADOS" ] || { diz "$1: a pasta de dados não existe"; return 1; }
  # sem o arquivo, o sqlite3 criaria um vazio, do root, que o serviço não abriria
  if [ ! -e "$banco" ]; then
    antigas=$(find "$DEST" -maxdepth 1 -name "$1_*.db.gz")
    # só é normal antes da primeira vez: com cópia guardada, banco já visto ou restos dele, o banco sumiu
    if [ -n "$antigas" ] || [ -e "$DEST/visto-$1" ] || [ -e "$banco-wal" ] || [ -e "$banco-shm" ]; then
      diz "$1: o banco SUMIU"; return 1
    fi
    diz "$1: ainda não existe"; return 0
  fi
  : > "$DEST/visto-$1"
  if [ -e "$feita" ]; then
    diz "$1: já existe a cópia de hoje"
    boa "$1" "$feita" && return 0
    # a de hoje é suspeita: só dá lugar a uma boa
    fazer "$1" && boa "$1" "$TMP/$1.db.gz" && mv "$TMP/$1.db.gz" "$feita" && { diz "$1: banco OK"; return 0; }
    return 2
  fi
  # a cópia só ganha o nome final inteira e conferida
  fazer "$1" && mv "$TMP/$1.db.gz" "$feita" || { diz "$1: banco FALHOU"; return 1; }
  boa "$1" "$feita" || return 2
  diz "$1: banco OK"
}

md5_de() { rclone md5sum "$1" 2>/dev/null | cut -c1-32; }

remoto_valido() {  # "nome:pasta" de um remoto configurado. Sem isso o rclone gravaria numa pasta local e diria que deu certo
  local nomes
  [[ $REMOTO =~ ^[^:/]+: ]] || return 1
  nomes=$(rclone listremotes) || return 1
  grep -qxF "${REMOTO%%:*}:" <<< "$nomes"
}

enviar() {  # $1: inscritos ou contas; $2: o que copiar() devolveu. Cifra a cópia de hoje, envia e confere; se já foi, confere de novo
  # a suspeita nunca grava por cima do que já está no destino: pode ser a cópia boa de hoje
  local modo=--ignore-times
  [ "$2" = 0 ] || modo=--ignore-existing
  local nome="$1_$HOJE.db.gz.gpg" marca="$DEST/enviada-$1" origem dia de_origem cifrada
  [ -r "$CHAVE" ] || { diz "envio $1: falta a chave pública"; return 1; }
  remoto_valido || { diz "envio $1: o destino não é um remoto do rclone"; return 1; }
  origem=$(md5_de "$DEST/$1_$HOJE.db.gz")
  [ -n "$origem" ] || return 1
  # a marca guarda o dia, o md5 da cópia daqui e o do arquivo cifrado que foi
  if [ -r "$marca" ] && read -r dia de_origem cifrada < "$marca" && [ "$dia" = "$HOJE" ] && [ "$de_origem" = "$origem" ] &&
    [ "$(md5_de "$REMOTO/$nome")" = "$cifrada" ]; then
    diz "envio $1: a cópia de hoje continua no destino"; return 0
  fi
  mkdir -p "$TMP/$1" &&
    gpg --batch --quiet --no-tty --recipient-file "$CHAVE" --output "$TMP/$1/$nome" --encrypt "$DEST/$1_$HOJE.db.gz" &&
    rclone copyto "$modo" "$TMP/$1/$nome" "$REMOTO/$nome" &&
    rclone check "$TMP/$1" "$REMOTO" --one-way &&  # compara o md5 dos dois lados
    echo "$HOJE $origem $(md5_de "$TMP/$1/$nome")" > "$marca"
}

podar() {  # $1: inscritos ou contas. Só os nomes exatos das cópias desse banco, com mais de 30 dias
  if [ "$1" = inscritos ] && [ ! -e "$DEST/poda-inscritos-liberada" ]; then return 0; fi
  local corte lista nome
  find "$DEST" -maxdepth 1 -type f -name "$1_[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9].db.gz" -mtime +30 -print -delete
  corte=$(date -d '30 days ago' +%F 2>/dev/null || date -v-30d +%F)
  lista=$(rclone lsf --files-only "$REMOTO") || return 1
  while IFS= read -r nome; do
    [[ $nome =~ ^$1_([0-9]{4}-[0-9]{2}-[0-9]{2})\.db\.gz\.gpg$ ]] || continue
    [[ ${BASH_REMATCH[1]} < $corte ]] || continue
    # sem a lixeira do Drive: passando por ela, quem saiu ficaria guardado mais 30 dias
    rclone deletefile --drive-use-trash=false "$REMOTO/$nome" || return 1
    diz "apagada no destino: $nome"
  done <<< "$lista"
}

# cada banco segue sozinho: a falha de um não segura a cópia do outro
for qual in inscritos contas; do
  copiar "$qual"; como=$?
  [ $como = 0 ] || falhou=1
  if [ $como != 1 ] && [ -e "$DEST/${qual}_$HOJE.db.gz" ]; then
    if enviar "$qual" $como; then
      diz "envio $qual: OK"
      # sem a cópia de hoje deste banco boa, enviada e conferida, nenhuma antiga dele sai
      if [ $como = 0 ]; then
        podar "$qual" || { diz "poda: FALHOU"; falhou=1; }
      fi
    else
      diz "envio $qual: FALHOU"; falhou=1
    fi
  fi
done
# o vigia avisa quando esta data para de andar
[ $falhou = 0 ] && echo "$HOJE" > "$DEST/ultima-conferida"
exit $falhou
