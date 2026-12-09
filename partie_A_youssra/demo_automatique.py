#!/usr/bin/env python3
"""Partie A : write skew rejoué avec deux connexions (REPEATABLE READ puis SERIALIZABLE).
Connexion : PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE.
"""
import os

import psycopg
from psycopg import errors


def connexion():
    e = os.environ
    return psycopg.connect(host=e.get("PGHOST", "localhost"), port=e.get("PGPORT", "5434"),
                           user=e.get("PGUSER", "etudiant"), password=e.get("PGPASSWORD", "etudiant"),
                           dbname=e.get("PGDATABASE", "concurrence"))


def preparer():
    with connexion() as c:
        c.execute("CREATE SCHEMA IF NOT EXISTS recherche")
        c.execute("CREATE TABLE IF NOT EXISTS recherche.gardes(medecin text PRIMARY KEY, de_garde boolean NOT NULL)")
        c.execute("TRUNCATE recherche.gardes")
        c.execute("INSERT INTO recherche.gardes VALUES ('Alami', true), ('Bennani', true)")


def scenario(niveau):
    preparer()
    s1, s2 = connexion(), connexion()
    issues = {}
    try:
        for s in (s1, s2):
            s.execute(f"BEGIN ISOLATION LEVEL {niveau}")
        n1 = s1.execute("SELECT count(*) FROM recherche.gardes WHERE de_garde").fetchone()[0]
        n2 = s2.execute("SELECT count(*) FROM recherche.gardes WHERE de_garde").fetchone()[0]
        s1.execute("UPDATE recherche.gardes SET de_garde = false WHERE medecin = 'Alami'")
        s2.execute("UPDATE recherche.gardes SET de_garde = false WHERE medecin = 'Bennani'")
        for nom, s in (("S1 (Alami)", s1), ("S2 (Bennani)", s2)):
            try:
                s.commit()
                issues[nom] = "COMMIT réussi"
            except errors.SerializationFailure as ex:
                s.rollback()
                issues[nom] = f"erreur 40001 : {ex.diag.message_primary} ({ex.diag.message_detail})"
    finally:
        s1.close()
        s2.close()
    with connexion() as c:
        reste = c.execute("SELECT count(*) FROM recherche.gardes WHERE de_garde").fetchone()[0]
    print(f"\n{niveau} : chaque session a lu {n1} et {n2} médecins de garde")
    for nom, issue in issues.items():
        print(f"  {nom} : {issue}")
    verdict = "règle VIOLÉE (write skew)" if reste == 0 else "règle respectée"
    print(f"  médecins de garde à la fin : {reste} -> {verdict}")
    return reste


if __name__ == "__main__":
    rr = scenario("REPEATABLE READ")
    ssi = scenario("SERIALIZABLE")
    assert rr == 0 and ssi == 1, "résultat inattendu : vérifier la version de PostgreSQL et l'ordre des commandes"
    print("\nRésultat conforme à la partie A : 0 médecin en REPEATABLE READ, 1 en SERIALIZABLE.")
