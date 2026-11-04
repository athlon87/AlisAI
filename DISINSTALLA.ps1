# ============================================================
#  Installazione di AlisAI
#  Esegui da PowerShell nella cartella di AlisAI:
#     powershell -ExecutionPolicy Bypass -File .\installa.ps1
# ============================================================
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if ($PSScriptRoot.Length -gt 60) {
    Write-Warning "Il percorso di questa cartella è lungo: alcune librerie (onnxruntime) potrebbero non caricarsi. Meglio spostare AlisAI in C:\AlisAI."
}

Write-Host "`n== 1/5  Python 3.12 ==" -ForegroundColor Cyan
# Le librerie vocali (Whisper, openWakeWord, Piper) non supportano ancora Python 3.15.
$py = $null
try { $py = (py -3.12 -c "import sys; print(sys.executable)") } catch {}
if (-not $py) {
    Write-Host "Installo Python 3.12..."
    try { py install 3.12 } catch { winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements }
    $py = (py -3.12 -c "import sys; print(sys.executable)")
}
Write-Host "Python: $py"

Write-Host "`n== 2/5  Ambiente virtuale e librerie ==" -ForegroundColor Cyan
if (-not (Test-Path .venv)) { & $py -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt

Write-Host "`n== 3/5  Ollama (cervello locale) ==" -ForegroundColor Cyan
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    winget install -e --id Ollama.Ollama --accept-package-agreements --accept-source-agreements
    $env:PATH += ";$env:LOCALAPPDATA\Programs\Ollama"
}
try { Invoke-WebRequest http://127.0.0.1:11434 -UseBasicParsing -TimeoutSec 2 | Out-Null } catch {
    Write-Host "Avvio il servizio Ollama..."
    Start-Process -WindowStyle Hidden ollama -ArgumentList "serve"
    Start-Sleep 5
}
$model = (Select-String -Path config.yaml -Pattern 'ollama_modello:\s*"([^"]+)"').Matches[0].Groups[1].Value
Write-Host "Scarico il modello $model (qualche GB, una volta sola)..."
ollama pull $model

Write-Host "`n== 4/5  Voce italiana (Piper) ==" -ForegroundColor Cyan
New-Item -ItemType Directory -Force voci | Out-Null
$base = "https://huggingface.co/rhasspy/piper-voices/resolve/main/it/it_IT"
foreach ($v in @("paola/medium/it_IT-paola-medium", "riccardo/x_low/it_IT-riccardo-x_low")) {
    $name = Split-Path $v -Leaf
    foreach ($ext in @(".onnx", ".onnx.json")) {
        if (-not (Test-Path "voci\$name$ext")) { Invoke-WebRequest "$base/$v$ext" -OutFile "voci\$name$ext" }
    }
}

Write-Host "`n== 5/5  Configurazione ==" -ForegroundColor Cyan
if (-not (Test-Path .env)) { Copy-Item .env.example .env; Write-Host "Creato .env: inserisci la tua ANTHROPIC_API_KEY per la modalità ibrida." }
& .\.venv\Scripts\python.exe -c "import openwakeword; openwakeword.utils.download_models(model_names=['alisa'])"

Write-Host "`nInstallazione completata! Avvia AlisAI con avvia.bat" -ForegroundColor Green
