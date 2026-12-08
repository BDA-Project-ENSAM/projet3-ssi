-- Variante de comparaison : REPEATABLE READ + verrou explicite sur les médecins du service.
\set s random(1, :nbs)
\set k random(0, 999 / :nbs)
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT id FROM recherche.gardes2 WHERE service = :s AND de_garde FOR UPDATE;
UPDATE recherche.gardes2 SET de_garde = NOT de_garde WHERE id = :s + :k * :nbs AND service = :s;
COMMIT;
