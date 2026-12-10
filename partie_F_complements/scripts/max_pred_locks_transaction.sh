#!/usr/bin/env bash
set -euo pipefail
export MSYS_NO_PATHCONV=1

psql_cmd() {
  docker exec -i tp_conc_pg psql -X -U etudiant -d concurrence -v ON_ERROR_STOP=1 "$@"
}

restart_pg() {
  docker restart tp_conc_pg
  for i in $(seq 1 30); do
    if docker exec tp_conc_pg pg_isready -U etudiant -d concurrence >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  return 1
}

restore() {
  psql_cmd -c "ALTER SYSTEM RESET max_pred_locks_per_transaction" &&
  restart_pg &&
  psql_cmd -c "SHOW max_pred_locks_per_transaction"
}

trap 'rc=$?; trap - EXIT; restore || exit 1; exit "$rc"' EXIT

OUT=partie_F_complements/resultats/max_pred_locks_transaction.csv
LOCKS=partie_F_complements/resultats/max_pred_locks_verrous.csv

echo "valeur,repetition,transactions,echecs,taux_abandon_pct,tps" > "$OUT"
echo "valeur,type_verrou,nombre" > "$LOCKS"

for n in 64 32 256 1024; do
  echo "=== Valeur $n ==="

  psql_cmd -c "ALTER SYSTEM SET max_pred_locks_per_transaction = $n"
  restart_pg

  actual=$(psql_cmd -Atq -c "SHOW max_pred_locks_per_transaction")
  [[ "$actual" = "$n" ]] || exit 1

  for r in $(seq 1 5); do

    psql_cmd -q <<SQL
DROP TABLE IF EXISTS recherche.medecins;
CREATE TABLE recherche.medecins(
  id int PRIMARY KEY,
  service int NOT NULL,
  de_garde boolean NOT NULL DEFAULT true
) WITH (fillfactor=100);

INSERT INTO recherche.medecins(id,service)
SELECT g,(g % 10)+1 FROM generate_series(1,1000) g;

CREATE INDEX idx_medecins_service
ON recherche.medecins(service);

VACUUM ANALYZE recherche.medecins;
SQL

    tmp=$(mktemp)

    docker exec tp_conc_pg pgbench -U etudiant \
      -n -c 8 -j 2 -T 10 --max-tries=1 \
      --failures-detailed -f /tmp/garde_priv.sql \
      concurrence > "$tmp" 2>&1 &

    pid=$!

    if [ "$r" = 1 ]; then
      sleep 3

      psql_cmd -Atq -F ',' -c "
        SELECT $n, v.locktype, count(l.locktype)
        FROM (VALUES ('tuple'),('page'),('relation')) v(locktype)
        LEFT JOIN pg_locks l
          ON l.locktype = v.locktype
          AND l.mode = 'SIReadLock'
          AND l.database = (SELECT oid FROM pg_database WHERE datname = current_database())
          AND l.relation IN (
            'recherche.medecins'::regclass,
            'recherche.idx_medecins_service'::regclass,
            'recherche.medecins_pkey'::regclass
          )
        GROUP BY v.locktype
        ORDER BY v.locktype;
      " | tee -a "$LOCKS"
    fi

    wait "$pid"

    tot=$(sed -n 's/.*number of transactions actually processed: \([0-9]*\).*/\1/p' "$tmp")
    ech=$(sed -n 's/.*number of failed transactions: \([0-9]*\) (.*/\1/p' "$tmp")
    pct=$(sed -n 's/.*number of failed transactions: [0-9]* (\([0-9.]*\)%).*/\1/p' "$tmp")
    tps=$(sed -n 's/^tps = \([0-9.]*\).*/\1/p' "$tmp")

    if [[ -z "$tot" || -z "$ech" || -z "$pct" || -z "$tps" ]]; then
      cat "$tmp"
      exit 1
    fi

    echo "$n,$r,$tot,$ech,$pct,$tps" | tee -a "$OUT"
    rm -f "$tmp"
  done
done

echo "Experiences terminees."