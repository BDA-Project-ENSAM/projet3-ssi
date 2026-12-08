-- Scénario « gardes de nuit » étendu : 1 000 médecins répartis en :nb_services services.
-- Usage : psql -U etudiant -d concurrence -v nb_services=50 -f sql/01_setup.sql
CREATE SCHEMA IF NOT EXISTS recherche;
DROP TABLE IF EXISTS recherche.gardes2;
CREATE TABLE recherche.gardes2(
    id        int PRIMARY KEY,
    medecin   text NOT NULL,
    service   int  NOT NULL,
    de_garde  boolean NOT NULL DEFAULT true
);
-- médecin i appartient au service ((i-1) % nb_services) + 1  =>  20 médecins par service si 50 services
INSERT INTO recherche.gardes2(id, medecin, service)
SELECT i, 'Dr_' || i, ((i - 1) % :nb_services) + 1
FROM generate_series(1, 1000) AS i;
ANALYZE recherche.gardes2;
