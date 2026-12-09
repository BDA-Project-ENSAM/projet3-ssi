#!/usr/bin/env python3
"""Partie E (Q3) — graphiques et tableau récapitulatif à partir de ../resultats/q3/q3_commun.csv.

Produit (dans ../resultats/q3/) :
  slide12_strategies.png     les stratégies SANS temps de calcul (0 ms) : débit, échecs finaux, latence
  slide14_temps_calcul.png   effet du temps de calcul (0, 5, 20 ms), une courbe par stratégie
  q3_recap.csv               moyenne, écart-type et IC 95 % par configuration (pour le tableau du rapport)

Barres d'erreur = intervalle de confiance à 95 % (loi de Student) sur les répétitions,
comme courbes.py de l'équipe.

Usage : python graphes_q3.py            (ou  python graphes_q3.py --test  après lancer_q3.py --test)
"""
import os, sys
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

ICI = os.path.dirname(os.path.abspath(__file__))
etiq = sys.argv[sys.argv.index("--etiquette") + 1] if "--etiquette" in sys.argv else ""
dossier = os.path.join(ICI, "..", "resultats",
                       "q3_TEST" if "--test" in sys.argv else ("q3_" + etiq if etiq else "q3"))
df = pd.read_csv(os.path.join(dossier, "q3_commun.csv"))
det = pd.read_csv(os.path.join(dossier, "q3_details.csv"))
df = df.merge(det, on=["configuration", "repetition"])

df["strategie"] = df["configuration"].str.rsplit("_", n=1).str[0]
df["calcul_ms"] = df["configuration"].str.rsplit("_", n=1).str[1].str.replace("ms", "").astype(int)
df["debit_tx_s"] = df["commits"] / df["duree_s"]
df["echecs_pct"] = 100 * df["echecs_finaux"] / (df["commits"] + df["echecs_finaux"])
df["temps_perdu_s"] = df["temps_perdu_tentatives_s"] + df["temps_perdu_attentes_s"]

NOMS = {"aucune": "Sans reprise", "immediate": "Reprise immédiate",
        "aleatoire": "Attente aléatoire (0–10 ms)", "exponentielle": "Attente exponentielle",
        "reordonnancement": "Ré-ordonnancement"}
COULEURS = {"aucune": "#9E9E9E", "immediate": "#C0504D", "aleatoire": "#1F3A5F", "exponentielle": "#E69F00",
            "reordonnancement": "#2A9D8F"}
ORDRE = [s for s in NOMS if s in df["strategie"].unique()]
MESURES = {"debit_tx_s": "Débit validé (tx/s)", "echecs_pct": "Échecs finaux (%)",
           "latence_ms": "Latence moyenne (ms)", "latence_p99_ms": "Latence p99 (ms)",
           "reprises": "Reprises", "temps_perdu_s": "Temps perdu (s)"}


def ic95(x):
    x = x.dropna()
    return 0.0 if len(x) < 2 else stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / len(x) ** 0.5


n_rep = int(df.groupby("configuration")["repetition"].count().min())
n_cli = int(df["clients"].iloc[0])
MESURES["temps_perdu_s"] = f"Temps perdu cumulé sur les {n_cli} clients (s)"
conditions = (f"{int(df['clients'].iloc[0])} clients, ≈{df['duree_s'].median():.0f} s, "
              f"{n_rep} répétition(s), barres = IC 95 %")

# ---------- Tableau récapitulatif ----------
lignes = []
for (s, c), g in df.groupby(["strategie", "calcul_ms"]):
    l = {"strategie": NOMS[s], "calcul_ms": c, "n": len(g)}
    for m in MESURES:
        l[f"{m}_moy"] = round(g[m].mean(), 2)
        l[f"{m}_ecart"] = round(g[m].std(ddof=1), 2) if len(g) > 1 else 0
        l[f"{m}_ic95"] = round(ic95(g[m]), 2)
    lignes.append(l)
recap = pd.DataFrame(lignes).sort_values(["calcul_ms", "strategie"])
recap.to_csv(os.path.join(dossier, "q3_recap.csv"), index=False)
print(recap[["strategie", "calcul_ms", "n", "debit_tx_s_moy", "debit_tx_s_ic95",
             "echecs_pct_moy", "latence_ms_moy", "temps_perdu_s_moy"]].to_string(index=False))

# ---------- Slide 12 : stratégies à 0 ms ----------
d0 = df[df["calcul_ms"] == df["calcul_ms"].min()]
fig, axes = plt.subplots(1, 3, figsize=(13, 4))
for ax, m in zip(axes, ["debit_tx_s", "echecs_pct", "latence_ms"]):
    moy = [d0.loc[d0["strategie"] == s, m].mean() for s in ORDRE]
    err = [ic95(d0.loc[d0["strategie"] == s, m]) for s in ORDRE]
    barres = ax.bar([NOMS[s].replace(" (", "\n(") for s in ORDRE], moy, yerr=err, capsize=4,
                    color=[COULEURS[s] for s in ORDRE])
    ax.bar_label(barres, fmt="%.1f", padding=3, fontsize=8)
    ax.set_title(MESURES[m]); ax.grid(axis="y", alpha=.3); ax.tick_params(axis="x", labelsize=8)
    ax.margins(y=0.15)
titre = "Stratégies de reprise après une erreur 40001"
if "aucune" in ORDRE:
    pertes = d0.loc[d0["strategie"] == "aucune", "echecs_pct"].mean()
    titre += f" — « Sans reprise » a le meilleur débit mais perd {pertes:.1f} % des transactions"
fig.suptitle(f"{titre}\n(sans temps de calcul ; {conditions})", fontsize=11)
fig.tight_layout()
f12 = os.path.join(dossier, "slide12_strategies.png")
fig.savefig(f12, dpi=200); print("->", f12)

# ---------- Slide 14 : effet du temps de calcul ----------
if df["calcul_ms"].nunique() < 2:
    print("Un seul temps de calcul : pas de graphique « slide 14 » pour cette série.")
    sys.exit(0)
fig, axes = plt.subplots(1, 3, figsize=(13, 4))
for ax, m in zip(axes, ["debit_tx_s", "echecs_pct", "temps_perdu_s"]):
    for s in ORDRE:
        g = df[df["strategie"] == s].groupby("calcul_ms")[m]
        ax.errorbar(g.mean().index, g.mean(), yerr=g.apply(ic95), marker="o", capsize=3,
                    label=NOMS[s], color=COULEURS[s])
    ax.set_title(MESURES[m]); ax.set_xlabel("Temps de calcul dans la transaction (ms)")
    ax.set_xticks(sorted(df["calcul_ms"].unique())); ax.grid(alpha=.3)
axes[0].legend(fontsize=8)
fig.suptitle(f"Effet d'un temps de calcul entre la lecture et l'écriture\n({conditions})", fontsize=11)
fig.tight_layout()
f14 = os.path.join(dossier, "slide14_temps_calcul.png")
fig.savefig(f14, dpi=200); print("->", f14)
