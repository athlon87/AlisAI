# AlisAI 2.0.1b - disinstallazione. Versione portatile: non c'è niente da togliere da Windows. Basta cancellare questa cartella.
# Questo script lo fa per te, dopo aver chiesto conferma; nulla viene cancellato senza il tuo sì.
param([switch]$ProvaASecco)
$ErrorActionPreference = "Stop"
$cartella = $PSScriptRoot
function Mb($p) { if (Test-Path $p) { [math]::Round((Get-ChildItem $p -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum / 1MB) } else { 0 } }
Write-Host ""
Write-Host "  AlisAI 2.0.1b - disinstallazione" -ForegroundColor Cyan
Write-Host "  Tutto sta dentro: $cartella" -ForegroundColor DarkGray
Write-Host "    programma e Python:   $(Mb (Join-Path $cartella 'python')) MB" -ForegroundColor DarkGray
Write-Host "    Ollama e i modelli:   $((Mb (Join-Path $cartella 'ollama')) + (Mb (Join-Path $cartella 'dati\modelli_ollama'))) MB" -ForegroundColor DarkGray
Write-Host "    i tuoi dati (ricordi, impostazioni, voci scaricate): $(Mb (Join-Path $cartella 'dati')) MB (compresi i modelli)" -ForegroundColor DarkGray
Write-Host ""
Write-Host "  Nel resto di Windows non è stato installato niente." -ForegroundColor Green
Write-Host ""
if ($ProvaASecco) { Write-Host "  (prova a secco: non cancello niente)" -ForegroundColor Yellow; exit 0 }
$r = Read-Host "  Cancello TUTTA la cartella, dati compresi? Scrivi SI per confermare, altro per annullare"
if ($r -ne "SI") { Write-Host "  Annullato: non ho cancellato niente."; Start-Sleep 2; exit 0 }
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($cartella, [StringComparison]::OrdinalIgnoreCase) -and $_.ProcessId -ne $PID } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Write-Host "  Cancello la cartella..." -ForegroundColor Yellow
# lo script è dentro la cartella: la cancella un comando separato, appena questo finisce
Start-Process cmd.exe -ArgumentList "/c timeout /t 2 /nobreak >nul & rd /s /q `"$cartella`"" -WindowStyle Hidden
