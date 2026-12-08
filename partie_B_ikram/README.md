# Partie B · SERIALIZABLE et verrouillage explicite

**Responsable** Ikram

Les [deux diapositives HTML](../presentation/diapos_ikram_partie_b.html) présentent le protocole et les résultats.

## Objectif

Mesurer l’effet du nombre de clients concurrents sur le débit de transactions validées, le taux d’échec et la latence. Le banc d’essai compare deux scripts de gestion de gardes sous PostgreSQL 16.15.

## Stratégies comparées

| Stratégie | Lecture avant la mise à jour | Gestion des conflits |
| --- | --- | --- |
| `SERIALIZABLE` | `COUNT(*)` des médecins de garde du service. | PostgreSQL utilise Serializable Snapshot Isolation (SSI) pour surveiller les dépendances. Il peut annuler une transaction avec SQLSTATE `40001` pour prévenir une anomalie de sérialisation. |
| `REPEATABLE READ + FOR UPDATE` | Sélection et verrouillage des lignes des médecins de garde du service. | Une transaction concurrente peut attendre la libération des lignes. Sous `REPEATABLE READ`, une modification concurrente peut aussi provoquer une erreur `40001`. |

Dans les deux scripts, chaque transaction tire un service et un médecin de ce service au hasard, lit les médecins de garde puis inverse l’état de garde du médecin sélectionné. Voir [le script SERIALIZABLE](../environnement/sql/garde_rw.sql) et [le script avec verrouillage](../environnement/sql/garde_rr_forupdate.sql).

Le [script de benchmark](scripts/benchmark.py) enregistre chaque essai. Le [script d’analyse](scripts/analyse.py) calcule ensuite les agrégats et les figures.

## Protocole expérimental

- PostgreSQL et `pgbench` 16.15 dans le conteneur Docker `tp_conc_pg`. Le script utilise la base `concurrence` et le rôle `etudiant`.
- 1 000 médecins répartis sur 50 services. Le script recrée la table au début de chaque essai et active l’index sur `service`.
- 1, 4, 8, 16 et 32 clients concurrents. Le nombre de threads `pgbench` vaut le minimum entre le nombre de clients et 4.
- Deux stratégies, cinq charges, trois répétitions par couple stratégie-charge, soit 30 essais de 10 secondes. À chaque répétition, le script lance SERIALIZABLE en premier puis la variante avec verrouillage.
- Une tentative par transaction (`--max-tries=1`). Les échecs restent visibles dans les résultats puisque `pgbench` ne les rejoue pas dans ce protocole.

## Reproduction sous PowerShell

Prérequis sur le poste hôte · Docker Desktop et Python 3.11 avec pandas et Matplotlib. Le conteneur de l’atelier doit fournir `psql`, `pgbench`, la base et le rôle indiqués plus haut. Suivre la préparation du [README de l’environnement commun](../environnement/README.md) si l’environnement commun reste à configurer.

Lancer les commandes depuis la racine du dépôt, qui contient `environnement/` et `partie_B_ikram/`. Le script de benchmark recrée `recherche.gardes2` à chaque essai. Utiliser le conteneur d’essai et une copie de travail des scripts pour isoler les nouvelles sorties des données archivées.

```powershell
python -m pip install pandas matplotlib
docker start tp_conc_pg
docker exec tp_conc_pg pgbench --version
docker exec tp_conc_pg psql -U etudiant -d concurrence -c "SHOW server_version"
docker exec tp_conc_pg mkdir -p /tmp/sql
docker cp '.\environnement\sql\.' 'tp_conc_pg:/tmp/sql/'

$reproductionB = Join-Path ([System.IO.Path]::GetTempPath()) ("bda-partie-b-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path "$reproductionB/scripts","$reproductionB/resultats" | Out-Null
Copy-Item -LiteralPath '.\partie_B_ikram\scripts\benchmark.py','.\partie_B_ikram\scripts\analyse.py' -Destination "$reproductionB/scripts"
python "$reproductionB/scripts/benchmark.py"
python "$reproductionB/scripts/analyse.py"
Get-ChildItem -LiteralPath "$reproductionB/resultats"
```

Pour recalculer uniquement les agrégats et les graphiques, exécuter les deux lignes de préparation de `$reproductionB` et copier le script d’analyse, puis lancer les commandes suivantes à la place du benchmark.

```powershell
Copy-Item -LiteralPath '.\partie_B_ikram\resultats\ikram_benchmark.csv' -Destination "$reproductionB/resultats"
python "$reproductionB/scripts/analyse.py"
```

## Indicateurs

