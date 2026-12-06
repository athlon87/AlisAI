#!/bin/bash
# Avvia n8n (automazioni) in Docker sul server Unraid, SOLO nella rete di casa.
#   - la porta è legata all'indirizzo LAN del server (non a 0.0.0.0, nessun port-forward sul router)
#   - telemetria, controllo aggiornamenti e banner di n8n spenti: non chiama servizi esterni da solo
#   - dati su SSD: /mnt/cache/appdata/n8n (non sull'array, che resta a riposo)
# Uso (dal server o via ssh):   bash n8n_avvia.sh            avvia, se non c'è già
#                               bash n8n_avvia.sh --ricrea   rifà il contenitore (i dati restano nel volume)
set -e
IP="${N8N_IP:-$(ip route get 1.1.1.1 | awk '{for(i=1;i<=NF;i++) if($i=="src") print $(i+1)}')}"          # indirizzo LAN di Unraid
PORTA="${N8N_PORTA:-5678}"
DATI="${N8N_DATI:-/mnt/cache/appdata/n8n}"
NOME=n8n

if docker ps -a --format '{{.Names}}' | grep -qx "$NOME"; then
  if [ "$1" = "--ricrea" ]; then
    docker rm -f "$NOME" >/dev/null
  else
    echo "Il contenitore $NOME esiste già: $(docker ps -a --filter name=^$NOME\$ --format '{{.Status}}'). Usa --ricrea per rifarlo."
    docker start "$NOME" >/dev/null 2>&1 || true
    exit 0
  fi
fi

mkdir -p "$DATI"
chown -R 1000:1000 "$DATI"   # n8n gira come utente "node" (uid 1000)

docker run -d --name "$NOME" --restart unless-stopped \
  -p "$IP:$PORTA:5678" \
  -v "$DATI:/home/node/.n8n" \
  -e TZ=Europe/Rome -e GENERIC_TIMEZONE=Europe/Rome \
  -e N8N_HOST="$IP" -e N8N_PORT=5678 -e N8N_PROTOCOL=http \
  -e WEBHOOK_URL="http://$IP:$PORTA/" \
  -e N8N_SECURE_COOKIE=false \
  -e N8N_DIAGNOSTICS_ENABLED=false \
  -e N8N_VERSION_NOTIFICATIONS_ENABLED=false \
  -e N8N_PERSONALIZATION_ENABLED=false \
  -e N8N_HIRING_BANNER_ENABLED=false \
  -e N8N_TEMPLATES_ENABLED=false \
  -e EXECUTIONS_DATA_PRUNE=true -e EXECUTIONS_DATA_MAX_AGE=168 \
  docker.n8n.io/n8nio/n8n:latest

echo "n8n avviato: http://$IP:$PORTA  (alla prima apertura crea l'account proprietario)"
echo "Verifica che NON sia raggiungibile da fuori casa: nessuna regola sul router per la porta $PORTA."
