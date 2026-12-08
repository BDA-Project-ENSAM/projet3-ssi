
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent.parent / "resultats"

# Charger les mesures
df = pd.read_csv(DOSSIER / "ikram_benchmark.csv")

# Calculer les indicateurs
df["tps"] = df["commits"] / df["duree_s"]

df["taux_echec"] = (
    df["echecs_finaux"] /
    df["transactions_finalisees"] * 100
)

# Moyennes et ecarts-types des trois repetitions
resume = df.groupby(
    ["configuration", "clients"]
).agg(
    tps=("tps", "mean"),
    tps_std=("tps", "std"),
    taux_echec=("taux_echec", "mean"),
    taux_echec_std=("taux_echec", "std"),
    latence_ms=("latence_ms", "mean"),
    latence_std=("latence_ms", "std")
).reset_index()

# Sauvegarder le tableau de synthese
resume.round(3).to_csv(
    DOSSIER / "ikram_synthese.csv",
    index=False
)

print(resume.round(2).to_string(index=False))

# Generer les trois graphiques
graphiques = [
    ("tps", "tps_std", "Debit (TPS)",
     "Comparaison du debit", "ikram_debit.png"),

    ("taux_echec", "taux_echec_std", "Taux d'echec (%)",
     "Comparaison des echecs", "ikram_echecs.png"),

    ("latence_ms", "latence_std", "Latence (ms)",
     "Comparaison de la latence", "ikram_latence.png")
]

for mesure, dispersion, ylabel, titre, fichier in graphiques:

    plt.figure(figsize=(10, 6))

    for methode, groupe in resume.groupby("configuration"):

        plt.errorbar(
            groupe["clients"],
            groupe[mesure],
            yerr=groupe[dispersion],
            marker="o",
            linewidth=2,
            capsize=4,
            label=methode
        )

    plt.title(titre)
    plt.xlabel("Nombre de clients")
    plt.ylabel(ylabel)
    plt.xticks([1, 4, 8, 16, 32])
    plt.grid(alpha=0.3)
    plt.legend()
    plt.tight_layout()

    plt.savefig(DOSSIER / fichier, dpi=300)
    plt.close()

print("Analyse et graphiques termines.")
