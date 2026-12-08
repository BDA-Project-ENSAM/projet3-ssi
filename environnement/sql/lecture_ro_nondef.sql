-- Même lecture, mais SANS READ ONLY DEFERRABLE (pour comparaison).
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT service, count(*) FILTER (WHERE de_garde) FROM recherche.gardes2 GROUP BY service;
COMMIT;
