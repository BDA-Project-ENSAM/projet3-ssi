-- PROTOCOLE MANUEL : ne pas exécuter ce fichier en bloc.
-- Ouvrir deux sessions psql S1 et S2, même base. Exécuter les blocs dans l'ordre.
-- 1. S1 : témoin sans concurrence
BEGIN ISOLATION LEVEL SERIALIZABLE READ ONLY NOT DEFERRABLE;
SELECT COUNT(*) FROM recherche.gardes_p3
WHERE service = 1 AND de_garde = TRUE;
SELECT locktype, relation::regclass AS objet, page, tuple, mode
FROM pg_locks WHERE mode = 'SIReadLock' AND pid = pg_backend_pid();
COMMIT;
-- 2. S2 : garder la transaction ouverte
BEGIN ISOLATION LEVEL SERIALIZABLE;
UPDATE recherche.gardes_p3 SET de_garde = FALSE WHERE id = 1;
-- 3. S1 : lecture concurrente
BEGIN ISOLATION LEVEL SERIALIZABLE READ ONLY NOT DEFERRABLE;
SELECT COUNT(*) FROM recherche.gardes_p3
WHERE service = 1 AND de_garde = TRUE;
SELECT locktype, relation::regclass AS objet, page, tuple, mode
FROM pg_locks WHERE mode = 'SIReadLock' AND pid = pg_backend_pid();
COMMIT;
-- 4. S1 : activer le chronométrage et lancer la lecture (attente possible)
\timing on
BEGIN ISOLATION LEVEL SERIALIZABLE READ ONLY DEFERRABLE;
SELECT COUNT(*) FROM recherche.gardes_p3
WHERE service = 1 AND de_garde = TRUE;
-- 5. S2 : terminer l'écriture pendant que S1 attend (ou après lancement de la lecture)
COMMIT;
-- 6. S1 : après retour du SELECT, observer les verrous et terminer
SELECT locktype, relation::regclass AS objet, page, tuple, mode
FROM pg_locks WHERE mode = 'SIReadLock' AND pid = pg_backend_pid();
COMMIT;
-- 7. S1 : réinitialiser la donnée
UPDATE recherche.gardes_p3 SET de_garde = TRUE WHERE id = 1;
