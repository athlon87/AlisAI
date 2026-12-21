# Ultimo passo della costruzione di un pacchetto: licenza, codice unico della copia (ID_COPIA.txt) e impronte dei file (MANIFEST.sha256).
# Va chiamato DOPO ogni modifica ai file del pacchetto. Uso:  powershell -File server\firma_pacchetto.ps1 -Dest <cartella> [-Versione 2.0.1b]
param([Parameter(Mandatory = $true)][string]$Dest, [string]$Versione = "2.0.1b")
$ErrorActionPreference = "Stop"
$src = Split-Path -Parent $PSScriptRoot
$e = New-Object Text.UTF8Encoding($false)
$lic = @"
AlisAI $Versione - LICENZA D'USO
Copyright (c) 2026 DannyDanno. 

Software libero, licenza GNU AGPL-3.0: puoi usarla, studiarla, modificarla e ridistribuirla alle condizioni di quella licenza.
Il testo completo e' nel file LICENSE del progetto.
Il programma e' una beta e viene fornito "cosi' com'e'", senza garanzie.
Ogni copia contiene un codice di riconoscimento (ID_COPIA.txt) e un elenco di controllo dei file (MANIFEST.sha256).
"@
[IO.File]::WriteAllText("$Dest\LICENZA.txt", $lic.Replace("`r`n", "`n"), $e)
$idc = [guid]::NewGuid().ToString("N").Substring(0, 12).ToUpper()
[IO.File]::WriteAllText("$Dest\ID_COPIA.txt", "$idc`n", $e)
$py = Join-Path $src ".venv\Scripts\python.exe"
$env:PYTHONPATH = $src
& $py -I -c "import sys; sys.path.insert(0, r'$src'); from pathlib import Path; from alisai import integrita; print(integrita.scrivi_manifest(Path(r'$Dest')), 'file nel MANIFEST')" | Out-Host
if ($LASTEXITCODE -ne 0) { throw "MANIFEST non scritto" }
Write-Host "Copia $idc firmata ($Dest)"
# registro delle copie costruite (resta sul PC di chi costruisce, mai nei pacchetti)
$reg = Join-Path $src "dati\copie_costruite.txt"
New-Item -ItemType Directory -Force (Split-Path $reg) | Out-Null
Add-Content $reg "$(Get-Date -Format 'yyyy-MM-dd HH:mm')  $Versione  $idc  $(Split-Path $Dest -Leaf)" -Encoding utf8
