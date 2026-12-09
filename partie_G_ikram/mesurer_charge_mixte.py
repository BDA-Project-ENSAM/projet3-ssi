"""Mesure les abandons de sérialisation par type de transaction."""

import argparse
from collections import defaultdict
from contextlib import contextmanager
import csv
from datetime import datetime, timezone
import gzip
from pathlib import Path
import random
import re
from statistics import mean, stdev
import subprocess
from tempfile import TemporaryDirectory


PARTIE = Path(__file__).resolve().parent
SQL = PARTIE.parent / "environnement" / "sql"
CLIENTS, FILS, DUREE, SERVICES, REPETITIONS, GRAINE = 16, 4, 10, 50, 5, 2026
POIDS = {0: (1, 0), 25: (3, 1), 50: (1, 1), 75: (1, 3)}
LECTURES = {"DEFERRABLE": "lecture_ro.sql", "NON DEFERRABLE": "lecture_ro_nondef.sql"}
ECRITURE = "garde_rw.sql"
COLONNES = (
    "ordre", "mode_lecture", "part_lectures_cible_pct", "repetition",
    "poids_ecriture", "poids_lecture", "clients", "fils", "duree_s",
    "ecritures_valides", "ecritures_echecs", "ecritures_40001",
    "lectures_valides", "lectures_echecs", "lectures_40001",
    "total_valides", "total_echecs", "total_40001", "total_interblocages",
    "part_lectures_observee_pct", "taux_40001_ecritures_pct", "tps_total",
    "latence_moyenne_ms", "version_postgresql", "debut_utc",
)


def commande(*args, entree=None):
    result = subprocess.run(args, input=entree, capture_output=True, timeout=120)
    if result.returncode:
        raise RuntimeError(result.stderr.decode("utf-8", errors="replace").strip()
                           or result.stdout.decode("utf-8", errors="replace").strip())
    return result.stdout.decode("utf-8")


def dans_docker(conteneur, *args, entree=None):
    return commande("docker", "exec", "-i", "-e", "LC_ALL=C", conteneur, *args,
                    entree=entree)


@contextmanager
def scripts_transaction(conteneur):
    # Isole les fichiers utilisés par la partie G dans le conteneur.
    dossier = dans_docker(conteneur, "mktemp", "-d", "/tmp/bda-charge-mixte.XXXXXX").strip()
    fichiers = [ECRITURE, *LECTURES.values()]
    try:
        with TemporaryDirectory() as temp:
            for nom in fichiers:
                texte = (SQL / nom).read_text(encoding="utf-8")
                if nom == LECTURES["NON DEFERRABLE"]:
                    debut = r"(?im)^BEGIN ISOLATION LEVEL SERIALIZABLE;[ \t]*$"
                    texte, changements = re.subn(
                        debut, "BEGIN ISOLATION LEVEL SERIALIZABLE READ ONLY NOT DEFERRABLE;", texte
                    )
                    explicit = r"(?im)^BEGIN ISOLATION LEVEL SERIALIZABLE READ ONLY NOT DEFERRABLE;"
                    if changements > 1 or not re.search(explicit, texte):
                        raise ValueError(f"Mode de transaction inattendu dans {nom}")
                chemin = Path(temp) / nom
                chemin.write_text(texte, encoding="utf-8", newline="\n")
                commande("docker", "cp", str(chemin), f"{conteneur}:{dossier}/{nom}")
        yield dossier
    finally:
        dans_docker(conteneur, "rm", "-f", *(f"{dossier}/{nom}" for nom in fichiers))
        dans_docker(conteneur, "rmdir", dossier)


def valeur(sortie, motif, type_valeur=int):
    match = re.search(motif, sortie, re.MULTILINE)
    if not match:
        raise ValueError(f"Champ pgbench introuvable : {motif}")
    return type_valeur(match[1])


def compteurs(texte, motif_commits):
    return (
        valeur(texte, motif_commits),
        valeur(texte, r"^ *(?:- )?number of failed transactions: (\d+)"),
        valeur(texte, r"^ *(?:- )?number of serialization failures: (\d+)"),
        valeur(texte, r"^ *(?:- )?number of deadlock failures: (\d+)"),
    )


