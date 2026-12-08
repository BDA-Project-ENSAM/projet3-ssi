#!/usr/bin/env python3
"""Q3 (Meryem) : comparer les stratégies de reprise à partir des CSV de client_ssi.py.

Pour chaque fichier (une stratégie) : débit validé, part de transactions reprises, échecs définitifs,
latence de bout en bout (de la 1re tentative à la fin de la dernière) p50 / p99, temps perdu en
tentatives annulées.

Usage : python3 analyse_reprises.py ../resultats/q3_*.csv
"""
import sys
import pandas as pd

lignes = []
for chemin in sys.argv[1:]:
    df = pd.read_csv(chemin)
    duree = df["fin"].max() - df["debut"].min()
    df["duree_ms"] = (df["fin"] - df["debut"]) * 1000
    tx = df.groupby(["client", "tx"]).agg(debut=("debut", "min"), fin=("fin", "max"),
                                          essais=("essai", "max"),
                                          ok=("issue", lambda s: (s == "commit").any()))
    tx["latence_ms"] = (tx["fin"] - tx["debut"]) * 1000
    perdu = df.loc[df["issue"] != "commit", "duree_ms"].sum() / 1000
    lignes.append({
        "fichier": chemin.split("/")[-1],
        "debit_tx_s": round(tx["ok"].sum() / duree, 1),
        "reprises_%": round(100 * (tx["essais"] > 1).mean(), 1),
        "echecs_definitifs_%": round(100 * (~tx["ok"]).mean(), 2),
        "latence_p50_ms": round(tx["latence_ms"].quantile(0.5), 2),
        "latence_p99_ms": round(tx["latence_ms"].quantile(0.99), 2),
        "temps_perdu_s": round(perdu, 2),
    })
table = pd.DataFrame(lignes)
print(table.to_string(index=False))
table.to_csv("../resultats/q3_synthese.csv", index=False)
print("\n-> ../resultats/q3_synthese.csv")
