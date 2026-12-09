-- Inscription à un examen en SERIALIZABLE : lire le nombre d'inscrits, puis s'inscrire s'il reste une place.
-- pgbench : pas de variable à passer (20 examens, 5000 étudiants).
\set e random(1, 20)
\set et random(1, 5000)
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT (SELECT count(*) FROM recherche.inscriptions WHERE examen = :e) AS n, places_max AS pm FROM recherche.examens WHERE id = :e \gset
\if :n < :pm
INSERT INTO recherche.inscriptions(etudiant, examen) VALUES (:et, :e) ON CONFLICT DO NOTHING;
\endif
COMMIT;
