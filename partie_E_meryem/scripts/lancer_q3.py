#!/usr/bin/env python3
"""Partie E (Q3) — lance TOUTES les mesures des stratégies de reprise, puis écrit le CSV commun.

Ce script réutilise le client de l'équipe (client_ssi.py) et ne le modifie pas.
À placer dans projet_ssi/scripts/ et à lancer depuis ce dossier.

Protocole (valeurs par défaut) :
  - table recherche.gardes2 (1 000 médecins, 50 services), AVEC index sur service
  - 8 clients, 10 s par exécution, 10 essais maximum par transaction
  - stratégies : aucune, immediate, aleatoire   (+ exponentielle avec --exponentielle ;
    + reordonnancement avec --strategies aucune,immediate,aleatoire,reordonnancement)
  - temps de calcul entre lecture et écriture : 0, 5, 20 ms
  - 3 répétitions, ordre des exécutions mélangé (graine fixe, notée dans le journal)
  - avant CHAQUE exécution : tous les médecins remis de garde + VACUUM ANALYZE (même état de départ)

Sorties (dans ../resultats/q3/) :
  brut/<config>_r<rep>.csv   une ligne par tentative (sortie de client_ssi.py) = preuves brutes
  q3_commun.csv              FORMAT COMMUN de l'équipe, une ligne par exécution
  q3_details.csv             mesures en plus : latences p50/p99, temps perdu, % de tentatives annulées
  journal.txt                paramètres, ordre des exécutions, version de PostgreSQL

Connexion : variables d'environnement PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE
(sous Windows cmd :  set PGPORT=5434  etc.)

Exemples :
  python lancer_q3.py                    # toutes les mesures (environ 8 min)
  python lancer_q3.py --test             # essai rapide : 1 répétition de 2 s (ne pas mettre dans le rapport)
  python lancer_q3.py --exponentielle    # ajoute la stratégie exponentielle (environ 11 min)
  python lancer_q3.py --reprendre        # reprend après une interruption (saute les exécutions déjà faites)
  python lancer_q3.py --etiquette forte_contention --calculs 0   # série à part, dans resultats/q3_forte_contention/
"""
import argparse, csv, datetime, os, platform, random, subprocess, sys, time
import pandas as pd
import psycopg

ICI = os.path.dirname(os.path.abspath(__file__))
# client_ssi.py de l'équipe : à côté de ce script, sinon dans scripts/ à la racine du dépôt
# (dépôt : partie_E_meryem/scripts/lancer_q3.py  ->  ../../scripts/client_ssi.py)
_CANDIDATS = [os.path.join(ICI, "client_ssi.py"),
              os.path.join(ICI, "..", "..", "scripts", "client_ssi.py")]
CLIENT = next((c for c in _CANDIDATS if os.path.exists(c)), _CANDIDATS[0])


def conninfo():
    e = os.environ
    return (f"host={e.get('PGHOST', 'localhost')} port={e.get('PGPORT', '5432')} "
            f"user={e.get('PGUSER', 'etudiant')} dbname={e.get('PGDATABASE', 'concurrence')}")


def sql(commande, autocommit=True):
    with psycopg.connect(conninfo(), autocommit=autocommit) as c:
        cur = c.execute(commande)
        return cur.fetchall() if cur.description else None


def preparer_base(index):
    n = sql("SELECT count(*), count(DISTINCT service) FROM recherche.gardes2")[0]
    if n[0] != 1000:
        raise SystemExit(f"La table recherche.gardes2 a {n[0]} lignes au lieu de 1000 : relancer 01_setup.sql.")
    if index:
        sql("CREATE INDEX IF NOT EXISTS gardes2_service_idx ON recherche.gardes2(service)")
    else:
        sql("DROP INDEX IF EXISTS recherche.gardes2_service_idx")
    sql("ANALYZE recherche.gardes2")
    plan = "\n".join(r[0] for r in sql(
        "EXPLAIN SELECT count(*) FROM recherche.gardes2 WHERE service = 7 AND de_garde"))
    version = sql("SHOW server_version")[0][0]
    return n, plan, version


