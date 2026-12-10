# Partie F : granularité des verrous

On reprend la charge « un service par client » de la partie C (aucun vrai conflit) et on change seulement
la façon dont PostgreSQL verrouille les lectures. 8 clients, 10 s, une tentative, 5 essais par configuration.

| Config | Réglage | Verrous posés par une lecture | Abandons | Débit (tx/s) |
|---|---|---|---|---|
| P0 | défaut | 6 pages (toute la table) | 47,28 % ± 1,41 | 3 788 |
| P1 | `max_pred_locks_per_page = 1000` | 1 verrou de relation | 70,12 % ± 0,72 | 2 460 |
| P2 | `CLUSTER` par service, `fillfactor = 10` | 6 pages du service | 0,41 % ± 0,02 | 7 330 |
| P3 | `per_page = per_relation = 1000` | 100 verrous de ligne | 0,31 % ± 0,05 | 6 026 |

Quand les verrous ne couvrent plus les lignes des autres services, les annulations disparaissent presque.
En P1, les 100 verrous de ligne dépassent `max_pred_locks_per_relation` et sont promus en verrou de relation.

Mesures faites sur un second poste (PostgreSQL 16.15 sous Linux) : on compare les configurations entre
elles, pas avec les chiffres de la partie C.

```bash
docker cp partie_F_complements/scripts/garde_priv.sql tp_conc_pg:/tmp/garde_priv.sql
./partie_F_complements/scripts/hypothese_pages.sh
./partie_F_complements/scripts/granularite_verrous.sh
```

Le script recrée `recherche.medecins` et remet les paramètres par défaut à la fin.

## Validation sur un second environnement (Douae)

Experiences reproduites sous Windows avec Docker et PostgreSQL 16.15.
8 clients, 2 threads, 10 secondes, 5 repetitions et une seule tentative.

| Config | Abandons moyens (%) +/- IC 95 % | TPS moyens +/- IC 95 % |
|---|---:|---:|
| P0 | 56.03 +/- 2.17 | 2821 +/- 387 |
| P1 | 80.39 +/- 1.30 | 1440 +/- 155 |
| P2 | 0.38 +/- 0.04 | 5258 +/- 954 |
| P3 | 0.48 +/- 0.08 | 5046 +/- 422 |

Les resultats confirment la forte reduction des abandons en P2 et P3.
La promotion des verrous vers la relation en P1 augmente les abandons.

## Influence de max_pred_locks_per_transaction

Configuration P0, cinq essais par valeur.
Intervalles de confiance a 95 % calcules avec la loi de Student.

| Valeur | Abandons moyens (%) +/- IC 95 % | TPS moyens +/- IC 95 % | Tuple | Page | Relation |
|---|---:|---:|---:|---:|---:|
| 64 | 56.62 +/- 3.36 | 2788 +/- 318 | 9 | 75 | 0 |
| 32 | 55.48 +/- 2.67 | 2782 +/- 151 | 5 | 88 | 0 |
| 256 | 56.18 +/- 1.71 | 2750 +/- 244 | 1 | 95 | 0 |
| 1024 | 56.33 +/- 3.99 | 2707 +/- 614 | 0 | 89 | 0 |

La variation du parametre ne montre pas d'amelioration nette du taux d'abandon ni du debit.
Les verrous de page restent dominants lors des observations ponctuelles.

La valeur initiale 64 a ete restauree apres les experiences.

Script de reproduction : scripts/max_pred_locks_transaction.sh


Fichiers des mesures de Douae :
- resultats/hypothese_pages_douae.csv
- resultats/granularite_verrous_douae.txt
- resultats/max_pred_locks_transaction.csv
- resultats/max_pred_locks_verrous.csv
