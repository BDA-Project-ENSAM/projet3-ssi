# Sujet 3 : le vrai coût de la sérialisabilité (SSI dans PostgreSQL), version 2 jours

Équipe : Youssra (coordination), Ikram (banc d'essai), Fati (Q1), Douae (Q2), Meryem (Q3).

## Contenu

```
sql/
  01_setup.sql             table recherche.gardes2 : 1 000 médecins répartis en N services
  02_index_on.sql          crée l'index sur service
  03_index_off.sql         supprime l'index
  garde_rw.sql             transaction de garde SERIALIZABLE (pgbench)
  lecture_ro.sql           lecture globale READ ONLY DEFERRABLE (pgbench)
  lecture_ro_nondef.sql    même lecture sans DEFERRABLE (comparaison)
  garde_rr_forupdate.sql   variante REPEATABLE READ + FOR UPDATE (comparaison)
scripts/
  run_pgbench.sh           mesures pgbench automatiques -> resultats/pgbench.csv   (Ikram, Douae)
  client_ssi.py            client Python, une ligne par tentative -> CSV           (Fati, Meryem)
  analyse_faux_positifs.py Q1 : part des abandons qui sont des faux positifs       (Fati)
  analyse_reprises.py      Q3 : comparaison des stratégies de reprise              (Meryem)
  courbes.py               courbes avec intervalles de confiance à 95 %            (Meryem)
resultats/                 tous les CSV et PNG produits
```

## 1. Préparation (Ikram, une seule fois)

```bash
cd 04_Environnement_TP/tp-concurrence && docker compose up -d
# copier les fichiers SQL dans le conteneur (pgbench les lit depuis le conteneur)
docker cp chemin/vers/projet_ssi/sql tp_conc_pg:/tmp/sql
docker exec -i tp_conc_pg psql -U etudiant -d concurrence -v nb_services=50 -f /tmp/sql/01_setup.sql
docker port tp_conc_pg        # repérer le port publié (souvent 5432) pour le client Python
pip install "psycopg[binary]" pandas matplotlib scipy
```

Variables pour tous les scripts, à mettre dans Git Bash :

```bash
export PGB="docker exec -i tp_conc_pg pgbench -U etudiant"   # la base est ajoutée à la fin ; pas de -d (= debug dans pgbench)
export PSQL="docker exec -i tp_conc_pg psql -U etudiant -d concurrence"
export SQLDIR=/tmp/sql
export PGHOST=localhost PGPORT=5432 PGUSER=etudiant PGDATABASE=concurrence   # pour le client Python
# si le rôle etudiant a un mot de passe : export PGPASSWORD=...
```

Tous les scripts Python se lancent depuis le dossier `scripts/`.

## 2. Expériences

### Q1 : faux positifs (Fati)
```bash
$PSQL < ../sql/03_index_off.sql
python3 client_ssi.py --clients 8 --duree 10 --strategie aucune --out ../resultats/q1_index_off.csv
$PSQL < ../sql/02_index_on.sql
python3 client_ssi.py --clients 8 --duree 10 --strategie aucune --out ../resultats/q1_index_on.csv
python3 analyse_faux_positifs.py ../resultats/q1_index_off.csv ../resultats/q1_index_on.csv
```
Faire aussi varier `--clients` (4, 8, 16) et `--nb-services` (10, 50, 200 ; refaire 01_setup.sql avec la même valeur).
Un abandon est un **faux positif certain** si aucune autre transaction du même service ne le chevauchait dans le temps.

### Q2 : facteurs (Douae)
```bash
# a) index et nombre de clients (5 clients x 2 modes x 3 répétitions x 10 s ≈ 5 min)
REPS=3 ETIQUETTE=base ./run_pgbench.sh

# b) 80 % de transactions de garde + 20 % de lectures seules, avec et sans DEFERRABLE
POIDS=8 EXTRA="-f $SQLDIR/lecture_ro.sql@2"        ETIQUETTE=ro_deferrable REPS=3 ./run_pgbench.sh
POIDS=8 EXTRA="-f $SQLDIR/lecture_ro_nondef.sql@2" ETIQUETTE=ro_normal     REPS=3 ./run_pgbench.sh

# c) max_pred_locks_per_transaction (nécessite un redémarrage)
$PSQL -c "ALTER SYSTEM SET max_pred_locks_per_transaction = 16"; docker restart tp_conc_pg; sleep 3
ETIQUETTE=mpl16 REPS=3 ./run_pgbench.sh
$PSQL -c "ALTER SYSTEM RESET max_pred_locks_per_transaction"; docker restart tp_conc_pg

# d) observer les verrous de prédicat pendant une mesure (dans une autre fenêtre)
$PSQL -c "SELECT locktype, count(*) FROM pg_locks WHERE mode='SIReadLock' GROUP BY 1"
$PSQL -c "EXPLAIN SELECT count(*) FROM recherche.gardes2 WHERE service = 7 AND de_garde"
```

### Q3 : stratégies de reprise et comparaison (Meryem)
```bash
for s in immediate aleatoire exponentielle; do
  for r in 1 2 3; do python3 client_ssi.py --clients 16 --duree 10 --strategie $s --out ../resultats/q3_${s}_r$r.csv; done
done
python3 analyse_reprises.py ../resultats/q3_*.csv

# comparaison REPEATABLE READ + FOR UPDATE
SCRIPT=garde_rr_forupdate ETIQUETTE=rr_forupdate REPS=3 ./run_pgbench.sh

# toutes les courbes
python3 courbes.py ../resultats/pgbench.csv
```

## 3. Premiers chiffres obtenus en test (PostgreSQL 16.15, 50 services, 8 clients, 4 s)

| Configuration | Abandons / tentatives | Faux positifs certains |
|---|---|---|
| Sans index | 80 % | 78 % des abandons |
| Avec index | 43 % | 71 % des abandons |

| Stratégie de reprise (8 clients) | Débit | Échecs définitifs | Temps perdu |
|---|---|---|---|
| Immédiate | ≈ 2 460 tx/s | 0,18 % | 13,1 s |
| Aléatoire (0 à 10 ms) | ≈ 2 850 tx/s | 0 % | 4,0 s |
| Exponentielle | ≈ 2 770 tx/s | 0 % | 6,9 s |

Ces chiffres viennent d'un test rapide sur une autre machine. Refaites les mesures avec plus de répétitions sur votre poste : ce sont **vos** mesures qui comptent pour le rapport.
