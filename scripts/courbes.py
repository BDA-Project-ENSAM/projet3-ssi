#!/usr/bin/env python3
"""Courbes communes (Meryem) à partir de resultats/pgbench.csv (produit par run_pgbench.sh).

Trace, pour chaque étiquette d'expérience, le débit et le taux d'échec en fonction du nombre de
clients, avec ou sans index, avec la moyenne et l'intervalle de confiance à 95 % sur les répétitions.

Usage : python3 courbes.py [../resultats/pgbench.csv]
"""
import sys
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
from scipy import stats

chemin = sys.argv[1] if len(sys.argv) > 1 else "../resultats/pgbench.csv"
df = pd.read_csv(chemin)
df["essais_total"] = df["tx_ok"] + df["echecs"]
df["echec_%"] = 100 * df["echecs"] / df["essais_total"].clip(lower=1)
df["reprises_%"] = 100 * df["reprises"] / df["essais_total"].clip(lower=1)


def ic95(x):
    x = x.dropna()
    if len(x) < 2:
        return 0.0
    return stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / len(x) ** 0.5


for etiq, d in df.groupby("etiquette"):
    fig, axes = plt.subplots(1, 3, figsize=(14, 4))
    for (idx, g), couleur in zip(d.groupby("index"), ["#C0504D", "#1F3A5F"]):
        agg = g.groupby("clients").agg(
            tps=("tps", "mean"), tps_ic=("tps", ic95),
            ech=("echec_%", "mean"), ech_ic=("echec_%", ic95),
            rep=("reprises_%", "mean"), rep_ic=("reprises_%", ic95))
        lbl = "avec index" if idx == "on" else "sans index"
        axes[0].errorbar(agg.index, agg["tps"], yerr=agg["tps_ic"], marker="o", capsize=3, label=lbl, color=couleur)
        axes[1].errorbar(agg.index, agg["rep"], yerr=agg["rep_ic"], marker="o", capsize=3, label=lbl, color=couleur)
        axes[2].errorbar(agg.index, agg["ech"], yerr=agg["ech_ic"], marker="o", capsize=3, label=lbl, color=couleur)
    for ax, t in zip(axes, ["Débit validé (tx/s)", "Transactions reprises (%)", "Échecs après 10 essais (%)"]):
        ax.set_title(t); ax.set_xlabel("Nombre de clients"); ax.set_xscale("log", base=2)
        ax.set_xticks(sorted(d["clients"].unique())); ax.xaxis.set_major_formatter(matplotlib.ticker.ScalarFormatter())
        ax.grid(alpha=.3); ax.legend()
    fig.suptitle(f"SERIALIZABLE — scénario des gardes ({etiq})")
    fig.tight_layout()
    sortie = f"../resultats/courbe_{etiq}.png"
    fig.savefig(sortie, dpi=150)
    print("->", sortie)

# Tableau récapitulatif (moyennes) pour le rapport
recap = df.groupby(["etiquette", "index", "clients"]).agg(
    tps=("tps", "mean"), reprises_pct=("reprises_%", "mean"), echecs_pct=("echec_%", "mean"),
    latence_ms=("latence_ms", "mean"), n=("rep", "count")).round(1)
recap.to_csv("../resultats/recap_pgbench.csv")
print(recap.to_string())
