# Mesures partie H : inscriptions aux examens (REPEATABLE READ vs SERIALIZABLE, avec/sans index)
# 2 niveaux x 2 index x 2 nombres de clients (8, 32) x 5 repetitions = 40 essais de 10 s (environ 9 minutes).
# Table recreee avant chaque essai. Ecrit resultats\inscriptions.csv
# Lancer depuis ce dossier :  .\run_inscriptions.ps1
$ErrorActionPreference = "Continue"
$inv  = [Globalization.CultureInfo]::InvariantCulture
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$sql  = (Resolve-Path (Join-Path $here "..\sql")).Path
$resDir = Join-Path (Resolve-Path (Join-Path $here "..")).Path "resultats"
New-Item -ItemType Directory -Force -Path $resDir | Out-Null
$out  = Join-Path $resDir "inscriptions.csv"
$utf8 = New-Object System.Text.UTF8Encoding($false)

# Garde-fou : sans ce reglage, SERIALIZABLE s'arrete avec "out of shared memory"
$mpl = docker exec tp_conc_pg psql -U etudiant -d concurrence -At -c "SHOW max_pred_locks_per_transaction"
if ([int]$mpl -lt 512) {
  Write-Warning "max_pred_locks_per_transaction = $mpl : faire d'abord l'etape de reglage (ALTER SYSTEM + docker restart)."
  exit 1
}

[IO.File]::WriteAllText($out, "isolation,index,clients,rep,duree_s,commits,echecs_40001,taux_abandon_pct,tps,latence_ms,examens_depassement,places_en_trop`n", $utf8)

# Copier les scripts pgbench dans le conteneur (fins de ligne Unix)
foreach ($f in "insc_rr","insc_ser") {
  Get-Content (Join-Path $sql "$f.sql") -Raw | docker exec -i tp_conc_pg sh -c "tr -d '\r' > /tmp/$f.sql"
}

$modes = @(@{iso="RR"; f="insc_rr"}, @{iso="SERIALIZABLE"; f="insc_ser"})
foreach ($m in $modes) {
 foreach ($ix in "sans_index","avec_index") {
  foreach ($c in 8,32) {
   foreach ($r in 1..5) {
    Get-Content (Join-Path $sql "init_inscriptions.sql") -Raw | docker exec -i tp_conc_pg psql -U etudiant -d concurrence -q 2>&1 | Out-Null
    if ($ix -eq "avec_index") { $ixf = "index_on.sql" } else { $ixf = "index_off.sql" }
    Get-Content (Join-Path $sql $ixf) -Raw | docker exec -i tp_conc_pg psql -U etudiant -d concurrence -q 2>&1 | Out-Null
    if ($c -le 8) { $j = 2 } else { $j = 4 }
    $res = docker exec tp_conc_pg pgbench -U etudiant -n -c $c -j $j -T 10 --max-tries=1 --failures-detailed -f /tmp/$($m.f).sql concurrence 2>&1 | Out-String
    $mk = [regex]::Match($res, "transactions actually processed: (\d+)")
    if (-not $mk.Success -or $res -match "Run was aborted") {
      Write-Warning "Essai ignore ($($m.iso), $ix, $c clients, rep $r) : pgbench a echoue"
      $res
      continue
    }
    $ok   = [int]$mk.Groups[1].Value
    $ser  = [int][regex]::Match($res, "number of serialization failures: (\d+)").Groups[1].Value
    $fail = [int][regex]::Match($res, "number of failed transactions: (\d+)").Groups[1].Value
    $tps  = [regex]::Match($res, "tps = ([\d.]+)").Groups[1].Value
    $lat  = [regex]::Match($res, "latency average = ([\d.]+)").Groups[1].Value
    $taux = [math]::Round(100.0 * $fail / [math]::Max($ok + $fail, 1), 2).ToString("0.00", $inv)
    $an = (Get-Content (Join-Path $sql "anomalies.sql") -Raw | docker exec -i tp_conc_pg psql -U etudiant -d concurrence -At | Out-String).Trim()
    $p = $an.Split("|")
    $line = "$($m.iso),$ix,$c,$r,10,$ok,$ser,$taux,$tps,$lat,$($p[0]),$($p[1])"
    [IO.File]::AppendAllText($out, $line + "`n", $utf8)
    Write-Host $line
   }
  }
 }
}
Write-Host "Termine -> $out"
