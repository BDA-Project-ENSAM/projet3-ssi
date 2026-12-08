#!/usr/bin/env python3
"""Q1 (Fati) : quelle part des abandons 40001 sont des faux positifs ?

Principe : dans le scénario des gardes, une transaction du service s ne lit et n'écrit QUE des
lignes du service s. Une vraie anomalie (cycle de dépendances rw) n'est donc possible qu'entre
transactions du MÊME service qui se chevauchent dans le temps.

Pour chaque tentative annulée (40001) :
  - aucune autre tentative du même service ne la chevauche  -> FAUX POSITIF CERTAIN
  - au moins une la chevauche                               -> abandon « possiblement nécessaire »
(La 2e catégorie est une borne haute : un chevauchement ne prouve pas qu'il y avait un cycle.)

Usage : python3 analyse_faux_positifs.py ../resultats/q1_index_off.csv [../resultats/q1_index_on.csv ...]
"""
import sys
import pandas as pd


def analyser(chemin):
    df = pd.read_csv(chemin)
    df["debut"] = df["debut"].astype(float)
    df["fin"] = df["fin"].astype(float)
    aborts = df[df["issue"] == "40001"]
    certains = 0
    for svc, groupe in df.groupby("service"):
        g = groupe.sort_values("debut")
        debuts, fins = g["debut"].to_numpy(), g["fin"].to_numpy()
        idx = g.index.to_numpy()
        for i, (row_id, issue) in enumerate(zip(idx, g["issue"])):
            if issue != "40001":
                continue
            d, f = debuts[i], fins[i]
            chevauche = ((debuts < f) & (fins > d))
            chevauche[i] = False
            if not chevauche.any():
                certains += 1
    n = len(aborts)
    res = {
        "fichier": chemin,
        "tentatives": len(df),
        "abandons_40001": n,
        "taux_abandon_%": round(100 * n / max(len(df), 1), 2),
        "faux_positifs_certains": certains,
        "part_faux_positifs_%": round(100 * certains / max(n, 1), 1),
        "possiblement_necessaires": n - certains,
    }
    return res


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    table = pd.DataFrame([analyser(c) for c in sys.argv[1:]])
    print(table.to_string(index=False))
    table.to_csv("../resultats/q1_synthese.csv", index=False)
    print("\n-> ../resultats/q1_synthese.csv")
