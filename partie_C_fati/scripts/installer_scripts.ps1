# Copie les scripts pgbench dans le conteneur (a lancer depuis le dossier scripts)
Get-Content .\garde_svc.sql  -Raw | docker exec -i tp_conc_pg sh -c "tr -d '\r' > /tmp/garde_svc.sql"
Get-Content .\garde_priv.sql -Raw | docker exec -i tp_conc_pg sh -c "tr -d '\r' > /tmp/garde_priv.sql"
