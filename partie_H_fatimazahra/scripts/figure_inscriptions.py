#!/usr/bin/env python3
"""Partie H : figure et synthese a partir de resultats/inscriptions.csv.

Usage (depuis scripts/) : python figure_inscriptions.py
Ecrit resultats/inscriptions_synthese.csv et resultats/figure_inscriptions.png
"""
import os
import sys
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ici = os.path.dirname(os.path.abspath(__file__))
res = os.path.join(ici, "..", "resultats")
chemin = sys.argv[1] if len(sys.argv) > 1 else os.path.join(res, "inscriptions.csv")
df = pd.read_csv(chemin)

g = df.groupby(["isolation", "index", "clients"]).agg(
    essais=("rep", "count"),
    examens_depassement=("examens_depassement", "mean"),
    places_en_trop=("places_en_trop", "mean"),
    abandon_pct=("taux_abandon_pct", "mean"),
    abandon_ecart=("taux_abandon_pct", "std"),
    tps=("tps", "mean"),
    tps_ecart=("tps", "std"),
).reset_index().fillna(0)
g.round(2).to_csv(os.path.join(res, "inscriptions_synthese.csv"), index=False)
print(g.round(2).to_string(index=False))

cats = [(c, ix) for c in sorted(g["clients"].unique()) for ix in ("sans_index", "avec_index")]
labels = ["%d clients\n%s" % (c, ix.replace("_", " ")) for c, ix in cats]
couleurs = {"RR": "#D55E00", "SERIALIZABLE": "#0072B2"}
panneaux = [
    ("examens_depassement", None, "Examens au-dessus de leur capacité (sur 20)"),
    ("abandon_pct", "abandon_ecart", "Taux d'abandon (%)"),
    ("tps", "tps_ecart", "Débit (transactions validées / s)"),
]
fig, axes = plt.subplots(1, 3, figsize=(14, 4.2))
larg = 0.38
for ax, (col, err, titre) in zip(axes, panneaux):
    for k, iso in enumerate(("RR", "SERIALIZABLE")):
        vals, errs = [], []
        for c, ix in cats:
            ligne = g[(g.isolation == iso) & (g.clients == c) & (g["index"] == ix)]
            vals.append(float(ligne[col].iloc[0]) if len(ligne) else 0.0)
            errs.append(float(ligne[err].iloc[0]) if (len(ligne) and err) else 0.0)
        xs = [i + (k - 0.5) * larg for i in range(len(cats))]
        ax.bar(xs, vals, larg, yerr=errs if err else None, capsize=3, color=couleurs[iso],
               label="REPEATABLE READ" if iso == "RR" else "SERIALIZABLE")
        if col == "examens_depassement":
            for x, v in zip(xs, vals):
                ax.text(x, v, "%.1f" % v, ha="center", va="bottom", fontsize=8)
    ax.set_xticks(range(len(cats)))
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_title(titre, fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_ylim(bottom=0)
axes[0].legend(fontsize=8, frameon=False)
fig.suptitle("Inscriptions aux examens : REPEATABLE READ contre SERIALIZABLE (moyenne de 5 essais)", fontsize=11)
fig.tight_layout()
sortie = os.path.join(res, "figure_inscriptions.png")
fig.savefig(sortie, dpi=160)
print("->", sortie)
