#!/bin/sh
# Avvio di AlisAI nel container (immagine python:3.12-slim).
# La prima volta installa tutto in /app/.venv (persistente): ci vogliono alcuni minuti.
set -e
cd /app
export DEBIAN_FRONTEND=noninteractive

# libopus0: senza, la voce su Discord non si sente e non si capisce (OpusNotLoaded). Il container la perde se e' ricreato
if ! command -v nmap >/dev/null 2>&1 || ! command -v catdoc >/dev/null 2>&1 || ! command -v curl >/dev/null 2>&1 || ! ls /usr/lib/x86_64-linux-gnu/libopus.so.0 >/dev/null 2>&1; then
  echo "[alisai] installo gli strumenti di sistema (nmap, ping, catdoc, curl, libopus0)..."
  apt-get update -qq || true
  apt-get install -y -qq --no-install-recommends nmap iputils-ping util-linux procps catdoc curl libopus0 >/dev/null \
    || echo "[alisai] strumenti di sistema non installati (manca la rete?): parto lo stesso e riprovo al prossimo avvio"
fi

# le librerie si reinstallano solo se cambia il CONTENUTO dei requisiti (non la data: la pubblicazione la aggiorna sempre) e con «python -m pip»
# (gli script in .venv/bin sul disco condiviso possono perdere il permesso di esecuzione)
REQ_HASH=$(md5sum requirements-server.txt | cut -d' ' -f1)
if [ ! -x .venv/bin/python ] || [ "$(cat .venv/.req 2>/dev/null)" != "$REQ_HASH" ]; then
  echo "[alisai] installo le librerie Python..."
  [ -x .venv/bin/python ] || python -m venv .venv
  .venv/bin/python -m pip install -q --upgrade pip
  .venv/bin/python -m pip install -q -r requirements-server.txt
  echo "$REQ_HASH" > .venv/.req
  touch .venv/.ok
fi

# librerie CUDA per Whisper sulla GPU
NV=$(.venv/bin/python -c "import nvidia.cublas as a, nvidia.cudnn as b; print(a.__path__[0] + '/lib:' + b.__path__[0] + '/lib')" 2>/dev/null || true)
export LD_LIBRARY_PATH="$NV:${LD_LIBRARY_PATH:-}"
export HF_HOME=/app/dati/hf
export HF_HUB_DISABLE_SYMLINKS_WARNING=1

echo "[alisai] avvio del server sulla porta 8765"
exec .venv/bin/python -m alisai.server