def lire_pgbench(sortie, journal, nom_lecture):
    total = compteurs(sortie, r"^number of transactions actually processed: (\d+)")
    scripts = 2 if nom_lecture else 1
    par_script = [[0, 0, 0, 0] for _ in range(scripts)]
    for ligne in journal.splitlines():
        _, _, etat, numero, *_ = ligne.split()
        if not 0 <= int(numero) < scripts:
            raise ValueError(f"Numéro de script inconnu dans le journal : {numero}")
        compte = par_script[int(numero)]
        if etat.isdecimal():
            compte[0] += 1
        elif etat in ("serialization", "deadlock"):
            compte[1] += 1
            compte[2 if etat == "serialization" else 3] += 1
        else:
            raise ValueError(f"État inconnu dans le journal pgbench : {etat}")
    ecriture = par_script[0]
    lecture = par_script[1] if nom_lecture else (0, 0, 0, 0)
    if tuple(map(sum, zip(ecriture, lecture))) != total or total[1] != sum(total[2:]):
        raise ValueError(f"Le journal ne concorde pas avec le total pgbench : {par_script} / {total}")
    tps = valeur(sortie, r"^tps = ([\d.]+) \(without initial connection time\)", float)
    latence = valeur(sortie, r"^latency average = ([\d.]+) ms", float)
    return ecriture, lecture, total, tps, latence


def ordre_essais():
    essais = [(mode, part, r) for mode in LECTURES for part in POIDS
              for r in range(1, REPETITIONS + 1)]
    random.Random(GRAINE).shuffle(essais)
    return essais


def lire_csv(chemin):
    with chemin.open(encoding="utf-8", newline="") as fichier:
        lecteur = csv.DictReader(fichier)
        if lecteur.fieldnames != list(COLONNES):
            raise ValueError("Colonnes inattendues dans le CSV.")
        lignes = list(lecteur)
    essais = ordre_essais()
    if len(lignes) > len(essais):
        raise ValueError("Le fichier comporte trop d’essais.")
    for ordre, (ligne, essai) in enumerate(zip(lignes, essais), start=1):
        observe = (ligne["mode_lecture"], int(ligne["part_lectures_cible_pct"]),
                   int(ligne["repetition"]))
        if int(ligne["ordre"]) != ordre or observe != essai:
            raise ValueError(f"Ordre des essais incompatible à la ligne {ordre}.")
    return lignes


def mesurer(args, chemin):
    lignes = lire_csv(chemin) if chemin.exists() else []
    essais = ordre_essais()
    if len(lignes) == len(essais):
        print("Les 40 essais sont déjà présents.", flush=True)
        return

    psql = ("psql", "-X", "-q", "-U", args.utilisateur, "-d", args.base, "-v", "ON_ERROR_STOP=1")
    version = dans_docker(args.conteneur, *psql, "-At", "-c", "SHOW server_version").strip()
    if not re.match(r"^16\.15(?:\s|$)", version):
        raise ValueError(f"Version attendue : PostgreSQL 16.15. Version trouvée : {version}")
    if any(ligne["version_postgresql"] != version for ligne in lignes):
        raise ValueError("Version du serveur différente du début de la série.")
    initialisation = (SQL / "01_setup.sql").read_bytes() + b"\n" + (SQL / "02_index_on.sql").read_bytes()
    if args.journaux:
        args.journaux.mkdir(parents=True, exist_ok=True)

    with scripts_transaction(args.conteneur) as dossier, chemin.open("a", encoding="utf-8", newline="") as fichier:
        csv_sortie = csv.writer(fichier, lineterminator="\n")
        if not lignes and chemin.stat().st_size == 0:
            csv_sortie.writerow(COLONNES)
            fichier.flush()
        for ordre, (mode, part, repetition) in enumerate(essais, start=1):
            if ordre <= len(lignes):
                continue
            poids_ecriture, poids_lecture = POIDS[part]
            nom_lecture = LECTURES[mode] if poids_lecture else None
            dans_docker(args.conteneur, *psql, "-v", f"nb_services={SERVICES}",
                        "-f", "-", entree=initialisation)
            scripts = ["-f", f"{dossier}/{ECRITURE}@{poids_ecriture}"]
            if nom_lecture:
                scripts.extend(("-f", f"{dossier}/{nom_lecture}@{poids_lecture}"))
            debut = datetime.now(timezone.utc).isoformat(timespec="seconds")
            prefixe = f"{dossier}/transactions"
            try:
                sortie = dans_docker(
                    args.conteneur, "pgbench", "-U", args.utilisateur, "-n", "-c", str(CLIENTS),
                    "-j", str(FILS), "-T", str(DUREE), "--max-tries=1", "--failures-detailed",
                    "--report-per-command", "--log", f"--log-prefix={prefixe}",
                    "-D", f"nbs={SERVICES}", *scripts, args.base,
                )
                journal = dans_docker(args.conteneur, "sh", "-c", 'cat "$1".*', "sh", prefixe)
            finally:
                dans_docker(args.conteneur, "sh", "-c", 'rm -f "$1".*', "sh", prefixe)
            if args.journaux:
                (args.journaux / f"essai_{ordre:02}.txt").write_text(sortie, encoding="utf-8")
                with gzip.open(args.journaux / f"transactions_{ordre:02}.log.gz", "wt", encoding="utf-8") as log:
                    log.write(journal)
            ecrit, lu, total, tps, latence = lire_pgbench(sortie, journal, nom_lecture)
            ecritures, lectures = sum(ecrit[:2]), sum(lu[:2])
            taux = 100 * ecrit[2] / ecritures
            csv_sortie.writerow((
                ordre, mode, part, repetition, poids_ecriture, poids_lecture, CLIENTS, FILS, DUREE,
                *ecrit[:3], *lu[:3], *total, f"{100 * lectures / (ecritures + lectures):.6f}",
                f"{taux:.6f}", f"{tps:.6f}", f"{latence:.3f}", version, debut,
            ))
            fichier.flush()
            print(f"[{ordre}/{len(essais)}] {mode:14} {part:2}% rép. {repetition} "
                  f"écritures 40001={taux:5.2f}% ({ecrit[2]}/{ecritures}), "
                  f"lectures 40001={lu[2]}, TPS={tps:.1f}", flush=True)


