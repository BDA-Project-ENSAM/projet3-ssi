# Partie E — Stratégies de reprise après une erreur 40001 (Q3)

Responsable : Meryem.

**Question (sujet 3, Q3).** Après une erreur 40001 en SERIALIZABLE, quelle stratégie de reprise minimise le temps perdu : reprise immédiate, attente aléatoire ou ré-ordonnancement ? Quel est l'effet d'un temps de calcul entre la lecture et l'écriture ?

## Stratégies comparées

| Stratégie (`--strategie`) | Après un 40001 |
| --- | --- |
| `aucune` | la transaction est perdue (référence) |
| `immediate` | rejouée aussitôt |
| `aleatoire` | rejouée après une attente uniforme de 0 à 10 ms |
| `reordonnancement` | remise en fin de file : le client exécute d'abord une autre transaction (service tiré au hasard), puis revient à celle qui a échoué |

Toutes les stratégies avec reprise : 10 tentatives au plus par transaction. La stratégie `reordonnancement` est implémentée dans `scripts/client_ssi.py` (racine du dépôt).

## Résultats

8 clients, 10 s, 3 répétitions, moyennes ± IC à 95 %. Comparaisons par test t de Welch (`analyse/analyse_commune.py`, sortie `analyse/resultats/E_tests.csv`).

| Charge | Stratégie | Débit (tx/s) | Échecs finaux | Latence moy. |
| --- | --- | --- | --- | --- |
| 50 services, 0 ms | Sans reprise | 707 ± 230 | 22,6 % | 8,8 ms |
| | Immédiate | 640 ± 20 | 0,01 % | 12,4 ms |
| | Aléatoire | 580 ± 160 | 0,00 % | 13,8 ms |
| | Ré-ordonnancement | 762 ± 248 | 0,01 % | 13,5 ms |
| 1 service, 0 ms | Sans reprise | 140 ± 13 | 85,5 % | 8,2 ms |
| | Immédiate | 142 ± 9 | 22,7 % | 43,4 ms |
| | Aléatoire | 164 ± 6 | **6,2 %** | 45,3 ms |
| | Ré-ordonnancement | 161 ± 40 | 23,9 % | 68,8 ms |

Résultats à 5 et 20 ms de calcul : `resultats/q3/q3_recap.csv`. Figures : `resultats/q3/slide12_strategies.png`, `resultats/q3/slide14_temps_calcul.png`, `resultats/q3_forte_contention/slide12_strategies.png`.

- **Rejouer est indispensable** : sans reprise, 22,6 % à 37,9 % des transactions sont perdues (85,5 % en contention maximale).
- **Contention modérée (50 services)** : aucune différence significative entre les trois reprises, à 0, 5 et 20 ms (Welch, p de 0,07 à 0,94).
- **Contention maximale (1 service)** : l'attente aléatoire fait moins d'échecs que la reprise immédiate (−16,5 points, p < 0,001) et que le ré-ordonnancement (−17,7 points, p = 0,003), avec plus de débit que la reprise immédiate (p = 0,002). Le ré-ordonnancement ne se distingue pas de la reprise immédiate : la transaction intercalée touche le même service et crée le même délai pour tous les clients, qui restent synchronisés.
- **Temps de calcul (0 → 20 ms)** : tentatives annulées d'environ 23 % à 44 %, latence × 4. Le ré-ordonnancement allonge encore la latence (78,5 ms contre 51,6 ms en reprise immédiate à 20 ms).
- **Recommandation** : rejouer avec une courte attente aléatoire et un plafond d'essais ; garder les transactions courtes.

## Limites

- 3 répétitions : intervalles larges ; une absence de différence significative n'est pas une preuve d'équivalence.
- **Démarrage à froid** : les premières mesures de chaque session, juste après le démarrage du conteneur et la recréation de la table, sont plus lentes (`reordonnancement_5ms_r2`, `reordonnancement_20ms_r2` ; `immediate_5ms_r1` dans la première session ; voir l'ordre dans `journal.txt`). Elles sont conservées. Elles élargissent les intervalles du ré-ordonnancement à 5 et 20 ms, mais ne changent aucune conclusion.
- Une seule charge synthétique, 8 clients, une seule machine (Windows, Docker).

## Contenu

```
scripts/lancer_q3.py     lance les mesures (utilise ../../scripts/client_ssi.py, ou une copie posée à côté)
scripts/graphes_q3.py    figures et tableau récapitulatif
resultats/q3/                  50 services, index sur service, temps de calcul 0, 5, 20 ms
resultats/q3_forte_contention/ 1 seul service, 0 ms
```

Dans chaque dossier : `brut/` (une ligne par tentative), `q3_commun.csv` (format commun), `q3_details.csv`, `q3_recap.csv`, `journal.txt` (version, plan d'exécution, ordre des exécutions) et les figures.

## Refaire les mesures

Depuis `partie_E_meryem/scripts/`, avec `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD`, `PGDATABASE` :

```bash
docker exec tp_conc_pg psql -U etudiant -d concurrence -v nb_services=50 -f /tmp/sql/01_setup.sql
python lancer_q3.py --strategies aucune,immediate,aleatoire,reordonnancement
python graphes_q3.py

docker exec tp_conc_pg psql -U etudiant -d concurrence -v nb_services=1 -f /tmp/sql/01_setup.sql
python lancer_q3.py --strategies aucune,immediate,aleatoire,reordonnancement --etiquette forte_contention --calculs 0
python graphes_q3.py --etiquette forte_contention
docker exec tp_conc_pg psql -U etudiant -d concurrence -v nb_services=50 -f /tmp/sql/01_setup.sql
```

Paramètres fixes : 8 clients, 10 s, 3 répétitions, 10 essais max, graine 2026 (ordre mélangé), table remise à zéro et `VACUUM ANALYZE` avant chaque exécution. `--reprendre` saute les exécutions déjà enregistrées ; `--test` fait un essai rapide dans `resultats/q3_TEST/` (à ne pas utiliser).
