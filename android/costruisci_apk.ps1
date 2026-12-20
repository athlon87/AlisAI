# Ricostruisce AlisAI.apk (firmato). Strumenti: JDK 21 e Android SDK 35 nei percorsi qui sotto; la chiave di firma sta fuori dal progetto.
$ErrorActionPreference = 'Stop'
$env:JAVA_HOME = 'C:\AndroidTools\jdk'
$env:ANDROID_HOME = 'C:\AndroidTools\sdk'
$app = Join-Path $PSScriptRoot 'app'
Set-Location $app
npx cap sync android          # copia www\ (pagina di configurazione) nel progetto Android
Set-Location (Join-Path $app 'android')
.\gradlew.bat assembleRelease --no-daemon -q
if ($LASTEXITCODE -ne 0) { throw "Costruzione non riuscita: AlisAI.apk resta quello di prima." }
Copy-Item 'app\build\outputs\apk\release\app-release.apk' (Join-Path $PSScriptRoot 'AlisAI.apk') -Force
Copy-Item (Join-Path $PSScriptRoot 'AlisAI.apk') (Join-Path $PSScriptRoot '..\alisai\web\AlisAI.apk') -Force   # AlisAI la offre da scaricare nella pagina del QR (non va in git)
& 'C:\AndroidTools\sdk\build-tools\35.0.0\apksigner.bat' verify --verbose (Join-Path $PSScriptRoot 'AlisAI.apk') | Select-Object -First 2
Write-Host "Fatto: $(Join-Path $PSScriptRoot 'AlisAI.apk')"
