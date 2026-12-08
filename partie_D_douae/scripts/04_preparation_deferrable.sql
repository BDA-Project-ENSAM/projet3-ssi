CREATE SCHEMA IF NOT EXISTS recherche;
-- Réinitialisation de la seule table de test Q2.
DROP TABLE IF EXISTS recherche.gardes_p3;
CREATE TABLE recherche.gardes_p3 (
 id INT PRIMARY KEY, medecin TEXT NOT NULL,
 service INT NOT NULL, de_garde BOOLEAN NOT NULL
);
INSERT INTO recherche.gardes_p3
SELECT i, 'Medecin_' || i, ((i-1)/100)+1, TRUE
FROM generate_series(1,10000) AS i;
ANALYZE recherche.gardes_p3;
SELECT COUNT(*) FROM recherche.gardes_p3;
SELECT service, COUNT(*) FROM recherche.gardes_p3 GROUP BY service ORDER BY service;
CREATE INDEX idx_gardes_p3_service ON recherche.gardes_p3(service);
ANALYZE recherche.gardes_p3;
