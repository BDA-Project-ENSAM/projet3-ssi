#!/usr/bin/env bash
# Partie F : granularité des verrous SIRead posés par la lecture d'un service, pour chaque configuration.
# Même table et mêmes réglages que hypothese_pages.sh ; une lecture SERIALIZABLE du service 1, puis pg_locks.
set -euo pipefail
PSQL=${PSQL:-"docker exec -i tp_conc_pg psql -U etudiant"}
BASE=concurrence
for cfg in P0 P1 P2 P3; do
  case $cfg in
    P0) ff=100; cl=0; mp=2;    mr=-2 ;;
    P1) ff=100; cl=0; mp=1000; mr=-2 ;;
    P2) ff=10;  cl=1; mp=2;    mr=-2 ;;
    P3) ff=100; cl=0; mp=1000; mr=1000 ;;
  esac
  $PSQL -q $BASE -c "ALTER SYSTEM SET max_pred_locks_per_page = $mp" -c "ALTER SYSTEM SET max_pred_locks_per_relation = $mr" -c "SELECT pg_reload_conf()" >/dev/null
  sleep 1
  $PSQL -q $BASE <<SQL >/dev/null
DROP TABLE IF EXISTS recherche.medecins;
CREATE TABLE recherche.medecins(id int PRIMARY KEY, service int NOT NULL, de_garde boolean NOT NULL DEFAULT true) WITH (fillfactor = $ff);
INSERT INTO recherche.medecins(id, service) SELECT g, (g % 10) + 1 FROM generate_series(1, 1000) g;
CREATE INDEX idx_medecins_service ON recherche.medecins(service);
$( [ "$cl" = 1 ] && echo "CLUSTER recherche.medecins USING idx_medecins_service;" )
VACUUM ANALYZE recherche.medecins;
SQL
  res=$($PSQL -Atq $BASE <<'SQL'
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT count(*) FROM recherche.medecins WHERE service = 1 AND de_garde;
SELECT string_agg(n || ' ' || t, ', ' ORDER BY t) FROM (
  SELECT l.locktype || CASE WHEN c.relname LIKE 'idx%' THEN ' (index)' ELSE ' (table)' END AS t, count(*) n
  FROM pg_locks l JOIN pg_class c ON c.oid = l.relation
  WHERE l.mode = 'SIReadLock' AND l.pid = pg_backend_pid() GROUP BY 1) x;
COMMIT;
SQL
)
  pages=$($PSQL -Atq $BASE -c "SELECT count(DISTINCT (ctid::text::point)[0]) FROM recherche.medecins")
  echo "$cfg | pages de la table : $pages | verrous SIRead : $(echo "$res" | tail -1)"
done
$PSQL -q $BASE -c "ALTER SYSTEM RESET max_pred_locks_per_page" -c "ALTER SYSTEM RESET max_pred_locks_per_relation" -c "SELECT pg_reload_conf()" >/dev/null
