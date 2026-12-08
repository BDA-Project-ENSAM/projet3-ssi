CREATE SCHEMA IF NOT EXISTS recherche;
-- Réinitialisation de la seule table de test Q2.
DROP TABLE IF EXISTS recherche.gardes_p3_1000;
CREATE TABLE recherche.gardes_p3_1000 (
 id INT PRIMARY KEY, medecin TEXT NOT NULL,
 service INT NOT NULL, de_garde BOOLEAN NOT NULL
);
INSERT INTO recherche.gardes_p3_1000
SELECT i, 'Medecin_' || i, ((i-1)/100)+1, TRUE
FROM generate_series(1,1000) AS i;
ANALYZE recherche.gardes_p3_1000;
SELECT COUNT(*) FROM recherche.gardes_p3_1000;
SELECT service, COUNT(*) FROM recherche.gardes_p3_1000 GROUP BY service ORDER BY service;
