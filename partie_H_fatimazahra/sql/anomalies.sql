-- Examens dépassant leur capacité : nombre d'examens | places en trop
SELECT count(*), COALESCE(sum(n - pm), 0)
FROM (SELECT count(*) AS n, e.places_max AS pm
      FROM recherche.inscriptions i JOIN recherche.examens e ON e.id = i.examen
      GROUP BY i.examen, e.places_max
      HAVING count(*) > e.places_max) t;
