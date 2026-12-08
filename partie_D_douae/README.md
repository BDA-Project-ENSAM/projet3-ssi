# Q2 — Facteurs influençant les abandons SSI (Douae)

PostgreSQL 16 sous Docker, base `concurrence`, conteneur `tp_conc_pg`. Les scripts utilisent le schéma `recherche` et uniquement les tables de test `gardes_p3_1000` et `gardes_p3` (les scripts de préparation les recréent : ne pas les lancer sur des données à conserver).

## Reproduction

Démarrer le conteneur (`docker start tp_conc_pg`). Dans PowerShell, ouvrir psql avec `docker exec -it tp_conc_pg psql -U etudiant -d concurrence`. Exécuter les scripts 01, 02, 03 dans cet ordre, en copiant les commandes dans psql ou en utilisant `psql -f` après copie des fichiers dans le conteneur. Pour DEFERRABLE, exécuter 04_preparation_deferrable puis suivre les blocs numérotés de 04_deferrable dans deux sessions distinctes. Ne pas lancer ce dernier fichier en bloc. Les scripts sont une reconstruction des manipulations, non retestée ici.

## Résultats

- Sur 1 000 lignes : Seq Scan 0,311 ms, verrou relation ; Index Scan 0,100 ms, deux verrous page (table et index).
- Sur 10 000 lignes : 1,014 ms contre 0,216 ms ; même changement de granularité.
- Lecture seule : 0 verrou sans concurrence, 3 avec concurrence sans DEFERRABLE, 0 rapporté avec DEFERRABLE. La capture finale montre seulement pg_locks : le BEGIN et l'attente initiale ne sont pas documentés. Les 0,867 ms correspondent à pg_locks, pas à l'attente.

## Limites

Les temps EXPLAIN Q2 sont des mesures individuelles et non des moyennes. Fati rapporte un Bitmap Index Scan, Q2 un Index Scan ; les scripts exacts et les verrous de Q1 ne sont pas fournis. Les pages physiques partagées constituent une hypothèse explicative des abandons résiduels, non une cause démontrée pour chaque abandon. La qualification de faux positif suppose des ensembles logiques de lecture/écriture effectivement disjoints. La comparaison DEFERRABLE ne mesure pas un taux d'abandon ni la durée d'attente. Les résultats Q1 sont déposés séparément par Fati ; cette archive contient uniquement les mesures Q2.

## Captures

Les captures sont les preuves originales des manipulations ; les noms précisent leur contenu.

Référence : documentation PostgreSQL 16, chapitre 13, Serializable Isolation Level ; Ports & Grittner (2012), Serializable Snapshot Isolation in PostgreSQL.
