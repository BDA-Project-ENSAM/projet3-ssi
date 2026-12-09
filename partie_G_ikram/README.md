# Partie G. Abandons des écritures en charge mixte

Nous mesurons l’effet de la part de lectures et du mode `DEFERRABLE` sur les erreurs `40001` des transactions d’écriture.

## Protocole

- PostgreSQL 16.15 dans `tp_conc_pg`, base `concurrence`, rôle `etudiant`. La table `recherche.gardes2` contient 1 000 médecins et 50 services. Le script recrée la table et son index sur `service` avant chaque essai.
- `pgbench` utilise 16 clients, 4 fils, 10 s, une seule tentative et `--failures-detailed`. Les poids écriture:lecture sont 1:0, 3:1, 1:1 et 1:3. Les 40 essais (cinq par couple mode-part) sont mélangés avec la graine 2026. À 0 %, seul le script d’écriture est chargé dans les deux séries.
- Les écritures utilisent [garde_rw.sql](../environnement/sql/garde_rw.sql). Les lectures exécutent la même agrégation par service. La copie temporaire de [lecture_ro_nondef.sql](../environnement/sql/lecture_ro_nondef.sql) déclare explicitement `SERIALIZABLE READ ONLY NOT DEFERRABLE`. [lecture_ro.sql](../environnement/sql/lecture_ro.sql) déclare `SERIALIZABLE READ ONLY DEFERRABLE`.
- Le journal transactionnel de `pgbench` identifie le script de chaque validation ou échec. Les deux décomptes sont contrôlés contre les totaux `pgbench`. Le taux d’abandon des écritures rapporte leurs `40001` à toutes leurs transactions finalisées, validations et échecs compris.

## Résultats

| Lectures visées | Mode | Lectures observées | Abandons écr. ± IC 95 % | 40001 lec. | TPS totaux | Latence (ms) |
|---:|:---|---:|---:|---:|---:|---:|
| 0 % | DEFERRABLE | 0,00 % | 77,99 ± 3,13 % | 0 | 521,3 | 6,83 |
| 0 % | NON DEFERRABLE | 0,00 % | 77,86 ± 3,92 % | 0 | 564,0 | 6,44 |
| 25 % | DEFERRABLE | 25,02 % | 69,04 ± 3,56 % | 0 | 1 066,3 | 7,53 |
| 25 % | NON DEFERRABLE | 25,02 % | 76,43 ± 3,62 % | 21 324 | 666,0 | 6,26 |
| 50 % | DEFERRABLE | 50,23 % | 58,53 ± 4,78 % | 0 | 1 307,7 | 9,10 |
| 50 % | NON DEFERRABLE | 50,08 % | 72,98 ± 4,05 % | 44 884 | 987,8 | 5,46 |
| 75 % | DEFERRABLE | 75,16 % | 43,67 ± 6,25 % | 0 | 1 587,5 | 9,46 |
| 75 % | NON DEFERRABLE | 74,92 % | 63,48 ± 4,61 % | 51 981 | 1 486,3 | 5,35 |

Les valeurs sont des moyennes de cinq essais, sauf le nombre de `40001` en lecture, qui est cumulé. L’IC à 95 % est calculé par la loi de Student sur les cinq taux par essai. La part observée rapporte les lectures finalisées à toutes les transactions finalisées. Le débit total compte les validations par seconde pour les deux scripts. La latence est la moyenne agrégée du rapport `pgbench`, qui inclut les échecs avec ces options.

![Taux d’abandon 40001 des écritures en fonction de la part de lectures, avec et sans DEFERRABLE](resultats/abandons_ecritures.png)

De 0 à 75 % de lectures, les abandons d’écriture passent de 77,99 à 43,67 % avec DEFERRABLE et de 77,86 à 63,48 % sans DEFERRABLE. À 75 %, DEFERRABLE réduit le taux observé de 19,81 points, avec une latence agrégée de 9,46 ms contre 5,35 ms sans DEFERRABLE. Aucune lecture différable n’a reçu de 40001 dans cette série, contre 118 189 erreurs en lecture sans DEFERRABLE.

## Reproduction

Depuis la racine du dépôt, avec le conteneur de test démarré et Matplotlib installé. `--sortie` isole les nouvelles mesures de celles du [CSV archivé](resultats/charge_mixte.csv).

```powershell
python -m pip install matplotlib
python partie_G_ikram/mesurer_charge_mixte.py --sortie .\charge_mixte_nouvel_essai --journaux .\charge_mixte_journaux
```

`--analyse-seule` régénère la figure depuis le CSV sans exécuter PostgreSQL.
