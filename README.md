# Projet 3 : le vrai coût de la sérialisabilité (SSI dans PostgreSQL)

ENSAM Meknès, Bases de données avancées. Encadrant : Pr. M. H. Alaoui Harouni.

Youssra Haddouch, Ikram Ech-Charqy, Fatima Zahra Azzi, Douae El Aalama, Meryem Abouchiba.

On mesure ce que coûte le niveau SERIALIZABLE de PostgreSQL 16 : combien de transactions sont annulées
(erreur 40001), combien de ces annulations étaient inutiles, et comment réduire ce coût.

## Contenu

- `environnement/` : tables et scripts SQL communs
- `partie_A_youssra/` : démonstration du write skew
- `partie_B_ikram/` : SERIALIZABLE contre REPEATABLE READ + FOR UPDATE
- `partie_C_fati/` : annulations sans vrai conflit, effet de l'index
- `partie_D_douae/` : plans d'exécution, verrous SIRead, READ ONLY DEFERRABLE
- `partie_E_meryem/` : stratégies de reprise
- `partie_F_complements/` : granularité des verrous (test de l'hypothèse de la partie D)
- `analyse/` : statistiques communes et rejeu des historiques
- `etat_de_l_art/` : fiches de lecture
- `article/` : article (PDF et source LaTeX)
- `presentation/` : rapport et diapositives

## Reproduire

Docker et Python 3 (`pip install -r analyse/requirements.txt`).

```bash
cp .env.example .env
./reproduire.sh env        # PostgreSQL 16.15 + table commune
./reproduire.sh demo       # partie A
./reproduire.sh analyse    # statistiques à partir des données du dépôt
```

Chaque partie a son README avec les commandes de ses mesures. Attention : dans pgbench, `-d` veut dire
debug, le nom de la base se met à la fin de la commande.
