#!/usr/bin/env python3
"""Client de charge SERIALIZABLE pour le scénario des gardes (recherche.gardes2).

Chaque fil (client) exécute en boucle la transaction de garde :
    SELECT count(*) ... WHERE service = s AND de_garde ;  UPDATE un médecin du service s
et rejoue la transaction en cas d'erreur 40001 / 40P01 selon une stratégie de reprise.

Il écrit UNE LIGNE PAR TENTATIVE dans un CSV, ce qui sert à :
  - Q1 (Fati)   : analyse_faux_positifs.py  (quel service, quand, quelle issue)
  - Q3 (Meryem) : comparer les stratégies de reprise (temps perdu, latence, échecs)

Exemples :
  python3 client_ssi.py --clients 8 --duree 10 --strategie immediate --out ../resultats/q3_immediate.csv
  python3 client_ssi.py --clients 8 --duree 10 --strategie exponentielle
  python3 client_ssi.py --clients 8 --duree 10 --strategie aucune      # pas de reprise (pour Q1)
  python3 client_ssi.py --clients 8 --duree 10 --strategie reordonnancement
      # après un 40001 : la transaction passe en fin de file, le client exécute d'abord la suivante
      # (un autre service tiré au hasard), puis revient à celle qui a échoué (10 essais au plus)
Connexion : variables PGHOST, PGPORT, PGUSER (etudiant), PGDATABASE (concurrence).
"""
import argparse, csv, os, random, threading, time
import psycopg
from psycopg import errors

SQL_LIRE = "SELECT count(*) FROM recherche.gardes2 WHERE service = %s AND de_garde"
SQL_ECRIRE = "UPDATE recherche.gardes2 SET de_garde = NOT de_garde WHERE id = %s AND service = %s"


def attente(strategie, essai, rng):
    """Délai (en secondes) avant la tentative suivante."""
    if strategie == "immediate":
        return 0.0
    if strategie == "aleatoire":            # attente uniforme entre 0 et 10 ms
        return rng.uniform(0, 0.010)
    if strategie == "exponentielle":        # 1 ms, 2 ms, 4 ms ... plafonné à 100 ms, avec gigue
        return rng.uniform(0, min(0.100, 0.001 * 2 ** essai))
    return 0.0


def tentative(cur, s, ident, args):
    """Une tentative de la transaction de garde ; renvoie (t0, t1, issue)."""
    t0 = time.perf_counter()
    issue = "commit"
    try:
        cur.execute("BEGIN ISOLATION LEVEL SERIALIZABLE")
        cur.execute(SQL_LIRE, (s,))
        cur.fetchone()
        if args.pause_ms:
            time.sleep(args.pause_ms / 1000)   # simule le temps applicatif entre lecture et écriture
        cur.execute(SQL_ECRIRE, (ident, s))
        cur.execute("COMMIT")
    except errors.SerializationFailure:
        issue = "40001"
    except errors.DeadlockDetected:
        issue = "40P01"
    except psycopg.Error as e:
        issue = "autre:" + (e.sqlstate or "?")
    if issue != "commit":
        try:
            cur.execute("ROLLBACK")
        except psycopg.Error:
            pass
    return t0, time.perf_counter(), issue


