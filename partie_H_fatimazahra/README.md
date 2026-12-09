# Partie H : inscriptions aux examens (scénario métier local)

Fatimazahra. Règle métier : le nombre d'inscrits d'un examen ne dépasse jamais `places_max`.

## Scénario
- `recherche.examens(id, matiere, places_max)` : 20 examens de 30 places.
- `recherche.inscriptions(etudiant, examen)` : clé primaire (etudiant, examen), étudiants numérotés de 1 à 5000.
- Transaction (`sql/insc_rr.sql`, `sql/insc_ser.sql`) : lire le nombre d'inscrits de l'examen, puis insérer l'inscription s'il reste une place.
- Les tables partent vides : elles sont pleines en moins d'une seconde, et la suite des transactions ne fait plus que lire.

## Protocole
- PostgreSQL 16.15 (conteneur `tp_conc_pg`), pgbench, 10 s par essai, `--max-tries=1` (chaque 40001 est un abandon).
- REPEATABLE READ et SERIALIZABLE, 8 et 32 clients, avec et sans index sur `inscriptions(examen)`, 5 répétitions : 40 essais.
- Tables recréées avant chaque essai. Après chaque essai, `sql/anomalies.sql` compte les examens où inscrits > places_max.
- Réglage indispensable : `max_pred_locks_per_transaction = 1024`. Avec la valeur par défaut (64), un test préliminaire de SERIALIZABLE s'est arrêté avec « out of shared memory ».

## Reproduire
```powershell
cd partie_H_fatimazahra\scripts
powershell -ExecutionPolicy Bypass -File .\run_inscriptions.ps1   # écrit resultats\inscriptions.csv
python figure_inscriptions.py                                      # synthèse + figure
```

## Résultats (moyennes sur 5 essais)
| Niveau | Index | Clients | Examens au-dessus de la capacité (moy., sur 20) | Places en trop (moy.) | Abandon % moy. (min à max) | Débit moy. (tx/s) |
|---|---|---|---|---|---|---|
| REPEATABLE READ | sans index | 8 | 6.0 | 7.6 | 0.0 (0.0 à 0.0) | 7639 |
| REPEATABLE READ | sans index | 32 | 18.2 | 46.6 | 0.0 (0.0 à 0.0) | 9733 |
| REPEATABLE READ | avec index | 8 | 7.4 | 9.0 | 0.0 (0.0 à 0.0) | 8370 |
| REPEATABLE READ | avec index | 32 | 16.6 | 37.6 | 0.0 (0.0 à 0.0) | 11102 |
| SERIALIZABLE | sans index | 8 | 0.0 | 0.0 | 45.7 (11.1 à 92.4) | 2215 |
| SERIALIZABLE | sans index | 32 | 0.0 | 0.0 | 51.8 (27.5 à 91.1) | 1005 |
| SERIALIZABLE | avec index | 8 | 0.0 | 0.0 | 6.3 (4.1 à 8.9) | 3729 |
| SERIALIZABLE | avec index | 32 | 0.0 | 0.0 | 13.4 (12.3 à 15.1) | 3561 |

Données brutes : `resultats/inscriptions.csv` (une ligne par essai). Synthèse : `resultats/inscriptions_synthese.csv`.

![Figure](resultats/figure_inscriptions.png)

## Interprétation
- **L'anomalie existe en REPEATABLE READ.** Des examens dépassent leur capacité dans 20 essais sur 20 (de 3 à 20 examens sur 20, de 3 à 50 places en trop), et l'écart grandit avec 32 clients. SERIALIZABLE n'en produit aucune dans les 20 essais. C'est le résultat attendu.
- **SERIALIZABLE a un coût.** REPEATABLE READ n'abandonne presque rien (2 erreurs 40001 sur 20 essais, probablement une collision sur la clé (etudiant, examen)). SERIALIZABLE abandonne de 6 % à 52 % des transactions, et son débit est plus faible : avec index, 3 729 contre 8 370 tx/s à 8 clients (environ 2,2 fois moins) et 3 561 contre 11 102 tx/s à 32 clients (environ 3,1 fois moins).
- **L'index sur `inscriptions(examen)` aide beaucoup SERIALIZABLE.** L'abandon passe de 45,7 % à 6,3 % à 8 clients et de 51,8 % à 13,4 % à 32 clients, et le débit remonte de 2 215 à 3 729 tx/s et de 1 005 à 3 561 tx/s. Il ne change pas le résultat de REPEATABLE READ (les anomalies restent).
- **Sans index, SERIALIZABLE est instable.** À 8 clients l'abandon varie de 11 % à 92 % selon l'essai (2 essais sur 5 à plus de 92 %, avec moins de 520 transactions validées). Hypothèse non vérifiée : sans index, le comptage lit toute la table et pose un verrou de prédicat sur toute la relation, donc presque toute insertion concurrente entre en conflit. À confirmer avec `pg_locks` (SIReadLock).

## Limites
- Les examens se remplissent en moins d'une seconde, puis les transactions ne font que lire : les taux d'abandon mélangent la phase de remplissage et la phase de lecture.
- 5 essais de 10 s sur un seul poste : le débit varie beaucoup d'un essai à l'autre, surtout pour REPEATABLE READ à 32 clients (de 7 191 à 16 122 tx/s).
- La collision sur la clé (etudiant, examen) est ignorée par `ON CONFLICT DO NOTHING` ; elle est rare avec 5000 étudiants.
