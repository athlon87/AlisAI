# Valori di QUESTA installazione (indirizzo del server, chiave SSH, persone di casa).
# Non stanno nel repository: si scrivono in server\locale.ps1 (parti da server\locale.ps1.example)
# oppure nelle variabili d'ambiente ALISAI_SERVER, ALISAI_CHIAVE, ALISAI_INDIRIZZO.
# Gli altri script lo caricano con:  . (Join-Path $PSScriptRoot "_locale.ps1")
$AlisaiServer = $env:ALISAI_SERVER          # indirizzo del server nella rete di casa, es. 192.168.1.10
$AlisaiChiave = $env:ALISAI_CHIAVE          # chiave SSH privata per entrare nel server
$AlisaiIndirizzo = $env:ALISAI_INDIRIZZO    # indirizzo di AlisAI da fuori casa (Tailscale o simile), se lo usi
$AlisaiPersone = @()                        # persone di casa per i file di avvio: la prima e' il proprietario
$locale = Join-Path $PSScriptRoot "locale.ps1"
if (Test-Path $locale) { . $locale }
if (-not $AlisaiServer) { throw "Manca l'indirizzo del server: copia server\locale.ps1.example in server\locale.ps1 e scrivilo li'." }
if (-not $AlisaiChiave) { $AlisaiChiave = Join-Path $env:USERPROFILE ".ssh\id_ed25519" }
