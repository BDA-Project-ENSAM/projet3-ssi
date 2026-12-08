-- Transaction de garde : vérifier les médecins de garde de MON service, puis basculer un médecin de ce service.
-- Variables : nbs = nombre de services (passé avec -D nbs=50)
\set s random(1, :nbs)
\set k random(0, 999 / :nbs)
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT count(*) FROM recherche.gardes2 WHERE service = :s AND de_garde;
UPDATE recherche.gardes2 SET de_garde = NOT de_garde WHERE id = :s + :k * :nbs AND service = :s;
COMMIT;
