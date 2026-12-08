
import subprocess
import csv
import re
from pathlib import Path

CLIENTS = [1, 4, 8, 16, 32]
REPETITIONS = 3
DUREE = 10

METHODES = {
    "SERIALIZABLE": "garde_rw.sql",
    "RR_FOR_UPDATE": "garde_rr_forupdate.sql"
}

resultats = Path(__file__).resolve().parent.parent / "resultats"
resultats.mkdir(exist_ok=True)

def executer(*args):
    return subprocess.check_output(
        ["docker", "exec", "-i", "tp_conc_pg", *args],
        stderr=subprocess.STDOUT,
        text=True
    )

def extraire(texte, expression):
    resultat = re.search(expression, texte)
    if not resultat:
        raise ValueError("Mesure introuvable : " + expression)
    return resultat.group(1)

colonnes = [
    "experience", "configuration", "repetition",
    "clients", "duree_s", "transactions_finalisees",
    "commits", "echecs_finaux", "erreurs_40001",
    "reprises", "latence_ms"
]

with open(resultats / "ikram_benchmark.csv", "w",
          newline="", encoding="utf-8") as fichier:

    writer = csv.writer(fichier)
    writer.writerow(colonnes)

    for c in CLIENTS:
        for r in range(1, REPETITIONS + 1):
            for methode, script in METHODES.items():

                print(f"Test : {methode}, {c} clients, repetition {r}")

                # Reinitialiser uniquement la table du projet
                executer(
                    "psql", "-U", "etudiant", "-d", "concurrence",
                    "-v", "ON_ERROR_STOP=1",
                    "-v", "nb_services=50",
                    "-f", "/tmp/sql/01_setup.sql"
                )

                # Activer le meme index
                executer(
                    "psql", "-U", "etudiant", "-d", "concurrence",
                    "-v", "ON_ERROR_STOP=1",
                    "-f", "/tmp/sql/02_index_on.sql"
                )

                # Lancer le benchmark
                sortie = executer(
                    "pgbench", "-U", "etudiant", "-n",
                    "-c", str(c), "-j", str(min(c, 4)),
                    "-T", str(DUREE),
                    "--max-tries=1", "--failures-detailed",
                    "-D", "nbs=50",
                    "-f", "/tmp/sql/" + script,
                    "concurrence"
                )

                # Conserver les preuves brutes
                log = resultats / f"{methode}_{c}c_r{r}.txt"
                log.write_text(sortie, encoding="utf-8")

                commits = int(extraire(
                    sortie, r"number of transactions actually processed: (\d+)"
                ))

                echecs = int(extraire(
                    sortie, r"number of failed transactions: (\d+)"
                ))

                erreurs = int(extraire(
                    sortie, r"number of serialization failures: (\d+)"
                ))

                latence = float(extraire(
                    sortie, r"latency average = ([\d.]+)"
                ))

                writer.writerow([
                    "B", methode, r, c, DUREE,
                    commits + echecs, commits, echecs,
                    erreurs, 0, latence
                ])

                fichier.flush()

                print(f"  Commits : {commits} | Echecs : {echecs}")

print("Benchmark termine.")
