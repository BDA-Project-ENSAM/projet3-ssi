#!/usr/bin/env bash
# Partie F : abandons de la charge à service privé selon la granularité des verrous (P0 à P3).
# Variables : PSQL, PGB (base ajoutée à la fin), SCRIPT, REPS (5 par défaut), CONFIGS.
set -euo pipefail
PSQL=${PSQL:-"docker exec -i tp_conc_pg psql -U etudiant"}
PGB=${PGB:-"docker exec -i tp_conc_pg pgbench -U etudiant"}
SCRIPT=${SCRIPT:-/tmp/garde_priv.sql}
REPS=${REPS:-5}
BASE=concurrence
ICI=$(cd "$(dirname "$0")" && pwd)
OUT="$ICI/../resultats/hypothese_pages.csv"

creer() {   # $1 = fillfactor, $2 = 1 si CLUSTER
  $PSQL -q -v ON_ERROR_STOP=1 $BASE <<SQL
DROP TABLE IF EXISTS recherche.medecins;
CREATE SCHEMA IF NOT EXISTS recherche;
CREATE TABLE recherche.medecins(id int PRIMARY KEY, service int NOT NULL, de_garde boolean NOT NULL DEFAULT true)
  WITH (fillfactor = $1);
INSERT INTO recherche.medecins(id, service) SELECT g, (g % 10) + 1 FROM generate_series(1, 1000) g;
CREATE INDEX idx_medecins_service ON recherche.medecins(service);
$( [ "$2" = 1 ] && echo "CLUSTER recherche.medecins USING idx_medecins_service;" )
VACUUM ANALYZE recherche.medecins;
SQL
}
pages_partagees() {  # nombre moyen de services par page de la table
  $PSQL -Atq $BASE -c "SELECT round(avg(n),2) FROM (SELECT count(DISTINCT service) n FROM recherche.medecins GROUP BY (ctid::text::point)[0]) t"
}
regler() {  # $1 = max_pred_locks_per_page, $2 = max_pred_locks_per_relation
  $PSQL -q $BASE -c "ALTER SYSTEM SET max_pred_locks_per_page = $1" \
                 -c "ALTER SYSTEM SET max_pred_locks_per_relation = $2" -c "SELECT pg_reload_conf()" >/dev/null
  sleep 1
}

[ "${AJOUT:-0}" = 1 ] || echo "config,repetition,services_par_page,transactions,echecs,taux_abandon_pct,tps" > "$OUT"
for cfg in ${CONFIGS:-P0 P1 P2 P3}; do
  case $cfg in
    P0) ff=100; cl=0; mp=2;    mr=-2 ;;
    P1) ff=100; cl=0; mp=1000; mr=-2 ;;
    P2) ff=10;  cl=1; mp=2;    mr=-2 ;;
    P3) ff=100; cl=0; mp=1000; mr=1000 ;;
  esac
  regler $mp $mr
  for r in $(seq 1 "$REPS"); do
    creer $ff $cl
    spp=$(pages_partagees)
    sortie=$($PGB -n -c 8 -j 2 -T 10 --max-tries=1 --failures-detailed -f "$SCRIPT" $BASE 2>&1)
    tot=$(echo "$sortie" | sed -n 's/.*number of transactions actually processed: \([0-9]*\).*/\1/p')
    ech=$(echo "$sortie" | sed -n 's/.*number of failed transactions: \([0-9]*\) (\([0-9.]*\)%).*/\1/p')
    pct=$(echo "$sortie" | sed -n 's/.*number of failed transactions: [0-9]* (\([0-9.]*\)%).*/\1/p')
    tps=$(echo "$sortie" | sed -n 's/^tps = \([0-9.]*\).*/\1/p')
    echo "$cfg,$r,$spp,$tot,$ech,$pct,$tps" | tee -a "$OUT"
  done
done
$PSQL -q $BASE -c "ALTER SYSTEM RESET max_pred_locks_per_page" -c "ALTER SYSTEM RESET max_pred_locks_per_relation" -c "SELECT pg_reload_conf()" >/dev/null
echo "Résultats : $OUT"
