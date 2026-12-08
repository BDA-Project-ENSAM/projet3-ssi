-- Partie A (Youssra) : démonstration du write skew, scénario « gardes de nuit » (sujet p. 5).
-- Règle métier : au moins un médecin doit rester de garde.

-- 1) Préparation (une seule fois)
CREATE SCHEMA IF NOT EXISTS recherche;
CREATE TABLE IF NOT EXISTS recherche.gardes(medecin text PRIMARY KEY, de_garde boolean NOT NULL);
TRUNCATE recherche.gardes;
INSERT INTO recherche.gardes VALUES ('Alami', true), ('Bennani', true);

-- 2) Ouvrir DEUX sessions :  docker exec -it tp_conc_pg psql -U etudiant -d concurrence
--    et taper les commandes dans CET ORDRE, en alternant les fenêtres (S1 = Alami, S2 = Bennani) :
--
--    S1> BEGIN ISOLATION LEVEL REPEATABLE READ;      -- puis refaire avec SERIALIZABLE
--    S2> BEGIN ISOLATION LEVEL REPEATABLE READ;
--    S1> SELECT count(*) FROM recherche.gardes WHERE de_garde;        -- 2
--    S2> SELECT count(*) FROM recherche.gardes WHERE de_garde;        -- 2
--    S1> UPDATE recherche.gardes SET de_garde = false WHERE medecin = 'Alami';
--    S2> UPDATE recherche.gardes SET de_garde = false WHERE medecin = 'Bennani';
--    S1> COMMIT;
--    S2> COMMIT;
--    S1> SELECT * FROM recherche.gardes;
--
-- 3) Avant de refaire en SERIALIZABLE, remettre les deux médecins de garde :
UPDATE recherche.gardes SET de_garde = true;
