# AlisAI 2.0.1b - installazione PORTATILE. Tutto resta dentro questa cartella: non si installa niente in Windows
# (niente Python di sistema, niente PATH, niente registro, niente collegamenti sul Desktop). Per toglierla basta cancellare la cartella.
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
# la finestra nera non deve fermarsi se ci clicchi dentro (la «selezione» di Windows mette in pausa il programma finché non premi Invio)
try {
  Add-Type -Namespace AlisAIWin -Name Con -MemberDefinition '[DllImport("kernel32.dll")] public static extern System.IntPtr GetStdHandle(int n); [DllImport("kernel32.dll")] public static extern bool GetConsoleMode(System.IntPtr h, out uint m); [DllImport("kernel32.dll")] public static extern bool SetConsoleMode(System.IntPtr h, uint m);'
  $h_ = [AlisAIWin.Con]::GetStdHandle(-10); $m_ = [uint32]0
  if ([AlisAIWin.Con]::GetConsoleMode($h_, [ref]$m_)) { [void][AlisAIWin.Con]::SetConsoleMode($h_, (($m_ -band (-bnot [uint32]0x40)) -bor [uint32]0x80)) }
} catch { }
Set-Location $PSScriptRoot
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$log = Join-Path $PSScriptRoot "installazione.log"
"Installazione $(Get-Date)" | Out-File $log -Encoding utf8
function Passo($n, $t) { Write-Host ""; Write-Host "  [$n/3] $t" -ForegroundColor Cyan }
function Ok($t) { Write-Host "        $t" -ForegroundColor Green }
function Errore($t) { Write-Host ""; Write-Host "  ! $t" -ForegroundColor Red; Write-Host "    (dettagli in installazione.log)" -ForegroundColor DarkGray; Read-Host "  Premi Invio per chiudere"; exit 1 }
function Scarica($url, $dest, $sha) {   # scarica e controlla l'impronta SHA-256 prima di usare il file
  $part = "$dest.part"
  Invoke-WebRequest $url -OutFile $part -UseBasicParsing
  if ((Get-FileHash $part -Algorithm SHA256).Hash.ToLower() -ne $sha) { Remove-Item $part -Force; throw "l'impronta SHA-256 di $(Split-Path $url -Leaf) non corrisponde: file scartato" }
  Move-Item $part $dest -Force
}
Clear-Host
Write-Host ""
Write-Host "   A L I S A I   2.0.1b" -ForegroundColor Cyan
Write-Host "   sviluppata da DannyDanno · 2026" -ForegroundColor DarkGray
Write-Host "   Installazione portatile: tutto dentro questa cartella. Serve internet, ci vogliono 10-20 minuti." -ForegroundColor DarkGray
New-Item -ItemType Directory -Force "dati\temp" | Out-Null

# ---------------------------------------------------------------- 1. Python portatile
Passo 1 "Python (portatile, dentro la cartella)"
$py = Join-Path $PSScriptRoot "python\python.exe"
if (-not (Test-Path $py)) {
  try {
    Write-Host "        Scarico Python (11 MB)..." -ForegroundColor DarkGray
    $zip = "dati\temp\python-embed.zip"
    Scarica "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip" $zip "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"
    Add-Type -AssemblyName System.IO.Compression.FileSystem   # (Expand-Archive in alcuni Windows puliti non si carica)
    [IO.Compression.ZipFile]::ExtractToDirectory((Resolve-Path $zip).Path, (Join-Path $PSScriptRoot "python"))
    Remove-Item $zip -Force
    if (Test-Path "runtime") { Copy-Item "runtime\*.dll" "python" -Force }   # librerie Microsoft Visual C++ accanto a python.exe: niente installazione di sistema
    New-Item -ItemType Directory -Force "python\Lib\site-packages" | Out-Null
    # python312._pth: cartella di Python, cartella di AlisAI (..), pacchetti installati; «import site» attiva i pacchetti
    [IO.File]::WriteAllText("python\python312._pth", "python312.zip`r`n.`r`n..`r`nLib\site-packages`r`nimport site`r`n", (New-Object Text.UTF8Encoding($false)))
    Write-Host "        Preparo pip..." -ForegroundColor DarkGray
    $whl = "dati\temp\pip-26.2.2-py3-none-any.whl"
    Scarica "https://files.pythonhosted.org/packages/3f/06/3e4420302363fbb71be3c7f35ce042f54bfca330e3e66b3a2e3c4cca579f/pip-26.2.2-py3-none-any.whl" $whl "fd7f4dfa8190e014013b9f08f3e973f4e4c26ffd179a204895533a7254813a70"
    $whlAbs = (Resolve-Path $whl).Path
    # pip che installa se stesso: si avvia dal suo stesso file (.whl) con -c, perché «python .whl/pip» è rifiutato da pip
    & $py -c "import sys; sys.path.insert(0, sys.argv[1]); from pip._internal.cli.main import main; sys.exit(main(['install', '--no-index', '--no-cache-dir', '--no-warn-script-location', '--disable-pip-version-check', sys.argv[1]]))" $whlAbs *>> $log
    if ($LASTEXITCODE -ne 0) { throw "pip non si installa" }
    Remove-Item $whl -Force
  } catch { "python: $_" | Out-File $log -Append -Encoding utf8; Errore "Non riesco a preparare Python: $($_.Exception.Message) Controlla la connessione a internet e rilancia INSTALLA.cmd." }
}
Ok "python\python.exe"

