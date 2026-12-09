# Partie E : stratégies de reprise (Meryem Abouchiba)

Après une erreur 40001 : ne pas rejouer, rejouer tout de suite, ou attendre 0 à 10 ms avant de rejouer
(10 tentatives au plus). On fait aussi varier le temps de calcul entre la lecture et l'écriture (0, 5, 20 ms).

Protocole : table `recherche.gardes2` (1 000 médecins, 50 services, index sur `service`), 8 clients,
10 s, 3 répétitions dans un ordre mélangé (graine 2026), table remise à zéro et `VACUUM ANALYZE` avant
chaque exécution. Série à part en forte contention : un seul service, 0 ms.

- `scripts/lancer_q3.py` lance les mesures (il appelle `client_ssi.py`), `scripts/graphes_q3.py` fait les figures
- `resultats/q3/` et `resultats/q3_forte_contention/` : `brut/` (une ligne par tentative), récapitulatifs,
  journal des exécutions

```bash
export PGHOST=localhost PGPORT=5434 PGUSER=etudiant PGPASSWORD=etudiant PGDATABASE=concurrence
cd partie_E_meryem/scripts
python lancer_q3.py
python lancer_q3.py --etiquette forte_contention --calculs 0   # table recréée avec nb_services=1
```

| Charge (0 ms) | Stratégie | Débit (tx/s) | Échecs finaux | Latence (ms) |
|---|---|---|---|---|
| 50 services | sans reprise | 707,10 ± 230,15 | 22,63 % | 8,79 |
| 50 services | immédiate | 640,49 ± 19,79 | 0,01 % | 12,42 |
| 50 services | aléatoire | 579,55 ± 160,24 | 0,00 % | 13,84 |
| 1 service | sans reprise | 139,84 ± 12,77 | 85,50 % | 8,23 |
| 1 service | immédiate | 141,78 ± 8,59 | 22,68 % | 43,39 |
| 1 service | aléatoire | 163,50 ± 5,73 | 6,19 % | 45,28 |

Rejouer est indispensable. À 50 services, immédiate et aléatoire ne se distinguent pas ; à un service,
l'attente aléatoire divise les échecs finaux par 3,7. Avec 20 ms de calcul, les tentatives annulées
passent d'environ 25 % à 44 %.
