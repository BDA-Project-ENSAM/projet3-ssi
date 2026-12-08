#!/usr/bin/env bash
# Mesures Q2 avec pgbench : index (on/off) x nombre de clients x répétitions.
# Écrit une ligne CSV par exécution dans resultats/pgbench.csv
#
# Variables réglables (exemples) :
#   PGB="pgbench -h localhost -U etudiant"   (par défaut ; la base est ajoutée À LA FIN ; ATTENTION : dans pgbench, -d = debug)
#   PGB="docker exec -i tp_conc_pg pgbench -U etudiant"   (dans le conteneur)
#   BASE=concurrence
#   PSQL="docker exec -i tp_conc_pg psql -U etudiant -d concurrence"
#   SQLDIR=/tmp/sql   (dossier des fichiers .sql VU PAR pgbench ; dans Docker : /tmp/sql après docker cp)
#   CLIENTS="1 4 8 16 32"  REPS=3  DUREE=10  NBS=50  SCRIPT=garde_rw  INDEX_MODES="off on"
#   POIDS=8 EXTRA="-f $SQLDIR/lecture_ro.sql@2"  ETIQUETTE=avec_ro   (80 % gardes, 20 % lectures seules)
set -u
PGB=${PGB:-"pgbench -h ${PGHOST:-localhost} -U etudiant"}
BASE=${BASE:-concurrence}
PSQL=${PSQL:-"psql -h ${PGHOST:-localhost} -U etudiant -d concurrence"}
SQLDIR=${SQLDIR:-"$(cd "$(dirname "$0")/../sql" && pwd)"}
LOCALSQL="$(cd "$(dirname "$0")/../sql" && pwd)"
CLIENTS=${CLIENTS:-"1 4 8 16 32"}
REPS=${REPS:-3}
DUREE=${DUREE:-10}
NBS=${NBS:-50}
SCRIPT=${SCRIPT:-garde_rw}
INDEX_MODES=${INDEX_MODES:-"off on"}
EXTRA=${EXTRA:-}
ETIQUETTE=${ETIQUETTE:-base}
OUT=${OUT:-"$(dirname "$0")/../resultats/pgbench.csv"}

[ -f "$OUT" ] || echo "etiquette,script,index,nb_services,clients,rep,tps,tx_ok,echecs,reprises,latence_ms,max_pred_locks" > "$OUT"
MPL=$($PSQL -At -c "SHOW max_pred_locks_per_transaction")

for idx in $INDEX_MODES; do
  $PSQL -q < "$LOCALSQL/0$([ "$idx" = on ] && echo 2_index_on || echo 3_index_off).sql"
  for c in $CLIENTS; do
    for r in $(seq 1 "$REPS"); do
      j=$(( c < 4 ? c : 4 ))
      res=$($PGB -n -c "$c" -j "$j" -T "$DUREE" -D nbs="$NBS" --max-tries=10 --failures-detailed \
            -f "$SQLDIR/$SCRIPT.sql${POIDS:+@$POIDS}" $EXTRA "$BASE" 2>&1)
      tps=$(echo "$res" | grep -m1 -oP 'tps = \K[0-9.]+')
      ok=$(echo "$res" | grep -m1 -oP 'number of transactions actually processed: \K[0-9]+')
      fail=$(echo "$res" | grep -m1 -oP 'number of failed transactions: \K[0-9]+'); fail=${fail:-0}
      retr=$(echo "$res" | grep -m1 -oP 'number of transactions retried: \K[0-9]+'); retr=${retr:-0}
      lat=$(echo "$res" | grep -m1 -oP 'latency average = \K[0-9.]+')
      echo "$ETIQUETTE,$SCRIPT,$idx,$NBS,$c,$r,$tps,$ok,$fail,$retr,$lat,$MPL" | tee -a "$OUT"
    done
  done
done
