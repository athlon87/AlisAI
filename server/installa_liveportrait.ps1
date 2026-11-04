# Installa LivePortrait (KwaiVGI, licenza MIT) sul PC con la RTX 4070 Ti: serve a generare le clip animate
# dell'avatar di AlisAI partendo da un ritratto. Va tutto in C:\AlisAI\strumenti.
$ErrorActionPreference = "Stop"
$base = "C:\AlisAI\strumenti"
$lp = Join-Path $base "LivePortrait"
New-Item -ItemType Directory -Force $base | Out-Null

if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements --silent
}

if (-not (Test-Path (Join-Path $lp "inference.py"))) {
    $zip = Join-Path $base "lp.zip"
    Invoke-WebRequest "https://codeload.github.com/KwaiVGI/LivePortrait/zip/refs/heads/main" -OutFile $zip -UseBasicParsing
    Expand-Archive $zip $base -Force
    Rename-Item (Join-Path $base "LivePortrait-main") "LivePortrait"
    Remove-Item $zip
}

$venv = Join-Path $base ".venv"
if (-not (Test-Path "$venv\Scripts\python.exe")) {
    $py = (py -3.12 -c "import sys; print(sys.executable)")
    & $py -m venv $venv
}
$pyv = "$venv\Scripts\python.exe"
& $pyv -m pip install -q --upgrade pip
& $pyv -m pip install -q torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu126
& $pyv -m pip install -q -r (Join-Path $lp "requirements_base.txt")
& $pyv -m pip install -q onnxruntime-gpu "huggingface_hub[cli]"
& $pyv -c "from huggingface_hub import snapshot_download; snapshot_download('KwaiVGI/LivePortrait', local_dir=r'$lp\pretrained_weights', ignore_patterns=['*.git*','README.md','docs/*'])"
& $pyv -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available())"
Write-Host "LivePortrait pronto in $lp" -ForegroundColor Green
