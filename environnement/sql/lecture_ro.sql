-- Transaction de lecture seule (rapport global), sans risque d'abandon grâce à DEFERRABLE.
BEGIN ISOLATION LEVEL SERIALIZABLE READ ONLY DEFERRABLE;
SELECT service, count(*) FILTER (WHERE de_garde) FROM recherche.gardes2 GROUP BY service;
COMMIT;
