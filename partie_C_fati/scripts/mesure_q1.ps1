# Mesure Q1 : 5 configurations x 5 essais, table recreee avant chaque essai (index inclus si demande)
$init = "DROP TABLE IF EXISTS recherche.medecins; CREATE TABLE recherche.medecins(id int PRIMARY KEY, service int NOT NULL, de_garde boolean NOT NULL DEFAULT true); INSERT INTO recherche.medecins(id, service) SELECT g, (g % 10) + 1 FROM generate_series(1, 1000) g;"
$cfg = @(
 @{n="sans index, 1 service";               idx=$false; f="garde_svc.sql";  nb="nbserv=1"},
 @{n="sans index, 10 services";             idx=$false; f="garde_svc.sql";  nb="nbserv=10"},
 @{n="avec index, 10 services";             idx=$true;  f="garde_svc.sql";  nb="nbserv=10"},
 @{n="avec index, 1 service par client";    idx=$true;  f="garde_priv.sql"; nb="nbserv=1"},
 @{n="sans index, 1 service par client";    idx=$false; f="garde_priv.sql"; nb="nbserv=1"}
)
& {
foreach ($c in $cfg) {
  "=== $($c.n)"
  1..5 | ForEach-Object {
    if ($c.idx) { $ix = "CREATE INDEX idx_medecins_service ON recherche.medecins(service);" } else { $ix = "" }
    docker exec tp_conc_pg psql -U etudiant -d concurrence -q -c "$init $ix ANALYZE recherche.medecins;" | Out-Null
    docker exec tp_conc_pg pgbench -U etudiant -n -c 8 -j 2 -T 10 --max-tries=1 --failures-detailed -D $c.nb -f /tmp/$($c.f) concurrence | Select-String "failed transactions|tps"
  }
}
} | Tee-Object -FilePath resultats_q1_complet.txt