def synthese(chemin):
    lignes = lire_csv(chemin)
    if len(lignes) != len(ordre_essais()):
        raise ValueError("Les 40 mesures sont requises pour produire la figure.")
    groupes = defaultdict(list)
    for ligne in lignes:
        groupes[ligne["mode_lecture"], int(ligne["part_lectures_cible_pct"])].append(ligne)

    for (mode, part), groupe in groupes.items():
        taux = [float(ligne["taux_40001_ecritures_pct"]) for ligne in groupe]
        moyenne = mean(taux)
        # Quantile 0,975 de Student à quatre degrés de liberté (cinq essais).
        ic = 2.7764451051977987 * stdev(taux) / len(taux)**0.5
        def colonne_moy(colonne):
            return mean(float(ligne[colonne]) for ligne in groupe)
        yield (
            mode, part, moyenne, ic, colonne_moy("tps_total"),
            colonne_moy("latence_moyenne_ms"), colonne_moy("part_lectures_observee_pct"),
            sum(int(ligne["lectures_40001"]) for ligne in groupe),
        )


def figure(chemin, groupes):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8.5, 4.7), layout="constrained")
    for mode, couleur, marqueur, style in (
        ("DEFERRABLE", "#184e77", "o", "-"), ("NON DEFERRABLE", "#ad4824", "s", "--")
    ):
        points = sorted((part, moy, ic) for m, part, moy, ic, *_ in groupes if m == mode)
        x, y, err = zip(*points)
        ax.errorbar(x, y, yerr=err, color=couleur, marker=marqueur, linestyle=style,
                    capsize=4, linewidth=1.8, label=mode)
    ax.set(title="Abandons 40001 des écritures selon la part de lectures",
           xlabel="Part de lectures visée par les poids pgbench (%)",
           ylabel="Écritures abandonnées avec 40001 (%)",
           ylim=(0, 100), xticks=tuple(POIDS))
    ax.grid(axis="y", alpha=.2)
    ax.legend(title="Mode des lectures seules\nMoyenne et IC à 95 % (5 essais)", loc="best", frameon=False)
    fig.savefig(chemin, dpi=220)
    plt.close(fig)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--conteneur", default="tp_conc_pg")
    cli.add_argument("--base", default="concurrence")
    cli.add_argument("--utilisateur", default="etudiant")
    cli.add_argument("--sortie", type=Path, default=PARTIE / "resultats")
    cli.add_argument("--journaux", type=Path, help="dossier facultatif des sorties et journaux pgbench")
    cli.add_argument("--analyse-seule", action="store_true", help="ne lance pas de nouvel essai")
    args = cli.parse_args()
    args.sortie.mkdir(parents=True, exist_ok=True)
    chemin = args.sortie / "charge_mixte.csv"
    if not args.analyse_seule:
        mesurer(args, chemin)
    groupes = list(synthese(chemin))
    figure(args.sortie / "abandons_ecritures.png", groupes)
    print("Mode | lectures visées | 40001 écr. ± IC95 | TPS | latence ms | lectures obs. | 40001 lec.")
    for g in sorted(groupes):
        mode, part, taux, ic, tps, latence, observe, erreurs_lecture = g
        print(f"{mode} | {part}% | {taux:.2f} ± {ic:.2f}% | {tps:.1f} | {latence:.3f} | {observe:.2f}% | {erreurs_lecture}")


if __name__ == "__main__":
    main()