def remise_a_zero():
    sql("UPDATE recherche.gardes2 SET de_garde = true")
    sql("VACUUM ANALYZE recherche.gardes2")


def resumer(chemin, experience, configuration, rep, clients):
    """Transforme le CSV « une ligne par tentative » en une ligne du format commun + une ligne de détails."""
    df = pd.read_csv(chemin)
    duree = df["fin"].max() - df["debut"].min()
    # Attente = temps où le client ne fait RIEN entre une tentative annulée (qui sera rejouée)
    # et sa tentative suivante, quelle qu'elle soit. Pour immédiate et aléatoire, la tentative suivante
    # est la reprise ; pour le ré-ordonnancement, c'est une autre transaction : le temps passé à
    # l'exécuter est du travail utile, pas une attente.
    df = df.sort_values(["client", "debut"])
    rejouee = df.groupby(["client", "tx"])["essai"].transform("max") > df["essai"]
    ecart = df.groupby("client")["debut"].shift(-1) - df["fin"]
    df["attente_s"] = ecart.where((df["issue"] != "commit") & rejouee, 0.0)
    tx = df.groupby(["client", "tx"]).agg(debut=("debut", "min"), fin=("fin", "max"),
                                          essais=("essai", "max"),
                                          ok=("issue", lambda s: (s == "commit").any()))
    tx["latence_ms"] = (tx["fin"] - tx["debut"]) * 1000
    finalisees = len(tx)
    commits = int(tx["ok"].sum())
    annulees = df["issue"] != "commit"
    commun = {
        "experience": experience,
        "configuration": configuration,
        "repetition": rep,
        "clients": clients,
        "duree_s": round(duree, 3),
        "transactions_finalisees": finalisees,
        "commits": commits,
        "echecs_finaux": finalisees - commits,
        "erreurs_40001": int((df["issue"] == "40001").sum()),
        "reprises": int(len(df) - finalisees),
        "latence_ms": round(tx["latence_ms"].mean(), 3),
    }
    details = {
        "configuration": configuration,
        "repetition": rep,
        "tentatives": len(df),
        "tentatives_annulees_pct": round(100 * annulees.mean(), 2),
        "autres_erreurs": int((~df["issue"].isin(["commit", "40001"])).sum()),
        "latence_p50_ms": round(tx["latence_ms"].quantile(0.50), 3),
        "latence_p99_ms": round(tx["latence_ms"].quantile(0.99), 3),
        "temps_perdu_tentatives_s": round(((df["fin"] - df["debut"])[annulees]).sum(), 3),
        "temps_perdu_attentes_s": round(df["attente_s"].fillna(0).clip(lower=0).sum(), 3),
    }
    return commun, details


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--clients", type=int, default=8)
    p.add_argument("--duree", type=float, default=10)
    p.add_argument("--reps", type=int, default=3)
    p.add_argument("--max-essais", type=int, default=10)
    p.add_argument("--calculs", default="0,5,20", help="temps de calcul en ms, séparés par des virgules")
    p.add_argument("--exponentielle", action="store_true", help="ajoute la stratégie exponentielle")
    p.add_argument("--sans-index", action="store_true", help="mesurer SANS index (déconseillé pour Q3)")
    p.add_argument("--graine", type=int, default=2026)
    p.add_argument("--reprendre", action="store_true", help="sauter les exécutions déjà enregistrées")
    p.add_argument("--test", action="store_true", help="essai rapide : 1 répétition de 2 s, dossier séparé")
    p.add_argument("--strategies", default="aucune,immediate,aleatoire",
                   help="stratégies séparées par des virgules")
    p.add_argument("--etiquette", default="",
                   help="nom d'une série à part : résultats dans ../resultats/q3_<etiquette>/ (n'écrase pas q3/)")
    a = p.parse_args()
    if a.test:
        a.reps, a.duree = 1, 2

    strategies = a.strategies.split(",") + (["exponentielle"] if a.exponentielle else [])
    calculs = [int(x) for x in a.calculs.split(",")]
    nom = "q3_TEST" if a.test else ("q3_" + a.etiquette if a.etiquette else "q3")
    dossier = os.path.join(ICI, "..", "resultats", nom)
    brut = os.path.join(dossier, "brut")
    os.makedirs(brut, exist_ok=True)

    if not os.path.exists(CLIENT):
        raise SystemExit("client_ssi.py introuvable : le mettre à côté de ce script "
                         "ou dans scripts/ à la racine du dépôt.")
    try:
        n, plan, version = preparer_base(index=not a.sans_index)
    except psycopg.Error as e:
        raise SystemExit("Connexion impossible : vérifier PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE "
                         f"et que le conteneur tourne (docker ps).\nDétail : {e}")

    executions = [(s, c, r) for s in strategies for c in calculs for r in range(1, a.reps + 1)]
    random.Random(a.graine).shuffle(executions)          # ordre mélangé, mais reproductible

    journal = open(os.path.join(dossier, "journal.txt"), "a", encoding="utf-8")
    def log(msg):
        print(msg); journal.write(msg + "\n"); journal.flush()

    log(f"\n=== Partie E (Q3) — {datetime.datetime.now():%Y-%m-%d %H:%M:%S} ===")
    log(f"PostgreSQL {version} | machine {platform.node()} ({platform.system()}) | Python {platform.python_version()}")
    log(f"Série : {nom}")
    log(f"Table : {n[0]} médecins, {n[1]} services | index sur service : {'non' if a.sans_index else 'oui'}")
    log("Plan de la lecture :\n  " + plan.replace("\n", "\n  "))
    log(f"Paramètres : {a.clients} clients, {a.duree} s, {a.reps} répétition(s), {a.max_essais} essais max, "
        f"stratégies {strategies}, calculs {calculs} ms, graine {a.graine}")
    log(f"{len(executions)} exécutions, durée estimée ≈ {len(executions) * (a.duree + 4) / 60:.0f} min")
    log("Ordre : " + ", ".join(f"{s}_{c}ms_r{r}" for s, c, r in executions))

    for i, (s, c, r) in enumerate(executions, 1):
        config = f"{s}_{c}ms"
        sortie = os.path.join(brut, f"{config}_r{r}.csv")
        if a.reprendre and os.path.exists(sortie):
            log(f"[{i}/{len(executions)}] {config} rép. {r} : déjà fait, sauté")
            continue
        remise_a_zero()
        cmd = [sys.executable, CLIENT, "--clients", str(a.clients), "--duree", str(a.duree),
               "--strategie", s, "--max-essais", str(a.max_essais), "--nb-services", str(n[1]),
               "--pause-ms", str(c), "--out", sortie]
        log(f"[{i}/{len(executions)}] {config} rép. {r} ...")
        res = subprocess.run(cmd, cwd=os.path.dirname(CLIENT), capture_output=True, text=True)
        if res.returncode != 0:
            log(res.stdout + res.stderr)
            raise SystemExit("Le client a échoué : mesure arrêtée (relancer avec --reprendre).")
        for ligne in res.stdout.strip().splitlines():
            log("    " + ligne)
        time.sleep(1)

    # Reconstruire les deux CSV à partir de TOUS les fichiers bruts présents
    communs, details = [], []
    for s in strategies:
        for c in calculs:
            for r in range(1, a.reps + 1):
                f = os.path.join(brut, f"{s}_{c}ms_r{r}.csv")
                if os.path.exists(f):
                    x, y = resumer(f, "E_reprises", f"{s}_{c}ms", r, a.clients)
                    communs.append(x); details.append(y)
    colonnes = ["experience", "configuration", "repetition", "clients", "duree_s", "transactions_finalisees",
                "commits", "echecs_finaux", "erreurs_40001", "reprises", "latence_ms"]
    pd.DataFrame(communs, columns=colonnes).to_csv(os.path.join(dossier, "q3_commun.csv"), index=False)
    pd.DataFrame(details).to_csv(os.path.join(dossier, "q3_details.csv"), index=False)
    log(f"Terminé : {len(communs)} exécutions -> {os.path.join(dossier, 'q3_commun.csv')}")
    log("Étape suivante : python graphes_q3.py" + (" --test" if a.test else "")
        + (f" --etiquette {a.etiquette}" if a.etiquette and not a.test else ""))


if __name__ == "__main__":
    main()
