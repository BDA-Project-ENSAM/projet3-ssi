CREATE SCHEMA IF NOT EXISTS recherche;
DROP TABLE IF EXISTS recherche.medecins;
CREATE TABLE recherche.medecins(
  id int PRIMARY KEY,
  service int NOT NULL,
  de_garde boolean NOT NULL DEFAULT true);
INSERT INTO recherche.medecins(id, service)
SELECT g, (g % 10) + 1 FROM generate_series(1, 1000) g;
