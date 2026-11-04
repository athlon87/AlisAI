# Ricostruisce AlisAI.apk (firmato). Strumenti in C:\AndroidTools, chiave in C:\AndroidTools\keystore (mai nel progetto).
$ErrorActionPreference = 'Stop'
$env:JAVA_HOME = 'C:\AndroidTools\jdk'
$env:ANDROID_HOME = 'C:\AndroidTools\sdk'
$app = Join-Path $PSScriptRoot 'app'
Set-Location $app
npx cap sync android          # copia www\ (pagina di configurazione) nel progetto Android
Set-Location (Join-Path $app 'android')
.\gradlew.bat assembleRelease --no-daemon -q
Copy-Item 'app\build\outputs\apk\release\app-release.apk' (Join-Path $PSScriptRoot 'AlisAI.apk') -Force
& 'C:\AndroidTools\sdk\build-tools\35.0.0\apksigner.bat' verify --verbose (Join-Path $PSScriptRoot 'AlisAI.apk') | Select-Object -First 2
Write-Host 'Fatto: C:\AlisAI\android\AlisAI.apk'
