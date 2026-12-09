#!/usr/bin/env bash
# Reproduction du projet 3. Usage : ./reproduire.sh env | demo | analyse | complements | tout
set -euo pipefail
cd "$(dirname "$0")"
[ -f .env ] && set -a && . ./.env && set +a
export PGHOST=${PGHOST:-localhost} PGPORT=${PGPORT:-5434} PGUSER=${PGUSER:-etudiant}
export PGPASSWORD=${PGPASSWORD:-etudiant} PGDATABASE=${PGDATABASE:-concurrence}
PSQL="docker exec -i tp_conc_pg psql -U etudiant"

env_() {
  docker compose up -d --wait
  $PSQL -d concurrence -c "SELECT version()"
  $PSQL -d concurrence -v nb_services=50 -f /tmp/sql/01_setup.sql
  $PSQL -d concurrence -c "SELECT count(*) AS medecins, count(DISTINCT service) AS services FROM recherche.gardes2"
}
demo()    { python3 partie_A_youssra/demo_automatique.py; }
analyse() { python3 analyse/analyse_commune.py > /dev/null && python3 analyse/rejeu_graphe.py --demo
            echo "Statistiques : analyse/RESULTATS.md, analyse/resultats/, analyse/figures/"; }
complements() {
  docker cp partie_F_complements/scripts/garde_priv.sql tp_conc_pg:/tmp/garde_priv.sql
  REPS=${REPS:-5} ./partie_F_complements/scripts/hypothese_pages.sh
  ./partie_F_complements/scripts/granularite_verrous.sh
}
case "${1:-}" in
  env) env_ ;; demo) demo ;; analyse) analyse ;; complements) complements ;;
  tout) env_; demo; analyse; complements ;;
  *) echo "Usage : $0 env | demo | analyse | complements | tout"; exit 1 ;;
esac
