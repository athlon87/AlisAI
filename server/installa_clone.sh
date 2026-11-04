#!/bin/sh
# Installa il motore di clonazione vocale (XTTS-v2, su CPU) in un ambiente isolato dentro il container alisai.
# Uso: docker exec -d alisai sh /app/server/installa_clone.sh   (log: /app/dati/clone_install.log)
set -e
cd /app/dati
LOG=/app/dati/clone_install.log
exec >> "$LOG" 2>&1
echo "=== $(date) inizio installazione clonazione vocale"
[ -d clone_venv ] || python3 -m venv clone_venv
. clone_venv/bin/activate
pip install --quiet --upgrade pip
pip install --quiet torch torchaudio --index-url https://download.pytorch.org/whl/cpu
pip install --quiet coqui-tts huggingface_hub
python - <<'PY'
from huggingface_hub import snapshot_download
p = snapshot_download("coqui/XTTS-v2", local_dir="/app/dati/clone_modelli/xtts_v2",
                      allow_patterns=["config.json", "vocab.json", "model.pth", "dvae.pth", "mel_stats.pth", "speakers_xtts.pth"])
print("modello scaricato in", p)
PY
echo "=== $(date) installazione completata"
touch /app/dati/clone_venv/.pronto