- **Débit (TPS)** · nombre de transactions validées divisé par la durée nominale de l’essai (10 s).
- **Taux d’échec (%)** · nombre d’échecs finaux divisé par le nombre total de transactions finalisées (validées ou échouées), multiplié par 100.
- **Latence (ms)** · valeur `latency average` de la sortie `pgbench`. Avec les options utilisées ici, `pgbench` la calcule à partir du temps d’exécution, du nombre de clients et de l’ensemble des transactions finalisées, y compris les échecs.

Le tableau donne la moyenne des trois essais pour chaque couple stratégie-charge. Les graphiques montrent les mêmes moyennes et leurs barres représentent ±1 écart-type échantillonnal. Le [CSV brut](resultats/ikram_benchmark.csv), le [CSV de synthèse](resultats/ikram_synthese.csv) et les [30 sorties pgbench](resultats/) permettent de vérifier les mesures. Le CSV brut conserve les colonnes du [format commun](../FORMAT_CSV.md) et les libellés de configuration produits par le benchmark.

## Résultats

| Clients | TPS SERIALIZABLE | TPS RR + FOR UPDATE | Échecs SERIALIZABLE (%) | Échecs RR + FOR UPDATE (%) | Latence SERIALIZABLE (ms) | Latence RR + FOR UPDATE (ms) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 197,53 | 202,50 | 0,00 | 0,00 | 5,07 | 4,94 |
| 4 | 601,67 | 799,30 | 48,45 | 2,47 | 3,47 | 4,91 |
| 8 | 580,30 | 1 108,73 | 70,68 | 5,48 | 5,27 | 7,53 |
| 16 | 565,37 | 1 892,77 | 78,19 | 11,43 | 7,06 | 7,51 |
| 32 | 686,43 | 2 461,77 | 79,93 | 21,45 | 9,42 | 11,62 |

### Débit

![Débit selon le nombre de clients, deux stratégies et écarts-types](resultats/ikram_debit.png)

### Taux d’échec

![Taux d’échec selon le nombre de clients, deux stratégies et écarts-types](resultats/ikram_echecs.png)

### Latence

![Latence moyenne selon le nombre de clients, deux stratégies et écarts-types](resultats/ikram_latence.png)

## Interprétation scientifique

À un client, les deux stratégies valident environ 200 transactions par seconde et aucun essai ne présente d’échec. À 32 clients, `REPEATABLE READ + FOR UPDATE` atteint **2 461,77 TPS** et **21,45 %** d’échecs. Pour `SERIALIZABLE`, on observe **686,43 TPS** et **79,93 %** d’échecs. Le débit du verrouillage explicite est environ **3,59 fois** celui de SERIALIZABLE dans ce scénario.

Les nombreuses annulations sous SERIALIZABLE contribuent à expliquer son débit de validations plus faible sous charge. Les sorties brutes attribuent les échecs observés à des erreurs de sérialisation. À 32 clients, la latence agrégée par `pgbench` est d’environ 11,6 ms avec verrouillage et 9,4 ms avec SERIALIZABLE. La mesure inclut les échecs et les sorties ne distinguent pas le temps d’attente sur les verrous du temps de traitement.

## Limites

- Charge synthétique sur une table, un seul environnement d’essai et trois répétitions courtes par configuration. Le débit de RR + FOR UPDATE varie fortement entre les essais à 32 clients.
- Les reprises automatiques étaient désactivées. Un système qui rejoue ses transactions peut présenter un profil de débit et de latence différent.
- Les scripts utilisent des lectures différentes (`COUNT(*)` et `SELECT … FOR UPDATE`). L’effet observé concerne les deux stratégies complètes. L’expérience ne permet pas d’isoler le coût propre au niveau d’isolation.
- Les scripts modifient l’état de garde sans vérifier qu’un médecin reste de garde par service. Les mesures ne démontrent pas une équivalence des garanties métier entre les deux stratégies.
- Une erreur `40001` ne permet pas d’isoler à elle seule les faux positifs de SSI.

## Références PostgreSQL

- [PostgreSQL 16 · Niveaux d’isolation](https://www.postgresql.org/docs/16/transaction-iso.html)
- [PostgreSQL 16 · Verrouillage explicite](https://www.postgresql.org/docs/16/explicit-locking.html)
- [PostgreSQL 16 · Gestion des erreurs de sérialisation](https://www.postgresql.org/docs/16/mvcc-serialization-failure-handling.html)
- [PostgreSQL 16 · pgbench](https://www.postgresql.org/docs/16/pgbench.html)
- [Code source de pgbench 16.15 · Calcul de la latence agrégée](https://github.com/postgres/postgres/blob/REL_16_15/src/bin/pgbench/pgbench.c#L6056-L6064)
