-- Scénario « inscriptions aux examens » : 20 examens de 30 places, étudiants numérotés 1..5000.
-- Règle : le nombre d'inscrits d'un examen ne dépasse jamais places_max.
CREATE SCHEMA IF NOT EXISTS recherche;
DROP TABLE IF EXISTS recherche.inscriptions;
DROP TABLE IF EXISTS recherche.examens;
CREATE TABLE recherche.examens(
    id         int PRIMARY KEY,
    matiere    text NOT NULL,
    places_max int  NOT NULL
);
CREATE TABLE recherche.inscriptions(
    etudiant int NOT NULL,
    examen   int NOT NULL REFERENCES recherche.examens(id),
    PRIMARY KEY (etudiant, examen)
);
INSERT INTO recherche.examens(id, matiere, places_max)
SELECT g, 'Matiere_' || g, 30 FROM generate_series(1, 20) AS g;
