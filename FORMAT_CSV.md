# Format CSV commun — Projet 3 SSI (fixé par P5)

Un seul fichier par personne et par expérience, dans `resultats/` :
`resultats/<experience>_<prenom>.csv` (exemple : `resultats/C_meryem.csv`).
**Une ligne = une exécution** (une répétition d'une configuration).
Séparateur : virgule. Décimales : **point** (pas de virgule). Encodage : UTF-8. Pas d'accents dans les en-têtes.

```
experience,configuration,repetition,clients,duree_s,transactions_finalisees,commits,echecs_finaux,erreurs_40001,reprises,latence_ms
```

| Colonne | Type | Unité | Définition |
|---|---|---|---|
| experience | texte | — | `A`, `B` ou `C` |
| configuration | texte | — | ce qui varie, sans espace : `sans_reprise`, `immediate`, `aleatoire`, `sans_index`, `avec_index`, `RR`, `SSI` |
| repetition | entier | — | 1, 2, 3 |
| clients | entier | — | nombre de clients simultanés |
| duree_s | réel | secondes | durée de la mesure (10 pour C) |
| transactions_finalisees | entier | — | **= commits + echecs_finaux** |
| commits | entier | — | transactions validées |
| echecs_finaux | entier | — | transactions abandonnées définitivement (après le dernier essai) |
| erreurs_40001 | entier | — | nombre total d'erreurs 40001 vues (toutes tentatives confondues) |
| reprises | entier | — | nombre total de ré-exécutions (tentatives − transactions finalisées) |
| latence_ms | réel | millisecondes | latence moyenne d'une transaction finalisée (1re tentative → fin), reprises comprises |

Calculs faits par `synthese.py` (ne pas les mettre dans le CSV) :
- débit (tx/s) = commits / duree_s
- taux d'échec (%) = 100 × echecs_finaux / (commits + echecs_finaux)
- reprises par transaction = reprises / transactions_finalisees

Contrôles automatiques (`controle_csv.py`) : colonnes présentes, nombres valides, transactions_finalisees = commits + echecs_finaux,
« sans_reprise » ⇒ reprises = 0, erreurs_40001 ≥ echecs_finaux, 3 répétitions par configuration.

## Remplir le CSV depuis pgbench (PostgreSQL 15+)

Ne pas écrire `-d concurrence` : dans pgbench, `-d` active le **mode debug**. La base se met à la fin.

```
pgbench -U etudiant -n -c 8 -j 2 -T 10 --max-tries=5 --failures-detailed -f /tmp/garde.sql concurrence > sortie.txt
python3 pgbench_vers_csv.py sortie.txt --experience C --configuration immediate --repetition 1 --clients 8 --duree 10 --out resultats/C_meryem.csv
```
Correspondance : commits = « transactions actually processed » ; echecs_finaux = « failed transactions » ;
reprises = « total number of retries » ; erreurs_40001 = reprises + « serialization failures » ; latence_ms = « latency average ».

## Remplir le CSV depuis le client Python `client_ssi.py`

```
python3 client_vers_csv.py meryem_aleatoire_r1.csv --experience C --configuration aleatoire --repetition 1 --clients 8 --duree 10 --out resultats/C_meryem.csv
```
