# Costruisce il pacchetto portatile per macOS (Apple Silicon M1/M2/M3/M4 e Intel x86_64):
#   powershell -ExecutionPolicy Bypass -File server\costruisci_mac.ps1
# Produce C:\AlisAI\AlisAI-Mac-prova.zip (e opzionalmente sul Desktop).
param([string]$Versione = "2.0.1b", [string]$Uscita = "")
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$src = Split-Path -Parent $PSScriptRoot
if (-not $Uscita) { $Uscita = Join-Path $src "AlisAI-$Versione-Mac-Portable.zip" }
$e = New-Object Text.UTF8Encoding($false)

$tmp = Join-Path $env:TEMP "alisai_mac_$([guid]::NewGuid().ToString('N').Substring(0,8))"
$cart = Join-Path $tmp "AlisAI-Mac"
New-Item -ItemType Directory -Force $cart | Out-Null
try {
  & "$PSScriptRoot\costruisci_beta.ps1" -Dest $cart -Versione $Versione | Out-Null
  # Rimuove file specifici di Windows (DLL VC++, script .cmd/.ps1/.bat)
  Remove-Item "$cart\runtime" -Recurse -Force -ErrorAction SilentlyContinue
  Get-ChildItem $cart -Filter *.cmd -File | Remove-Item -Force -ErrorAction SilentlyContinue
  Get-ChildItem $cart -Filter *.ps1 -File | Remove-Item -Force -ErrorAction SilentlyContinue
  Get-ChildItem $cart -Filter *.bat -File | Remove-Item -Force -ErrorAction SilentlyContinue
  Get-ChildItem $cart -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

  # Adatta config.yaml per Mac
  $cfgPath = "$cart\config.yaml"
  $cfg = [IO.File]::ReadAllText($cfgPath, $e)
  $cfg = $cfg.Replace('nome: "Questo PC"', 'nome: "Questo Mac"').Replace('etichetta_locale: "Questo PC (GPU)"', 'etichetta_locale: "Questo Mac (GPU)"')
  [IO.File]::WriteAllText($cfgPath, $cfg.Replace("`r`n", "`n"), $e)

  # Adatta index.html per mostrare MAC invece di PC di default nel pacchetto Mac
  $idxPath = "$cart\alisai\web\index.html"
  $idx = [IO.File]::ReadAllText($idxPath, $e)
  $idx = $idx.Replace('<span id="srv-name">QUESTO PC</span>', '<span id="srv-name">QUESTO MAC</span>')
  [IO.File]::WriteAllText($idxPath, $idx, $e)

  # requirements-mac.txt
  $req = @"
fastapi==0.162.0
uvicorn[standard]==0.54.0
requests==2.34.2
pyyaml==6.0.3
python-dotenv==1.2.4
anthropic==2.3.0
ddgs==9.16.1
numpy==2.5.4
psutil==7.2.2
faster-whisper==1.2.1
websocket-client==1.9.2
edge-tts==7.3.1
pyttsx3==2.99
speedtest-cli==2.1.3
sounddevice==0.5.6
icalendar==7.3.0
recurring-ical-events==3.8.2
pypdf==6.21.4
openpyxl==3.1.5
pillow==13.0.0
lxml==6.1.3
pyperclip==1.11.0
segno==1.6.6
"@
  [IO.File]::WriteAllText("$cart\requirements-mac.txt", $req.Replace("`r`n", "`n"), $e)

  # avvia.command (compatibile sia con Mac Apple Silicon arm64 sia con Mac Intel x86_64)
  $avvia = @"
#!/bin/bash
# AlisAI per Mac (Apple Silicon M1/M2/M3/M4 e Intel) - doppio clic o: ./avvia.command
cd "`$(dirname "`$0")"
export ALISAI_CONFIG="`$PWD/config.yaml"
export PATH="/opt/homebrew/bin:/usr/local/bin:/Applications/Ollama.app/Contents/Resources:`$PATH"

ARCH=`$(uname -m)
echo ""
echo "   AlisAI $Versione · assistente personale con intelligenza artificiale"
echo "   macOS (`$ARCH) · sviluppata da DannyDanno · © 2026"
echo ""

