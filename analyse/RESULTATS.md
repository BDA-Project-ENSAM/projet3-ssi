# Analyse statistique commune des abandons

Généré par `analyse/analyse_commune.py` à partir des relevés bruts du dépôt. IC à 95 % selon Student ; comparaisons par test t de Welch. Avec 3 à 5 répétitions, les IC sont larges : une absence de différence significative n'est pas une preuve d'équivalence.

## Partie B : SERIALIZABLE face à REPEATABLE READ + FOR UPDATE

3 essais de 10 s par point. Écart TPS = RR+FU − SSI ; écart d'échecs = SSI − RR+FU ; test t de Welch.

| Clients | TPS SSI (± IC95) | TPS RR+FU (± IC95) | Écart TPS [IC95] | p | Échecs SSI % | Échecs RR+FU % | Écart [IC95] | p |
|---|---|---|---|---|---|---|---|---|
| 1 | 197,5 ± 17,6 | 202,5 ± 24,1 | 5,0 [± 20,0] | 0,516 | 0,00 | 0,00 | 0,00 [± 0,00] | n. d. |
| 4 | 601,7 ± 188,4 | 799,3 ± 188,7 | 197,6 [± 172,1] | 0,033 | 48,45 | 2,47 | 45,98 [± 2,07] | < 0,001 |
| 8 | 580,3 ± 841,6 | 1 108,7 ± 1 000,3 | 528,4 [± 853,4] | 0,159 | 70,68 | 5,48 | 65,20 [± 17,86] | 0,004 |
| 16 | 565,4 ± 641,9 | 1 892,8 ± 493,2 | 1 327,4 [± 536,3] | 0,003 | 78,19 | 11,43 | 66,76 [± 9,85] | 0,001 |
| 32 | 686,4 ± 241,9 | 2 461,8 ± 2 146,6 | 1 775,3 [± 2 109,7] | 0,069 | 79,93 | 21,45 | 58,47 [± 1,31] | < 0,001 |

À 32 clients, l'écart de débit vaut 1 775 TPS, mais son IC à 95 % (± 2 110) est large : la dispersion de RR+FU à 32 clients domine. L'écart de taux d'échec (+58,5 points pour SSI) est, lui, très net (p < 0,001).

## Partie C : abandons 40001 sans reprise (8 clients, 10 s, une tentative)

| Série | Configuration | n | Abandons % (± IC95) | TPS (± IC95) |
|---|---|---|---|---|
| 2 (3 essais, table conservée) | sans index, 1 service | 3 | 92,54 ± 0,03 | 381,5 ± 3,2 |
| 2 (3 essais, table conservée) | sans index, 10 services | 3 | 92,35 ± 0,75 | 334,5 ± 118,9 |
| 2 (3 essais, table conservée) | avec index, 10 services | 3 | 87,05 ± 4,76 | 513,3 ± 413,5 |
| 2 (3 essais, table conservée) | avec index, 1 service par client | 3 | 89,28 ± 0,29 | 740,4 ± 53,3 |
| 2 (3 essais, table conservée) | sans index, 1 service par client | 3 | 93,19 ± 0,09 | 457,6 ± 11,8 |
| 3 (5 essais, table recréée) | sans index, 1 service | 5 | 93,57 ± 0,32 | 515,4 ± 30,6 |
| 3 (5 essais, table recréée) | sans index, 10 services | 5 | 93,37 ± 0,05 | 488,5 ± 6,9 |

Effet de l'index, service privé (série 2) : −3,91 points d'abandons [IC95 ± 0,26], p < 0,001 ; débit +283 TPS [± 50], soit ×1,62, p 0,001.

Les valeurs 82,9 % et 62,8 % citées dans une version antérieure ne figurent dans aucun relevé : elles ne sont pas utilisées.

## Partie E : stratégies de reprise (8 clients, 10 s, 3 répétitions)

Comparaison reprise immédiate − attente aléatoire, test t de Welch.

| Charge | Calcul | Mesure | Immédiate | Aléatoire | Écart [IC95] | p |
|---|---|---|---|---|---|---|
| 50 services | 0ms | TPS | 639,30 ± 21,08 | 578,70 ± 158,74 | 60,60 [± 155,02] | 0,241 |
| 50 services | 0ms | Échecs finaux % | 0,01 ± 0,05 | 0,00 ± 0,00 | 0,01 [± 0,05] | 0,423 |
| 50 services | 5ms | TPS | 336,17 ± 73,73 | 337,90 ± 23,75 | -1,73 [± 66,09] | 0,931 |
| 50 services | 5ms | Échecs finaux % | 0,35 ± 1,03 | 0,06 ± 0,19 | 0,29 [± 0,98] | 0,347 |
| 50 services | 20ms | TPS | 154,10 ± 8,66 | 145,27 ± 49,55 | 8,83 [± 47,63] | 0,525 |
| 50 services | 20ms | Échecs finaux % | 0,28 ± 0,26 | 0,55 ± 0,81 | -0,27 [± 0,72] | 0,283 |
| 1 service | 0ms | TPS | 141,90 ± 8,36 | 163,80 ± 5,23 | -21,90 [± 6,87] | 0,002 |
| 1 service | 0ms | Échecs finaux % | 22,68 ± 2,18 | 6,19 ± 1,10 | 16,49 [± 1,82] | < 0,001 |

