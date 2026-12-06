# ============================================================
#  Reinstalla AlisAI sul PC principale (per esempio dopo una formattazione).
#  Tutto ciò che conta (memoria, Database memoria, account, configurazione del server) è già sul server:
#  questo script rimette sul PC solo la parte che presta la scheda video, il microfono e le casse.
#
#  Esegui in PowerShell (normale, non amministratore):
#     powershell -ExecutionPolicy Bypass -File \\<IP-del-server>\Docker\alisai\installa_pc.ps1
# ============================================================
$ErrorActionPreference = "Stop"
$src  = Join-Path $PSScriptRoot "pc"
$dest = "C:\AlisAI"

Write-Host "`n== Copio AlisAI dal server in $dest ==" -ForegroundColor Cyan
New-Item -ItemType Directory -Force $dest | Out-Null
robocopy $src $dest /E /XO /NFL /NDL /NJH /NJS /NP | Out-Null

Write-Host "`n== Installo Python, librerie, Ollama e modello ==" -ForegroundColor Cyan
& powershell -ExecutionPolicy Bypass -File (Join-Path $dest "installa.ps1")

Write-Host "`n== File di avvio sul desktop ==" -ForegroundColor Cyan
$persona = Read-Host "Il tuo nome, come nel file di avvio (AlisAI - Nome)"
$cmd = Join-Path $PSScriptRoot "avvio\AlisAI - $persona.cmd"
if (Test-Path $cmd) { Copy-Item $cmd ([Environment]::GetFolderPath("Desktop")) -Force; Write-Host "Creato «AlisAI - $persona» sul desktop." }

Write-Host "`nFatto! Apri «AlisAI - $persona» dal desktop." -ForegroundColor Green
Write-Host "Se vuoi che parta da solo all'accensione: powershell -ExecutionPolicy Bypass -File C:\AlisAI\attiva_avvio_automatico.ps1"
