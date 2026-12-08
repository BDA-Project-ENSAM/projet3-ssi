CREATE INDEX idx_gardes_p3_1000_service ON recherche.gardes_p3_1000(service);
ANALYZE recherche.gardes_p3_1000;
EXPLAIN ANALYZE
SELECT COUNT(*) FROM recherche.gardes_p3_1000
WHERE service = 1 AND de_garde = TRUE;
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT COUNT(*) FROM recherche.gardes_p3_1000
WHERE service = 1 AND de_garde = TRUE;
SELECT locktype, relation::regclass AS objet, page, tuple, mode
FROM pg_locks WHERE mode = 'SIReadLock' AND pid = pg_backend_pid();
COMMIT;
