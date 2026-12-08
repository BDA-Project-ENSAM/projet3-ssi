# Partie A — Le problème : le write skew existe-t-il, et SERIALIZABLE l'empêche-t-il ? (Youssra)

## Protocole

Scénario « gardes de nuit » du sujet (p. 5) : 2 médecins de garde, règle « au moins un médecin de garde ».
Deux sessions `psql` simultanées sur PostgreSQL 16.15 (Docker, conteneur `tp_conc_pg`), ordre des commandes
imposé : les deux lectures avant les deux mises à jour, puis les deux validations.
Script et ordre exact : [`demo_write_skew.sql`](demo_write_skew.sql).

## Résultats (mesurés le 8 décembre 2026)

| Niveau | 1er COMMIT (Alami) | 2e COMMIT (Bennani) | Médecins de garde à la fin |
|---|---|---|---|
| REPEATABLE READ | réussi | réussi | **0** → anomalie (write skew), sans aucune erreur |
| SERIALIZABLE | réussi | **erreur 40001** : *could not serialize access due to read/write dependencies among transactions* — *Canceled on identification as a pivot, during commit attempt* | **1** → anomalie empêchée |

Captures : [`captures/`](captures/).

## Interprétation

Chaque transaction lit la ligne que l'autre modifie ensuite : deux dépendances lecture → écriture (rw)
qui forment un cycle ([`cycle_write_skew.png`](cycle_write_skew.png)). Aucun ordre série ne donne
« 0 médecin de garde ». Fekete et al. (2005) montrent que cette « structure dangereuse » (deux rw
consécutives) caractérise les anomalies de l'isolation par instantané ; la SSI de PostgreSQL la détecte
et annule la transaction pivot (Ports & Grittner, 2012). L'anomalie est évitée, au prix d'une annulation :
c'est ce coût que mesurent les parties B à E.
