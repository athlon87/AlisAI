# Controllo rapido del progetto (sintassi Python e JavaScript, file fuori posto). Da lanciare dopo ogni modifica:
#   powershell -ExecutionPolicy Bypass -File server\controlla.ps1
# Esce con codice 0 se tutto è a posto, 1 se c'è qualcosa da correggere. Non scrive niente e non tocca dati/, .env o il server.
$ErrorActionPreference = "Stop"
$radice = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $radice
$py = Join-Path $radice ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
$problemi = 0

Write-Host "== Python (alisai\, tests\, server\)" -ForegroundColor Cyan
$contaPy = 0
Get-ChildItem alisai, tests, server -Recurse -Filter *.py -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch "__pycache__" } | ForEach-Object {
  $contaPy++
  & $py -c "import ast,sys; ast.parse(open(sys.argv[1], encoding='utf-8').read(), sys.argv[1])" $_.FullName 2>$null
  if ($LASTEXITCODE -ne 0) { $problemi++; Write-Host ("  ERRORE di sintassi: " + $_.FullName.Substring($radice.Length + 1)) -ForegroundColor Red }
}
Write-Host "  $contaPy file controllati"

Write-Host "== JavaScript (alisai\web\*.js, i pezzi in alisai\web\parti e gli script dentro le pagine HTML)" -ForegroundColor Cyan
$node = Get-Command node -ErrorAction SilentlyContinue
if (-not $node) { Write-Host "  Node.js non trovato: salto (serve solo per questo controllo)" -ForegroundColor Yellow }
else {
  $tmp = Join-Path $env:TEMP "alisai_controlla"; New-Item -ItemType Directory -Force $tmp | Out-Null
  $contaJs = 0
  @(Get-ChildItem alisai\web -Filter *.js -File) + @(Get-ChildItem alisai\web\parti -Filter *.js -File -ErrorAction SilentlyContinue) | ForEach-Object {
    $contaJs++; & node --check $_.FullName 2>$null
    if ($LASTEXITCODE -ne 0) { $problemi++; Write-Host ("  ERRORE JS: " + $_.Name) -ForegroundColor Red }
  }
  foreach ($h in "index.html", "wizard.html") {
    $t = [IO.File]::ReadAllText((Join-Path $radice "alisai\web\$h"), [Text.Encoding]::UTF8); $n = 0
    foreach ($m in [regex]::Matches($t, '/\*#parte ([a-z0-9_]+\.(?:js|css))\*/')) {   # ogni segnaposto deve avere il suo pezzo
      if (-not (Test-Path (Join-Path $radice ("alisai\web\parti\" + $m.Groups[1].Value)))) { $problemi++; Write-Host ("  $h chiede un pezzo che non c'è: " + $m.Groups[1].Value) -ForegroundColor Red }
    }
    foreach ($m in [regex]::Matches($t, '(?s)<script>(.*?)</script>')) {
      if ($m.Groups[1].Length -lt 2000) { continue }
      $f = Join-Path $tmp ("$h" + $n++ + ".js"); [IO.File]::WriteAllText($f, $m.Groups[1].Value, (New-Object Text.UTF8Encoding($false)))
      $contaJs++; & node --check $f 2>$null
      if ($LASTEXITCODE -ne 0) { $problemi++; Write-Host "  ERRORE JS dentro $h (script $n)" -ForegroundColor Red }
    }
  }
  Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
  Write-Host "  $contaJs blocchi controllati"
}

Write-Host "== File fuori posto" -ForegroundColor Cyan
if (Test-Path "index.html") { $problemi++; Write-Host "  index.html nella radice: non deve esistere (quello vero è alisai\web\index.html)" -ForegroundColor Red }
foreach ($v in "alisai\dati", "alisai\.env", "alisai\token.txt") { if (Test-Path $v) { $problemi++; Write-Host "  $v dentro il codice: non deve esserci" -ForegroundColor Red } }
if (-not (Test-Path "AGENTS.md")) { $problemi++; Write-Host "  manca AGENTS.md" -ForegroundColor Red }
Write-Host "  fatto"

if ($problemi) { Write-Host "`nDa correggere: $problemi" -ForegroundColor Red; exit 1 } else { Write-Host "`nTutto a posto." -ForegroundColor Green; exit 0 }
