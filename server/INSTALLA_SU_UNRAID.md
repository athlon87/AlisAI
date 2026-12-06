# AlisAI sul server Unraid

Copia i file sul server, per esempio in `/mnt/user/Docker/alisai/`. Dal PC li vedi in `\\192.168.1.10\Docker\alisai`.
Per aggiornarli dopo una modifica esegui `server\pubblica.ps1`, poi riavvia il container.

## 1. Token di Home Assistant
1. In Home Assistant clicca sul tuo profilo (in basso a sinistra) e apri la scheda **Sicurezza**.
2. In **Token di accesso a lunga durata** scegli **Crea token**, chiamalo "AlisAI" e copialo: ti servirà al passo 2.

## 2. Creare il container
In Unraid apri **Docker → Add Container** e attiva **Advanced View** in alto a destra. Compila così:

| Campo | Valore |
|---|---|
| Name | `alisai` |
| Repository | `python:3.12-slim` |
| Network Type | `Host` |
| Privileged | **On** (serve per comandare Docker, VM e array dell'host) |
| Extra Parameters | `--pid=host --runtime=nvidia --restart=unless-stopped` |
| Post Arguments | `sh /app/avvio.sh` |

Con **Add another Path, Port, Variable…** aggiungi:

| Tipo | Nome / Container | Valore / Host |
|---|---|---|
| Path | `/app` | `/mnt/user/Docker/alisai/` |
| Variable | `NVIDIA_VISIBLE_DEVICES` | `all` (oppure l'UUID della scheda video, che trovi nel plugin Nvidia Driver) |
| Variable | `NVIDIA_DRIVER_CAPABILITIES` | `all` |
| Variable | `TZ` | `Europe/Rome` |
| Variable | `HA_TOKEN` | il token del passo 1 |
| Variable | `ANTHROPIC_API_KEY` | la tua chiave di Claude (facoltativa) |

Premi **Apply**. Il **primo avvio richiede 5-10 minuti**, perché scarica circa 2 GB di librerie. Puoi seguirlo dall'icona del container, alla voce **Logs**. È pronto quando compare `avvio del server sulla porta 8765`.

## 3. Accesso dal telefono, anche fuori casa (Tailscale)
1. Nella console di Tailscale apri **DNS** e attiva **MagicDNS** e **HTTPS Certificates**.
2. Apri il terminale di Unraid (icona `>_` in alto) ed esegui:
   ```
   tailscale serve --bg 8765
   ```
3. Sul telefono, con Tailscale attivo, apri `https://<nome-del-server>.<nome-della-tua-tailnet>.ts.net`.
4. Inserisci il token: è nel file `\\192.168.1.10\Docker\alisai\dati\token.txt`, lo stesso salvato in `C:\AlisAI\.env`.
5. Dal menu del browser scegli **Aggiungi a schermata Home**: AlisAI diventa un'app.

L'HTTPS è necessario perché il browser del telefono permetta di usare il microfono.

## 4. Notifiche push
Installa l'app **Home Assistant** sul telefono e accedi. AlisAI trova da solo il servizio `notify.mobile_app_…` e da lì ti manda avvisi su dischi, parità, container fermi, nuovi dispositivi in rete e promemoria.

## 5. (Facoltativo) Cervello di riserva sul server
Ti serve se vuoi che AlisAI ragioni in locale anche quando il PC è spento:
1. Da **Apps** installa **Ollama** (`ollama/ollama`), con `--runtime=nvidia` e la porta `11434`.
2. Dalla console del container esegui `ollama pull qwen3:4b`.

Senza Ollama sul server, a PC spento AlisAI usa Claude, se la chiave è configurata.

## 6. Accendere il PC da remoto
AlisAI può accendere il PC con il comando «accendi il PC» (Wake-on-LAN). Perché funzioni:
- nel **BIOS** abilita *Wake on LAN* o *Power On by PCI-E*;
- in Windows apri **Gestione dispositivi → la tua scheda di rete → Risparmio energia** e abilita *Consenti al dispositivo di riattivare il computer* e *Solo pacchetto magic*;
- disattiva l'*Avvio rapido* di Windows (Opzioni risparmio energia).
