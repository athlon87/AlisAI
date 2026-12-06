# Installa l'agente GPU di AlisAI su un PC di casa (un secondo PC con una buona scheda video).
# L'agente presta la scheda video a AlisAI SOLO quando nessuno la sta usando (giochi, stream, render...).
# Non dà a AlisAI nessun controllo sul PC: niente programmi, file, microfono o schermo.
#
# Esecuzione (PowerShell normale, non serve amministratore):
#   powershell -ExecutionPolicy Bypass -File \\<IP-del-server>\Docker\alisai\agente\installa_agente.ps1
$ErrorActionPreference = "Stop"
$src  = Split-Path -Parent $MyInvocation.MyCommand.Path
$dest = Join-Path $env:LOCALAPPDATA "AlisAIAgente"
New-Item -ItemType Directory -Force $dest | Out-Null

Write-Host "1/5  Ollama..." -ForegroundColor Cyan
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    winget install -e --id Ollama.Ollama --accept-source-agreements --accept-package-agreements
    $env:Path += ";$env:LOCALAPPDATA\Programs\Ollama"
}

Write-Host "2/5  Python 3.12..." -ForegroundColor Cyan
function Find-Python {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $p = (& py -3.12 -c "import sys; print(sys.executable)" 2>$null)
        if ($p) { return $p.Trim() }
    }
    foreach ($c in "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe", "$env:ProgramFiles\Python312\python.exe") {
        if (Test-Path $c) { return $c }
    }
    return $null
}
$py = Find-Python
if (-not $py) {
    winget install -e --id Python.Python.3.12 --scope user --accept-source-agreements --accept-package-agreements
    $py = Find-Python
    if (-not $py) { throw "Python 3.12 non trovato dopo l'installazione: riavvia PowerShell e rilancia lo script." }
}
$pyw = Join-Path (Split-Path $py) "pythonw.exe"

Write-Host "3/5  Librerie..." -ForegroundColor Cyan
& $py -m pip install -q --user websocket-client requests

Write-Host "4/5  Modello qwen3:8b (circa 5 GB, la prima volta ci vuole un po')..." -ForegroundColor Cyan
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) { $env:Path += ";$env:LOCALAPPDATA\Programs\Ollama" }
if (-not (Get-Process ollama -ErrorAction SilentlyContinue)) { Start-Process ollama -ArgumentList serve -WindowStyle Hidden; Start-Sleep 5 }
ollama pull qwen3:8b

Write-Host "5/5  Avvio automatico..." -ForegroundColor Cyan
Copy-Item (Join-Path $src "agente_gpu.py") $dest -Force
if (-not (Test-Path (Join-Path $dest "agente.json"))) { Copy-Item (Join-Path $src "agente.json") $dest -Force }
# niente avvio automatico: l'agente parte solo con la finestra "AlisAI - <Nome>" e si chiude con lei
& $py -m pip install -q --user psutil
Unregister-ScheduledTask -TaskName "AlisAI Agente GPU" -Confirm:$false -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object { $_.CommandLine -like '*agente_gpu.py*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
$persona = Read-Host "Nome di chi usa questo PC, come nel file di avvio (AlisAI - Nome)"
$cmd = Join-Path (Split-Path $src -Parent) "avvio\AlisAI - $persona.cmd"
if (Test-Path $cmd) { Copy-Item $cmd ([Environment]::GetFolderPath("Desktop")) -Force }

Write-Host "`nFatto. Apri «AlisAI - $persona» dal desktop: la scheda video viene prestata solo mentre AlisAI e' aperto." -ForegroundColor Green
