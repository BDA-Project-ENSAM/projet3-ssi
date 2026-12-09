# Partie C : les faux positifs (Q1), Fati

Question : quelle part des abandons 40001 (SERIALIZABLE) etait inutile ? Effet de l'index et du nombre de services.

## Contenu
- `scripts/init_table.sql` : schema `recherche` et table `medecins` (1 000 medecins, 10 services)
- `scripts/garde_svc.sql` : transaction avec service tire au hasard parmi `nbserv` (vrais conflits possibles)
- `scripts/garde_priv.sql` : un service par client (aucun vrai conflit : tout abandon 40001 est un faux positif)
- `scripts/installer_scripts.ps1` : copie les scripts dans le conteneur `tp_conc_pg`
- `scripts/mesure_q1.ps1` : 5 configurations x 5 essais, table (et index) recrees avant chaque essai
- `resultats/` : sorties pgbench des series 1, 2 et 3, plan EXPLAIN
- `captures/` : captures d'ecran numerotees par etape
- `Recapitulatif_partie_C_Fati.pdf` : recapitulatif etape par etape

## Reproduire
1. Lancer l'environnement de l'atelier 3 (`docker compose up -d`, conteneur `tp_conc_pg`, base `concurrence`, utilisateur `etudiant`).
2. Creer la table : `Get-Content scripts\init_table.sql | docker exec -i tp_conc_pg psql -U etudiant -d concurrence`
3. Copier les scripts : `cd scripts; .\installer_scripts.ps1`
4. Lancer `.\mesure_q1.ps1` depuis le dossier `scripts`.

Parametres pgbench : 8 clients, 2 threads, 10 s, `--max-tries=1 --failures-detailed`. PostgreSQL 16.15.

## Resultats (moyennes)
| Configuration | Serie 2 (3 essais) abandons | Serie 3 (5 essais, table neuve) abandons |
|---|---|---|
| Sans index, 1 service | 92,5 % | 93,6 % |
| Sans index, 10 services | 92,4 % | 93,4 % |
| Avec index, 10 services | 87,1 % | a produire |
| Avec index, 1 service par client | 89,3 % | a produire |
| Sans index, 1 service par client | 93,2 % | a produire |

## Limites
- Les series 1 et 2 ne concordent pas (avec index, 1 service par client : 78,8 % puis 89,3 %). L'effet de l'index reste a confirmer.
- Le debit varie beaucoup d'un essai a l'autre dans la serie 2.
- La serie 3 ne contient pour l'instant que les configurations sans index.
