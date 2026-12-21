# Costruisce il pacchetto Docker universale "AlisAI 2.0.1b" (per NAS Unraid/Synology, VM Linux, Docker Desktop) pronto da avviare con `docker compose up -d`.
# Uso:  powershell -ExecutionPolicy Bypass -File server\costruisci_docker.ps1 [-Versione 2.0.1b]
param([string]$Dest = "$env:TEMP\alisai_docker_$([guid]::NewGuid().ToString('N').Substring(0,8))\AlisAI-Docker", [string]$Zip = "$env:USERPROFILE\Desktop\AlisAI-2.0.1b-Docker.zip", [string]$Versione = "2.0.1b")
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$src = Split-Path -Parent $PSScriptRoot
$e = New-Object Text.UTF8Encoding($false)

# Partiamo dalla base pulita (testi neutri, senza dati personali)
powershell -ExecutionPolicy Bypass -File "$PSScriptRoot\costruisci_beta.ps1" -Dest $Dest -Versione $Versione | Out-Null

# Rimuoviamo i file specifici di Windows standalone
Remove-Item "$Dest\runtime" -Recurse -Force -ErrorAction SilentlyContinue
foreach ($f in "INSTALLA.cmd", "INSTALLA.ps1", "AVVIA.cmd", "requirements-standalone.txt") {
    Remove-Item "$Dest\$f" -Force -ErrorAction SilentlyContinue
}

# Ripristiniamo nel template HTML l'etichetta SERVER predefinita per il contenitore Docker
$idx = "$Dest\alisai\web\index.html"
$h = [IO.File]::ReadAllText($idx, $e)
$h = $h.Replace('<span id="srv-name">QUESTO PC</span>', '<span id="srv-name">SERVER</span>')
$h = $h.Replace('<span id="l-srv" class="led">PC</span><span id="l-pc" class="led off" style="display:none">PC</span>', '<span id="l-srv" class="led">SERVER</span><span id="l-pc" class="led off">PC</span>')
$h = $h.Replace('data-t="t-srv">PC</button>', 'data-t="t-srv">SERVER</button>')
[IO.File]::WriteAllText($idx, $h, $e)

# Copiamo i requisiti server e avvio.sh (con fine riga Unix LF)
Copy-Item "$PSScriptRoot\requirements-server.txt" "$Dest\requirements-server.txt" -Force
$sh = (Get-Content "$PSScriptRoot\avvio.sh" -Raw) -replace "`r`n", "`n"
[IO.File]::WriteAllText("$Dest\avvio.sh", $sh, $e)

# Configurazione pulita per Docker (avvia il wizard al primo accesso)
$cfgDocker = @"
# AlisAI — Configurazione Docker (Server / NAS / VM)
nome_utente: ""
primo_avvio: si
standalone: no

server:
  nome: "SERVER"
  porta: 8765

cervello:
  modalita: ibrido
  ollama_server_url: "http://ollama:11434"
  ollama_server_modello: "qwen3:8b"
  ollama_server_ragionamento: no
  cpu_attiva: no
  claude_modello: "claude-sonnet-4-6"
  claude_uso: chiedi
  claude_privacy: si

voce:
  whisper_modello: "small"
  whisper_device: "auto"
  whisper_compute: "int8"
  tts: "kokoro"
  kokoro_voce: "if_sara"

home_assistant:
  url: ""

palestra:
  attiva: no   # l'allenamento notturno si accende dalle Impostazioni se lo vuoi
"@ -replace "`r`n", "`n"
[IO.File]::WriteAllText("$Dest\config.yaml", $cfgDocker, $e)

$dockerfile = @"
FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends nmap iputils-ping util-linux procps catdoc && rm -rf /var/lib/apt/lists/*
COPY requirements-server.txt /app/
RUN python -m venv /app/.venv && /app/.venv/bin/pip install --no-cache-dir -U pip && /app/.venv/bin/pip install --no-cache-dir -r /app/requirements-server.txt
COPY . /app/
RUN chmod +x /app/avvio.sh
EXPOSE 8765
CMD ["/bin/sh", "/app/avvio.sh"]
"@ -replace "`r`n", "`n"
[IO.File]::WriteAllText("$Dest\Dockerfile", $dockerfile, $e)

$compose = @"
services:
  alisai:
    image: python:3.12-slim
    container_name: alisai
    restart: unless-stopped
    working_dir: /app
    command: ["/bin/sh", "/app/avvio.sh"]
    ports:
      - "127.0.0.1:8765:8765"   # solo questo computer. Per usarla da altri dispositivi usa una VPN (Tailscale, WireGuard): NON aprire la porta su internet
    volumes:
      - ./:/app
    environment:
      - TZ=Europe/Rome
    depends_on:
      - ollama

  ollama:
    image: ollama/ollama:latest
    container_name: alisai-ollama
    restart: unless-stopped
    ports:
      - "127.0.0.1:11434:11434"   # Ollama non ha password: mai esporlo alla rete
    volumes:
      - ./dati/modelli_ollama:/root/.ollama
"@ -replace "`r`n", "`n"
[IO.File]::WriteAllText("$Dest\docker-compose.yml", $compose, $e)

$leggimi = @"
============================================================
  AlisAI $Versione — Versione Docker (Server / NAS / VM)
  Autore: DannyDanno — © 2026
============================================================

COME AVVIARLA CON DOCKER COMPOSE
1. Estrai questa cartella sul tuo server, NAS (Unraid, Synology, QNAP, TrueNAS) o VM Linux.
2. Entra nella cartella da terminale e lancia:
     docker compose up -d
3. Apri il browser su:
     http://127.0.0.1:8765   (dallo stesso computer)
   La prima volta partirà la procedura guidata (Wizard); la chiave di accesso viene salvata in `dati/token.txt`.
4. Per sicurezza la porta è aperta SOLO sul computer che ospita il contenitore (127.0.0.1). Per usarla da un altro dispositivo
   entra con una VPN (Tailscale, WireGuard) oppure, solo dentro la tua rete di casa e a tuo rischio, cambia in docker-compose.yml
   "127.0.0.1:8765:8765" in "8765:8765". Non aprire mai la porta sul router: Ollama (11434) non ha password.

USO SU UNRAID
Puoi usare `docker compose up -d` oppure montare questa cartella in un contenitore `python:3.12-slim` con comando `/bin/sh /app/avvio.sh` e porta `8765`.
"@ -replace "`r`n", "`n"
[IO.File]::WriteAllText("$Dest\LEGGIMI.txt", $leggimi, $e)

& "$PSScriptRoot\firma_pacchetto.ps1" -Dest $Dest -Versione $Versione | Out-Null
if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path $Dest -DestinationPath $Zip -Force
Write-Host "Creato pacchetto Docker: $Zip ($([math]::Round((Get-Item $Zip).Length / 1MB, 1)) MB)" -ForegroundColor Green