# 1) Python 3
if ! command -v python3 >/dev/null 2>&1; then
  echo "  ! Manca Python 3. Installalo da https://www.python.org/downloads/macos/ (universal2 per Apple Silicon e Intel) e riapri questo file."
  read -p "  Premi Invio per chiudere" _; exit 1
fi

# 2) Ambiente virtuale + dipendenze (solo la prima volta)
if [ ! -d ".venv" ]; then
  echo "  Preparo l'ambiente Python per `$ARCH (solo la prima volta, qualche minuto)..."
  python3 -m venv .venv || { echo "  ! Non riesco a creare l'ambiente"; read -p "  Invio per chiudere" _; exit 1; }
  ./.venv/bin/python -m pip install --upgrade pip >/dev/null
  ./.venv/bin/python -m pip install --prefer-binary -r requirements-mac.txt || { echo "  ! Installazione dipendenze fallita: manda la schermata all'autore"; read -p "  Invio per chiudere" _; exit 1; }
fi

# 3) Ollama (nativo: usa Metal su Apple Silicon M1/M2/M3/M4 o CPU/GPU su Intel)
if ! command -v ollama >/dev/null 2>&1; then
  echo "  ! Manca Ollama. Scaricalo da https://ollama.com/download (versione Mac universale Apple Silicon + Intel), aprilo una volta e poi rilancia questo file."
  echo "  (AlisAI parte lo stesso, ma senza cervello locale non risponde.)"
fi

# 4) Avvio
./.venv/bin/python -m alisai.avvia
echo ""
read -p "  AlisAI si è fermata. Premi Invio per chiudere" _
"@
  [IO.File]::WriteAllText("$cart\avvia.command", $avvia.Replace("`r`n", "`n"), $e)

  # LEGGIMI-MAC.txt
  $leggimi = @"
AlisAI $Versione per Mac (Apple Silicon e Intel)
===============================================
Assistente personale con intelligenza artificiale.
Funziona sia sui Mac con chip Apple (M1, M2, M3, M4 — usa l'accelerazione GPU Metal) sia sui Mac Intel (x86_64).

COSA SERVE
- macOS recente (Apple Silicon arm64 o Intel x86_64)
- Python 3.10 o più nuovo (https://www.python.org/downloads/macos/)
- Ollama per Mac (https://ollama.com/download): è il motore del cervello locale
- Connessione internet per la prima installazione

COME SI AVVIA
1. Estrai la cartella AlisAI-Mac dove vuoi (per esempio sulla Scrivania).
2. Apri il Terminale, scrivi:  cd   (con uno spazio), trascina dentro la cartella AlisAI-Mac e premi Invio.
3. Scrivi:  chmod +x avvia.command   e premi Invio (serve solo la prima volta).
4. Scrivi:  ./avvia.command   e premi Invio (oppure fai doppio clic su avvia.command).
   Se macOS avvisa che lo sviluppatore non è verificato: Impostazioni di Sistema > Privacy e sicurezza > "Apri comunque".
5. La prima volta installa le dipendenze (qualche minuto), poi apre da sola la configurazione guidata nel browser.
   Lascia aperta la finestra del Terminale mentre usi AlisAI.

NOTE
- Per chiudere AlisAI: premi Ctrl+C nella finestra del Terminale.
"@
  [IO.File]::WriteAllText("$cart\LEGGIMI-MAC.txt", $leggimi.Replace("`r`n", "`n"), $e)

& "$PSScriptRoot\firma_pacchetto.ps1" -Dest $cart -Versione $Versione | Out-Null
  if (Test-Path $Uscita) { Remove-Item $Uscita -Force }
  Compress-Archive -Path $cart -DestinationPath $Uscita -CompressionLevel Optimal
  Write-Host ("Creato pacchetto Mac: {0} ({1:N1} MB)" -f $Uscita, ((Get-Item $Uscita).Length / 1MB)) -ForegroundColor Green
} finally {
  Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
