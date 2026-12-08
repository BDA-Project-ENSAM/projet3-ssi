# Le vrai coût de la sérialisabilité — Projet 3 (SSI dans PostgreSQL)

ENSAM Meknès — Bases de données avancées — Encadrant : Pr. M. H. Alaoui Harouni
Équipe : Youssra (A), Ikram (B), Fati (C), Douae (D), Meryem (E)

**Question :** combien coûte vraiment le niveau SERIALIZABLE de PostgreSQL (SSI), quelle part de ses
annulations (erreur 40001) est inutile, et comment réduire ce coût ?

## Organisation du dépôt

| Dossier | Contenu | Responsable |
|---|---|---|
| `environnement/` | Mise en place commune : Docker, tables, scripts SQL de charge | Youssra |
| `scripts/` | Outils communs : client Python, lancement pgbench, analyses, courbes | équipe |
| `FORMAT_CSV.md` | Format commun des résultats | équipe |
| [`partie_A_youssra/`](partie_A_youssra/README.md) | Le problème : démonstration du write skew (REPEATABLE READ vs SERIALIZABLE) | Youssra |
| [`partie_B_ikram/`](partie_B_ikram/README.md) | SERIALIZABLE ou REPEATABLE READ + FOR UPDATE, de 1 à 32 clients | Ikram |
| `partie_C_fati/` | Les faux positifs : part des 40001 inutiles, effet de l'index | Fati |
| `partie_D_douae/` | Pourquoi l'index aide : EXPLAIN, SIReadLock, READ ONLY DEFERRABLE | Douae |
| `partie_E_meryem/` | Stratégies de reprise après un 40001, effet du temps de calcul | Meryem |
| `presentation/` | Diapositives et rapport final | Ikram |

Chaque dossier de partie contient : ses scripts, ses **données brutes** (CSV), ses figures et un `README.md`
qui dit comment reproduire ses résultats.

## Reproduire

Environnement : Docker Desktop, conteneur `tp_conc_pg` de l'atelier 3 (PostgreSQL 16.15), Python 3 avec
`pip install "psycopg[binary]" pandas matplotlib scipy`. Détails : [`environnement/README.md`](environnement/README.md).

```bash
docker start tp_conc_pg
docker cp environnement/sql tp_conc_pg:/tmp/sql
docker exec -i tp_conc_pg psql -U etudiant -d concurrence -v nb_services=50 -f /tmp/sql/01_setup.sql
```

Puis suivre le `README.md` de chaque partie.

> ⚠️ Dans **pgbench**, `-d` signifie *debug*, pas « base de données » : écrire le nom de la base **à la fin**
> de la commande (`pgbench -U etudiant ... concurrence`).

## Références

- A. Fekete et al. *Making Snapshot Isolation Serializable.* ACM TODS 30(2), 2005.
- M. Cahill, U. Röhm, A. Fekete. *Serializable Isolation for Snapshot Databases.* SIGMOD 2008.
- D. Ports, K. Grittner. *Serializable Snapshot Isolation in PostgreSQL.* PVLDB 5(12), 2012.
- Documentation PostgreSQL 16, chapitre 13 « Concurrency Control ».
