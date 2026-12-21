# Istanza di PROVA isolata di AlisAI (versione per un solo PC): copia il codice in una cartella vuota, la avvia su una porta di prova e stampa l'indirizzo.
# Non tocca dati/, .env né il server di casa. Per le risposte usa l'Ollama di questo PC (127.0.0.1:11434), che libera la scheda dopo 3 minuti. Serve per provare l'interfaccia in un browser o con strumenti automatici.
#   powershell -File server\prova_isolata.ps1                 (avvia: stampa l'indirizzo)
#   powershell -File server\prova_isolata.ps1 -Azione Ferma   (ferma e cancella la cartella di prova)
#   Parametri: -Porta 8791  -Cartella "$env:USERPROFILE\_prova_alisai"  -Chiave testtoken123 (chiave SOLO di prova)
param([ValidateSet("Avvia", "Ferma")][string]$Azione = "Avvia", [int]$Porta = 8791, [string]$Cartella = "$env:USERPROFILE\_prova_alisai", [string]$Chiave = "testtoken123")
$ErrorActionPreference = "Stop"
$radice = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$pidFile = Join-Path $Cartella "prova.pid"

function Ferma-Prova {
  if (Test-Path $pidFile) { $p = [int](Get-Content $pidFile); Stop-Process -Id $p -Force -ErrorAction SilentlyContinue }
  Start-Sleep 1
  if (Test-Path $Cartella) { Remove-Item $Cartella -Recurse -Force -ErrorAction SilentlyContinue }
}

if ($Azione -eq "Ferma") { Ferma-Prova; Write-Host "Istanza di prova fermata e cartella cancellata."; exit 0 }

if (Test-Path $Cartella) { Ferma-Prova }
New-Item -ItemType Directory "$Cartella\dati" -Force | Out-Null
Copy-Item (Join-Path $radice "alisai") "$Cartella\alisai" -Recurse
Get-ChildItem "$Cartella\alisai" -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
(Get-Content (Join-Path $radice "server\standalone\config.yaml") -Raw).Replace("porta: 8765", "porta: $Porta") | Set-Content "$Cartella\config.yaml" -Encoding utf8
'{"nome":"Prova","versione":"2.0.1b"}' | Set-Content "$Cartella\dati\utente.json"   # salta la procedura guidata (per vederla: cancella questo file)
$py = Join-Path $radice ".venv\Scripts\python.exe"; if (-not (Test-Path $py)) { $py = "python" }
$env:ALISAI_CONFIG = "$Cartella\config.yaml"; $env:ALISAI_TOKEN = $Chiave; $env:ALISAI_SUPERVISORE = "1"
$proc = Start-Process -FilePath $py -ArgumentList "-m", "alisai.server" -WorkingDirectory $Cartella -WindowStyle Hidden -PassThru -RedirectStandardOutput "$Cartella\out.log" -RedirectStandardError "$Cartella\err.log"
$proc.Id | Set-Content $pidFile
for ($i = 0; $i -lt 40; $i++) { Start-Sleep 1; try { if ((Invoke-WebRequest "http://127.0.0.1:$Porta/api/build" -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200) { break } } catch { } }
Write-Host "Istanza di prova pronta (PID $($proc.Id)). Per ricaricare dopo una modifica copia di nuovo i file in $Cartella\alisai oppure rilancia questo script."
Write-Host "Indirizzo:  http://127.0.0.1:$Porta/app#utente=Prova&token=$Chiave"
Write-Host "Log:        $Cartella\err.log   ·   Per fermarla: server\prova_isolata.ps1 -Azione Ferma"
