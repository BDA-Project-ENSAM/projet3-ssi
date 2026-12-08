# Environnement commun (Youssra)

- **Docker** : conteneur `tp_conc_pg` de l'atelier 3, image `postgres:16`, **PostgreSQL 16.15**.
  Le port publié peut varier selon les postes (`docker port tp_conc_pg`) : 5434 sur le poste de Youssra.
- **Base** `concurrence`, utilisateur `etudiant`, schéma `recherche` (ne touche pas aux tables des ateliers).

## Démarrer et créer les tables

```bash
docker start tp_conc_pg
docker cp sql tp_conc_pg:/tmp/sql            # depuis le dossier environnement/
docker exec -i tp_conc_pg psql -U etudiant -d concurrence -v nb_services=50 -f /tmp/sql/01_setup.sql
docker exec -i tp_conc_pg psql -U etudiant -d concurrence -c "SELECT count(*), count(DISTINCT service) FROM recherche.gardes2;"
# attendu : 1000 | 50
```

## Tables

| Table | Rôle |
|---|---|
| `recherche.gardes2(id, medecin, service, de_garde)` | Table commune : 1 000 médecins répartis en N services (50 par défaut). Le médecin `i` est dans le service `((i-1) % N) + 1`. |
| `recherche.gardes(medecin, de_garde)` | Petite table à 2 médecins pour la démonstration du write skew (partie A). |

## Scripts SQL (`sql/`)

| Fichier | Rôle |
|---|---|
| `01_setup.sql` | Crée `gardes2` (paramètre `-v nb_services=N`) |
| `02_index_on.sql` / `03_index_off.sql` | Crée / supprime l'index sur `service` |
| `garde_rw.sql` | Transaction de garde SERIALIZABLE pour pgbench (`-D nbs=50`) |
| `garde_rr_forupdate.sql` | Même transaction en REPEATABLE READ + FOR UPDATE |
| `lecture_ro.sql` / `lecture_ro_nondef.sql` | Lecture globale avec / sans READ ONLY DEFERRABLE |

Exemple pgbench (base à la fin, **pas de `-d`**) :

```bash
docker exec -i tp_conc_pg pgbench -U etudiant -n -c 8 -j 2 -T 10 --max-tries=5 --failures-detailed \
    -D nbs=50 -f /tmp/sql/garde_rw.sql concurrence
```
