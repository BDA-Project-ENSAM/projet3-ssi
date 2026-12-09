#!/usr/bin/env python3
"""Rejeu d'historiques : graphe de sérialisation (arcs ww, wr, rw) et recherche de cycles.
Un abandon est nécessaire si, rejoué comme validé, il ferme un cycle avec des transactions validées.
Usage : python analyse/rejeu_graphe.py --demo | --meryem [--tau 4]
"""
from __future__ import annotations

import argparse
import csv
import glob
import os
from collections import defaultdict
from dataclasses import dataclass, field

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@dataclass
class Tx:
    nom: str
    debut: float
    fin: float
    issue: str
    lit: frozenset
    ecrit: frozenset
    succ: set = field(default_factory=set)


def aretes(ti: Tx, tj: Tx):
    """Arêtes de Ti vers Tj (types ww, wr, rw) entre deux transactions supposées validées."""
    types = []
    avant = ti.fin <= tj.debut          # Ti a validé avant l'instantané de Tj
    if avant and ti.ecrit & tj.ecrit:
        types.append("ww")
    if avant and ti.ecrit & tj.lit:
        types.append("wr")
    if not (tj.fin <= ti.debut) and not avant and ti.lit & tj.ecrit:
        types.append("rw")              # concurrentes : Ti n'a pas vu l'écriture de Tj
    return types


def construire(txs, groupe=None):
    """groupe(t) : clé de partition facultative (ex. le service) ; seules les transactions d'un même
    groupe peuvent partager un objet. Par défaut, partition par objet."""
    index = defaultdict(list)
    for t in txs:
        if groupe:
            index[groupe(t)].append(t)
        else:
            for x in t.lit | t.ecrit:
                index[x].append(t)
    for t in txs:
        t.succ = set()
    vus = set()
    for lst in index.values():
        for a in lst:
            for b in lst:
                if a is b or (a.nom, b.nom) in vus:
                    continue
                vus.add((a.nom, b.nom))
                if aretes(a, b):
                    a.succ.add(b.nom)
    return {t.nom: t for t in txs}


def cycle_depuis(graphe, depart):
    """Renvoie un cycle passant par `depart`, ou None."""
    pile, parent = [depart], {depart: None}
    while pile:
        n = pile.pop()
        for s in graphe[n].succ:
            if s == depart:
                chemin, c = [], n
                while c is not None:
                    chemin.append(c)
                    c = parent[c]
                return list(reversed(chemin)) + [depart]
            if s not in parent:
                parent[s] = n
                pile.append(s)
    return None


def a_un_cycle(graphe):
    couleur = {n: 0 for n in graphe}
    for depart in graphe:
        if couleur[depart]:
            continue
        pile = [(depart, iter(graphe[depart].succ))]
        couleur[depart] = 1
        while pile:
            n, it = pile[-1]
            s = next(it, None)
            if s is None:
                couleur[n] = 2
                pile.pop()
            elif couleur[s] == 1:
                return True
            elif couleur[s] == 0:
                couleur[s] = 1
                pile.append((s, iter(graphe[s].succ)))
    return False


def demo():
    gardes = frozenset({"Alami", "Bennani"})
    rr = [Tx("T1", 0, 4, "commit", gardes, frozenset({"Alami"})),
          Tx("T2", 1, 5, "commit", gardes, frozenset({"Bennani"}))]
    g = construire(rr)
    print("REPEATABLE READ, deux COMMIT :")
    for t in rr:
        for s in sorted(t.succ):
            print(f"  {t.nom} -> {s} : {', '.join(aretes(t, g[s]))}")
    print("  cycle :", " -> ".join(cycle_depuis(g, "T1") or []) or "aucun", "=> historique NON sérialisable")
    ssi = [Tx("T1", 0, 4, "commit", gardes, frozenset({"Alami"})),
           Tx("T2", 1, 5, "40001", gardes, frozenset({"Bennani"}))]
    valides = [t for t in ssi if t.issue == "commit"]
    print("SERIALIZABLE, T2 annulée :")
    print("  graphe des validées acyclique :", not a_un_cycle(construire(valides)))
    g2 = construire(valides + [ssi[1]])
    c = cycle_depuis(g2, "T2")
    print("  rejeu avec T2 validée : cycle", " -> ".join(c) if c else "aucun", "=> abandon", "nécessaire" if c else "faux positif")


def meryem(tau_ms: float, silencieux: bool = False):
    """Rejeu des journaux de la partie E. Les intervalles client sont rétrécis de tau/2 à chaque bout."""
    services = 50
    lecture = {s: frozenset(range(s, 1001, services)) for s in range(1, services + 1)}
    total = defaultdict(int)
    for f in sorted(glob.glob(os.path.join(RACINE, "partie_E_meryem/resultats/q3/brut/*.csv"))):
        rows = list(csv.DictReader(open(f, encoding="utf-8")))
        txs = []
        for k, r in enumerate(rows):
            if r["issue"] not in ("commit", "40001"):
                continue
            d = float(r["debut"]) * 1000 + tau_ms / 2
            e = float(r["fin"]) * 1000 - tau_ms / 2
            s = int(r["service"])
            t = Tx(f"{os.path.basename(f)}#{k}", d, max(d, e), r["issue"], lecture[s], frozenset({int(r["id_medecin"])}))
            t.service = s
            txs.append(t)
        valides = [t for t in txs if t.issue == "commit"]
        g = construire(valides, groupe=lambda t: t.service)
        total["historiques"] += 1
        total["historiques_acycliques"] += int(not a_un_cycle(g))
        # rejeu « comme si validée » de chaque abandon, contre les seules validées qui partagent un objet
        par_service = defaultdict(list)
        for t in valides:
            par_service[t.service].append(t)
        for a in (t for t in txs if t.issue == "40001"):
            # seules les validées du même service, et proches dans le temps, peuvent former un cycle avec a
            sous = [v for v in par_service[a.service] if v.fin > a.debut - 200 and v.debut < a.fin + 200] + [a]
            gg = construire([Tx(t.nom, t.debut, t.fin, t.issue, t.lit, t.ecrit) for t in sous])
            total["abandons"] += 1
            total["necessaires" if cycle_depuis(gg, a.nom) else "faux_positifs"] += 1
    if silencieux:
        return dict(total)
    print(f"tau = {tau_ms} ms (intervalles client rétrécis de {tau_ms/2} ms à chaque bout)")
    print(f"  historiques validés acycliques : {total['historiques_acycliques']} / {total['historiques']}")
    print(f"  abandons rejoués : {total['abandons']}")
    print(f"  nécessaires (cycle avec une validée) : {total['necessaires']}")
    print(f"  faux positifs (aucun cycle)          : {total['faux_positifs']} "
          f"({100 * total['faux_positifs'] / total['abandons']:.1f} %)")
    return dict(total)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--meryem", action="store_true")
    ap.add_argument("--tau", type=float, default=0.0)
    a = ap.parse_args()
    if a.demo or not a.meryem:
        demo()
    if a.meryem:
        meryem(a.tau)