Remarque : le TPS est recalculé ici sur 10 s à partir des journaux bruts ; il peut différer légèrement du récapitulatif de la partie E, qui divise par la durée mesurée.

## Rejeu des historiques : quelle part des 40001 était nécessaire ?

Chaque tentative annulée est confrontée aux tentatives concurrentes d'un autre client (intervalles horodatés qui se chevauchent). Même service et partenaire validé = conflit réel ; même service mais partenaire annulé = conflit avorté ; aucun partenaire du même service = faux positif. Les horodatages sont pris côté client et élargissent les intervalles : la part de faux positifs ci-dessous est un **minorant**.

| Charge | Calcul | Stratégie | Abandons (3 essais) | Conflit réel | Conflit avorté | Faux positifs | % faux positifs (moy. ± IC95) |
|---|---|---|---|---|---|---|---|
| 50 services | 0ms | aucune | 6152 | 2725 | 196 | 3231 | 52,5 ± 2,3 |
| 50 services | 0ms | immediate | 6378 | 3016 | 117 | 3245 | 50,7 ± 8,7 |
| 50 services | 0ms | aleatoire | 4852 | 2122 | 103 | 2627 | 53,7 ± 16,5 |
| 50 services | 5ms | aucune | 5239 | 1782 | 374 | 3083 | 57,9 ± 18,0 |
| 50 services | 5ms | immediate | 7204 | 1929 | 594 | 4681 | 64,3 ± 12,1 |
| 50 services | 5ms | aleatoire | 5268 | 1545 | 327 | 3396 | 64,3 ± 7,4 |
| 50 services | 20ms | aucune | 3123 | 816 | 328 | 1979 | 62,9 ± 16,2 |
| 50 services | 20ms | immediate | 3635 | 956 | 348 | 2331 | 64,2 ± 7,9 |
| 50 services | 20ms | aleatoire | 3428 | 821 | 410 | 2197 | 63,5 ± 14,2 |
| 1 service | 0ms | aucune | 24644 | 24644 | 0 | 0 | 0,0 ± 0,0 |
| 1 service | 0ms | immediate | 24965 | 24965 | 0 | 0 | 0,0 ± 0,0 |
| 1 service | 0ms | aleatoire | 16117 | 16117 | 0 | 0 | 0,0 ± 0,0 |

Sur les 27 essais à 50 services, **au moins 59,1 %** des 45279 abandons 40001 n'avaient aucune tentative concurrente du même service : ce sont des faux positifs. En contention maximale (1 service), la part est de 0,0 %, comme attendu.

Élargissement des horodatages : 3712 paires de transactions validées d'un même service se chevauchent en apparence (50 services), alors que SSI interdit leur concurrence réelle. Leur chevauchement est court : médiane 1,4 ms, 90e centile 2,8 ms, 99e centile 3,5 ms, pour des transactions d'environ 10 ms. C'est l'ordre de grandeur des allers-retours BEGIN et COMMIT, mesurés côté client.

Sensibilité : en ne comptant comme concurrentes que les tentatives dont le chevauchement dépasse τ :

| τ (ms) | Paires validées « concurrentes » restantes | % faux positifs, 50 services | % faux positifs, 1 service |
|---|---|---|---|
| 0 | 3712 | 59,1 | 0,0 |
| 2 | 1170 | 61,8 | 0,0 |
| 4 | 14 | 68,5 | 0,2 |

## Rejeu par graphe de précédence (`analyse/rejeu_graphe.py`)

Chaque tentative annulée est rejouée « comme si elle avait validé » parmi les transactions validées. L'abandon est nécessaire si un cycle passe par elle dans le graphe de sérialisation (arcs ww, wr, rw). Les intervalles client sont rétrécis de τ/2 à chaque bout pour corriger l'élargissement des horodatages.

| τ (ms) | Historiques validés acycliques | Abandons rejoués | Nécessaires | Faux positifs | % faux positifs |
|---|---|---|---|---|---|
| 0 | 0 / 27 | 45279 | 15712 | 29567 | 65,3 |
| 4 | 19 / 27 | 45279 | 11525 | 33754 | 74,5 |

Avec τ = 0, les intervalles sont trop larges (aucun historique validé n'apparaît acyclique) : la part de faux positifs est un minorant. Avec τ = 4 ms, 19 historiques validés sur 27 redeviennent acycliques, comme SSI le garantit ; l'estimation est alors d'environ trois abandons sur quatre sans nécessité. Estimation retenue : entre 65 % et 75 % des 40001 à 50 services sont des faux positifs.

