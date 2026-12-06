# Pubblica AlisAI sul server Unraid. Il codice va SOLO sull'SSD (/mnt/cache/alisai_ssd/app): i dischi dell'array
# restano liberi di riposare. Si usa SSH (indirizzo del server e chiave in server\locale.ps1), non la condivisione di rete.
#   powershell -ExecutionPolicy Bypass -File .\server\pubblica.ps1            (aggiorna codice e app web)
#   powershell -ExecutionPolicy Bypass -File .\server\pubblica.ps1 -ConBackupPC   (in più: copia per reinstallare il PC; pesante, scrive sull'array)
param([switch]$ConBackupPC)
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
. (Join-Path $PSScriptRoot "_locale.ps1")
$key = $AlisaiChiave
$srv = "root@$AlisaiServer"
$app = "/mnt/cache/alisai_ssd/app"
$sshOpt = "-i `"$key`" -o StrictHostKeyChecking=no"

# codice: si copia in una cartella nuova e poi si scambia (nessun file a metà)
cmd /c "tar -C `"$root\alisai`" --exclude=__pycache__ -cf - . | ssh $sshOpt $srv `"mkdir -p $app/alisai.new && tar -xf - -C $app/alisai.new && rm -rf $app/alisai && mv $app/alisai.new $app/alisai`""
if ($LASTEXITCODE -ne 0) { throw "copia del codice fallita" }
foreach ($d in "skills") {
    cmd /c "tar -C `"$root\$d`" --exclude=__pycache__ --exclude=in_attesa -cf - . | ssh $sshOpt $srv `"mkdir -p $app/$d && tar -xf - -C $app/$d`""
}
# voci: solo se mancano
cmd /c "ssh $sshOpt $srv `"test -d $app/voci`""
if ($LASTEXITCODE -ne 0) { cmd /c "tar -C `"$root\voci`" -cf - . | ssh $sshOpt $srv `"mkdir -p $app/voci && tar -xf - -C $app/voci`"" }

# avvio.sh (fine riga Linux) e requisiti
$sh = (Get-Content "$PSScriptRoot\avvio.sh" -Raw) -replace "`r`n", "`n"
$tmp = Join-Path $env:TEMP "avvio.sh"; [IO.File]::WriteAllText($tmp, $sh, (New-Object Text.UTF8Encoding $false))
scp -i $key -o StrictHostKeyChecking=no $tmp "${srv}:$app/avvio.sh" 2>$null
scp -i $key -o StrictHostKeyChecking=no "$PSScriptRoot\requirements-server.txt" "${srv}:$app/" 2>$null
cmd /c "ssh $sshOpt $srv `"test -f $app/config.yaml`""
if ($LASTEXITCODE -ne 0) { scp -i $key -o StrictHostKeyChecking=no "$PSScriptRoot\config.yaml" "${srv}:$app/" 2>$null }   # la configurazione esistente non si sovrascrive

# copia di sicurezza della parte PC (serve a reinstallare il PC): sull'array, quindi solo su richiesta
if ($ConBackupPC) {
    $dest = "\\$AlisaiServer\Docker\alisai"
    robocopy $root "$dest\pc" /MIR /XD .venv .venv-tts dati __pycache__ server .claude /XF *.wav *.log /NFL /NDL /NJH /NJS /NP | Out-Null
    Copy-Item "$PSScriptRoot\installa_pc.ps1" $dest -Force
    Copy-Item "$root\alisai\agente_gpu.py" "$dest\agente\agente_gpu.py" -Force   # agente GPU degli altri PC di casa: lo prende rilanciando installa_agente.ps1
}
Write-Host "AlisAI pubblicato sull'SSD del server ($app)" -ForegroundColor Green
