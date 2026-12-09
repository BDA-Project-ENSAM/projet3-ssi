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
