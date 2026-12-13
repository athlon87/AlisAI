# Torna ai modelli di prima: rimette SOLO le scelte di modello salvate sul server in una cartella "ritorno_modelli_*"
# (le altre impostazioni non si toccano) e riavvia AlisAI se serve.
#   powershell -ExecutionPolicy Bypass -File .\server\torna_modelli.ps1            (torna indietro)
#   powershell -ExecutionPolicy Bypass -File .\server\torna_modelli.ps1 -Prova     (mostra solo cosa cambierebbe)
param([switch]$Prova, [string]$Copia = "ritorno_modelli_20261207")
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "_locale.ps1")
$extra = ""
if ($Prova) { $extra = "--prova" }
ssh -i $AlisaiChiave -o BatchMode=yes "root@$AlisaiServer" "sh /mnt/cache/alisai_ssd/$Copia/torna.sh $extra"
if ($LASTEXITCODE -ne 0) { throw "ritorno non riuscito" }