# ---------------------------------------------------------------- 2. componenti
Passo 2 "Componenti di AlisAI (la parte più lunga)"
$job = Start-Job { param($d, $py) Set-Location $d; & $py -m pip install --no-cache-dir --disable-pip-version-check --no-warn-script-location --prefer-binary -r requirements-standalone.txt *>> (Join-Path $d "installazione.log") } -ArgumentList $PSScriptRoot, $py
$i = 0; $f = "|/-\"
while ($job.State -eq "Running") { Write-Host -NoNewline ("`r        " + $f[$i % 4] + " scarico e installo…   "); $i++; Start-Sleep -Milliseconds 400 }
Receive-Job $job -ErrorAction SilentlyContinue | Out-Null
if ($job.State -ne "Completed") { Errore "L'installazione dei componenti non è riuscita (controlla la connessione a internet)." }
Write-Host ""
$ErrorActionPreference = "Continue"
$mancano = @()
foreach ($m in "fastapi", "uvicorn", "requests", "yaml", "dotenv", "anthropic", "numpy", "psutil", "faster_whisper", "websocket", "icalendar", "sounddevice", "edge_tts") {
  & $py -c "import $m" *> $null
  if ($LASTEXITCODE -ne 0) { $mancano += $m }
}
$ErrorActionPreference = "Stop"
if ($mancano.Count -gt 0) {
  "Componenti mancanti: $($mancano -join ', ')" | Out-File $log -Append -Encoding utf8
  Errore "Questi componenti non si sono installati: $($mancano -join ', '). Il motivo è nel file installazione.log (cerca 'ERROR')."
}
Ok "componenti pronti"

# ---------------------------------------------------------------- 3. Ollama portatile
Passo 3 "Ollama (il motore del cervello, portatile)"
if ($env:ALISAI_SALTA_OLLAMA) { Ok "(saltato)" }
elseif (Test-Path "ollama\ollama.exe") { Ok "già presente" }
else {
  $env:PYTHONPATH = $PSScriptRoot
  & $py -m alisai.ollama_locale installa 2>&1 | ForEach-Object { Write-Host "        $_" -ForegroundColor DarkGray; "$_" | Out-File $log -Append -Encoding utf8 }
  if (Test-Path "ollama\ollama.exe") { Ok "installato in ollama\" }
  else { Write-Host "        Non sono riuscita a installarlo ora: la procedura guidata ti farà riprovare." -ForegroundColor Yellow }
}
Remove-Item "dati\temp" -Recurse -Force -ErrorAction SilentlyContinue

Write-Host ""
Write-Host "  Fatto! Tutto è dentro questa cartella: per riaprire AlisAI fai doppio clic su AVVIA.cmd." -ForegroundColor Green
Write-Host "  Ora la avvio: ti guiderà una configurazione di due minuti." -ForegroundColor Green
if (-not $env:ALISAI_SENZA_AVVIO) { Start-Sleep 2; Start-Process -FilePath (Join-Path $PSScriptRoot "AVVIA.cmd") -WorkingDirectory $PSScriptRoot }
