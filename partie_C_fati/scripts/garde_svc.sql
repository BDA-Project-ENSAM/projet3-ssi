\set s random(1, :nbserv)
\set k random(0, 99)
\set id :k * 10 + :s - 1
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT count(*) FROM recherche.medecins WHERE service = :s AND de_garde;
UPDATE recherche.medecins SET de_garde = NOT de_garde WHERE id = CASE WHEN :id = 0 THEN 1000 ELSE :id END;
COMMIT;
