#!/usr/bin/env python3
"""Figures de l'article, à partir des données du dépôt."""
import csv
import glob
import math
import os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from scipy import stats

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = os.path.join(R, "article", "figures")
os.makedirs(F, exist_ok=True)
plt.rcParams.update({"font.family": "serif", "font.size": 8, "axes.titlesize": 8, "legend.fontsize": 7,
                     "axes.spines.top": False, "axes.spines.right": False})
BLEU, ORANGE, GRIS = "#1C3D6B", "#C8651B", "#9AA5B8"


def ic(v):
    v = list(v)
    n = len(v)
    m = sum(v) / n
    s = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1))
    return m, stats.t.ppf(0.975, n - 1) * s / math.sqrt(n)


# Figure 2 : partie B, débit et échecs
df = pd.read_csv(os.path.join(R, "partie_B_ikram/resultats/ikram_benchmark.csv"))
df["tps"] = df.commits / df.duree_s
df["ech"] = 100 * df.echecs_finaux / df.transactions_finalisees
fig, ax = plt.subplots(1, 2, figsize=(3.4, 1.75))
for conf, c, nom, mk in (("SERIALIZABLE", ORANGE, "SSI", "o"), ("RR_FOR_UPDATE", BLEU, "RR+FU", "s")):
    xs = sorted(df.clients.unique())
    for k, mes in enumerate(("tps", "ech")):
        mm = [ic(df[(df.configuration == conf) & (df.clients == x)][mes]) for x in xs]
        ax[k].errorbar(xs, [m for m, _ in mm], yerr=[h for _, h in mm], color=c, marker=mk, ms=3, lw=1,
                       capsize=2, label=nom)
for a, t in zip(ax, ("Débit validé (tx/s)", "Échecs (%)")):
    a.set_xscale("log", base=2)
    a.set_xticks([1, 4, 8, 16, 32]); a.set_xticklabels(["1", "4", "8", "16", "32"])
    a.set_xlabel("Clients"); a.set_ylabel(t)
ax[0].legend(frameon=False, loc="upper left")
fig.tight_layout(pad=0.3); fig.savefig(os.path.join(F, "fig_b.pdf")); plt.close(fig)

# Figure 3 : rejeu, part des 40001 sans cycle (50 services)
syn = pd.read_csv(os.path.join(R, "analyse/resultats/E_rejeu_synthese.csv"))
s50 = syn[syn.charge == "50 services"]
fig, ax = plt.subplots(figsize=(3.4, 1.6))
noms = {"aucune": "Sans reprise", "immediate": "Immédiate", "aleatoire": "Aléatoire"}
coul = {"aucune": GRIS, "immediate": BLEU, "aleatoire": ORANGE}
for k, st in enumerate(("aucune", "immediate", "aleatoire")):
    vals = [s50[(s50.calcul == c) & (s50.strategie == st)].iloc[0] for c in ("0ms", "5ms", "20ms")]
    ax.bar([i + (k - 1) * 0.26 for i in range(3)], [v.pct for v in vals], 0.24, yerr=[v.ic for v in vals],
           capsize=2, color=coul[st], label=noms[st], error_kw={"lw": 0.8})
ax.set_xticks(range(3)); ax.set_xticklabels(["0 ms", "5 ms", "20 ms"])
ax.set_xlabel("Temps de calcul dans la transaction"); ax.set_ylabel("Sans conflit (%)"); ax.set_ylim(0, 100)
ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.22))
fig.tight_layout(pad=0.3); fig.savefig(os.path.join(F, "fig_rejeu.pdf")); plt.close(fig)

# Figure 4 : partie F, abandons selon la granularité
hp = pd.read_csv(os.path.join(R, "partie_F_complements/resultats/hypothese_pages.csv"))
lab = {"P0": "P0 référence\n(pages partagées)", "P1": "P1 promotion\nvers la relation",
       "P2": "P2 un service\npar page", "P3": "P3 verrous\nde ligne"}
fig, ax = plt.subplots(figsize=(3.4, 1.55))
cfg = ["P0", "P1", "P2", "P3"]
mm = [ic(hp[hp.config == c].taux_abandon_pct) for c in cfg]
bars = ax.bar(range(4), [m for m, _ in mm], 0.6, yerr=[h for _, h in mm], capsize=2,
              color=[GRIS, ORANGE, BLEU, BLEU], error_kw={"lw": 0.8})
for i, (m, _) in enumerate(mm):
    ax.text(i, m + 2.5, f"{m:.1f} %".replace(".", ","), ha="center", fontsize=7)
ax.set_xticks(range(4)); ax.set_xticklabels([lab[c] for c in cfg], fontsize=6.5)
ax.set_ylabel("Abandons 40001 (%)"); ax.set_ylim(0, 85)
fig.tight_layout(pad=0.3); fig.savefig(os.path.join(F, "fig_f.pdf")); plt.close(fig)

# Figure 5 : partie E, échecs finaux et débit, 0 ms, deux contentions
lignes = []
for dossier, charge in (("q3", "50 services"), ("q3_forte_contention", "1 service")):
    for f in glob.glob(os.path.join(R, f"partie_E_meryem/resultats/{dossier}/brut/*_0ms_*.csv")):
        st = os.path.basename(f).split("_")[0]
        tx = defaultdict(list)
        for r in csv.DictReader(open(f, encoding="utf-8")):
            tx[(r["client"], r["tx"])].append(r["issue"])
        ok = sum(1 for v in tx.values() if "commit" in v)
        lignes.append(dict(charge=charge, st=st, ech=100 * (len(tx) - ok) / len(tx)))
d = pd.DataFrame(lignes)
fig, ax = plt.subplots(figsize=(3.4, 1.55))
for k, st in enumerate(("aucune", "immediate", "aleatoire")):
    vals = [ic(d[(d.charge == ch) & (d.st == st)].ech) for ch in ("50 services", "1 service")]
    ax.bar([i + (k - 1) * 0.26 for i in range(2)], [m for m, _ in vals], 0.24, yerr=[h for _, h in vals],
           capsize=2, color=coul[st], label=noms[st], error_kw={"lw": 0.8})
    for i, (m, _) in enumerate(vals):
        ax.text(i + (k - 1) * 0.26, m + 3, (f"{m:.1f}" if m >= 0.05 else "≈0").replace(".", ","), ha="center", fontsize=6)
ax.set_xticks(range(2)); ax.set_xticklabels(["Contention modérée\n(50 services)", "Contention maximale\n(1 service)"])
ax.set_ylabel("Échecs finaux (%)"); ax.set_ylim(0, 100)
ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.22))
fig.tight_layout(pad=0.3); fig.savefig(os.path.join(F, "fig_e.pdf")); plt.close(fig)
print("figures écrites dans", F)