def travailleur_reordonnancement(num, args, fin, cur, rng):
    """Stratégie « ré-ordonnancement » : après un échec, la transaction est remise en fin de file
    et le client exécute d'abord la transaction suivante (un autre service tiré au hasard),
    puis il revient à celle qui a échoué. Au plus args.max_essais tentatives par transaction.

    File d'attente du client (FIFO) : chaque élément = [tx, service, id_medecin, essais déjà faits].
    Après la fin de la durée, le client ne crée plus de transaction : il termine celles qui sont
    dans sa file (validation ou plafond d'essais), comme les autres stratégies terminent leurs reprises.
    """
    from collections import deque
    local, tx, file = [], 0, deque()

    def nouvelle():
        nonlocal tx
        tx += 1
        s = rng.randint(1, args.nb_services)
        k = rng.randint(0, 999 // args.nb_services)
        return [tx, s, s + k * args.nb_services, 0]

    while file or time.perf_counter() < fin:
        if not file:
            file.append(nouvelle())
        t = file.popleft()
        t[3] += 1
        t0, t1, issue = tentative(cur, t[1], t[2], args)
        local.append([num, t[0], t[3], t[1], t[2], f"{t0:.6f}", f"{t1:.6f}", issue])
        if issue == "commit" or t[3] >= args.max_essais:
            continue                                   # validée, ou abandonnée après le dernier essai
        file.append(t)                                 # remise en fin de file
        if len(file) == 1 and time.perf_counter() < fin:
            file.appendleft(nouvelle())                # d'abord la transaction suivante, puis retour à t
    return local


def travailleur(num, args, fin, lignes, verrou):
    rng = random.Random(1000 + num)
    conninfo = (f"host={os.environ.get('PGHOST', 'localhost')} port={os.environ.get('PGPORT', '5432')} "
                f"user={os.environ.get('PGUSER', 'etudiant')} dbname={os.environ.get('PGDATABASE', 'concurrence')}")
    with psycopg.connect(conninfo, autocommit=True) as conn:
        cur = conn.cursor()
        if args.strategie == "reordonnancement":
            local = travailleur_reordonnancement(num, args, fin, cur, rng)
            with verrou:
                lignes.extend(local)
            return
        local, tx = [], 0
        while time.perf_counter() < fin:
            tx += 1
            s = rng.randint(1, args.nb_services)
            k = rng.randint(0, 999 // args.nb_services)
            ident = s + k * args.nb_services
            max_essais = 1 if args.strategie == "aucune" else args.max_essais
            for essai in range(1, max_essais + 1):
                t0 = time.perf_counter()
                issue = "commit"
                try:
                    cur.execute("BEGIN ISOLATION LEVEL SERIALIZABLE")
                    cur.execute(SQL_LIRE, (s,))
                    cur.fetchone()
                    if args.pause_ms:
                        time.sleep(args.pause_ms / 1000)   # simule le temps applicatif entre lecture et écriture
                    cur.execute(SQL_ECRIRE, (ident, s))
                    cur.execute("COMMIT")
                except errors.SerializationFailure:
                    issue = "40001"
                except errors.DeadlockDetected:
                    issue = "40P01"
                except psycopg.Error as e:
                    issue = "autre:" + (e.sqlstate or "?")
                if issue != "commit":
                    try:
                        cur.execute("ROLLBACK")
                    except psycopg.Error:
                        pass
                t1 = time.perf_counter()
                local.append([num, tx, essai, s, ident, f"{t0:.6f}", f"{t1:.6f}", issue])
                if issue == "commit":
                    break
                time.sleep(attente(args.strategie, essai, rng))
        with verrou:
            lignes.extend(local)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--clients", type=int, default=8)
    p.add_argument("--duree", type=float, default=10, help="secondes")
    p.add_argument("--strategie", default="immediate",
                   choices=["aucune", "immediate", "aleatoire", "exponentielle", "reordonnancement"])
    p.add_argument("--max-essais", type=int, default=10)
    p.add_argument("--nb-services", type=int, default=50)
    p.add_argument("--pause-ms", type=float, default=0, help="pause entre lecture et écriture")
    p.add_argument("--out", default=None)
    args = p.parse_args()
    out = args.out or f"../resultats/client_{args.strategie}_c{args.clients}.csv"
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)

    # Test de connexion avant de lancer les fils : message clair en cas de problème
    try:
        psycopg.connect(f"host={os.environ.get('PGHOST', 'localhost')} port={os.environ.get('PGPORT', '5432')} "
                        f"user={os.environ.get('PGUSER', 'etudiant')} dbname={os.environ.get('PGDATABASE', 'concurrence')}",
                        connect_timeout=5).close()
    except psycopg.Error as e:
        raise SystemExit("Connexion impossible à PostgreSQL. Vérifier PGHOST, PGPORT (docker port tp_conc_pg), "
                         f"PGUSER, PGPASSWORD et que le conteneur tourne.\nDétail : {e}")

    lignes, verrou = [], threading.Lock()
    fin = time.perf_counter() + args.duree
    fils = [threading.Thread(target=travailleur, args=(i, args, fin, lignes, verrou)) for i in range(args.clients)]
    for f in fils: f.start()
    for f in fils: f.join()

    with open(out, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["client", "tx", "essai", "service", "id_medecin", "debut", "fin", "issue"])
        w.writerows(lignes)

    # Résumé rapide
    tentatives = len(lignes)
    commits = sum(1 for l in lignes if l[7] == "commit")
    abandons = tentatives - commits
    logiques = len({(l[0], l[1]) for l in lignes})
    print(f"stratégie={args.strategie} clients={args.clients} durée={args.duree}s")
    print(f"transactions logiques={logiques}  validées={commits}  débit={commits/args.duree:.0f} tx/s")
    print(f"tentatives={tentatives}  abandons={abandons} ({100*abandons/max(tentatives,1):.1f} % des tentatives)")
    print(f"échecs définitifs={logiques - commits}  -> {out}")


if __name__ == "__main__":
    main()
