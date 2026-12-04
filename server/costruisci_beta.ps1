# Costruisce la cartella "AlisAI 1.7b" (versione per un solo PC Windows, senza Unraid) pronta da dare a un amico.
# Uso:  powershell -File server\costruisci_beta.ps1 -Dest "$env:USERPROFILE\Desktop\AlisAI-1.7b" [-Versione 1.7b]
param([string]$Dest = "$env:USERPROFILE\Desktop\AlisAI-1.7b", [string]$SegnalaUrl = "", [string]$SegnalaChiave = "", [string]$Versione = "1.7b")
$ErrorActionPreference = "Stop"
$src = Split-Path -Parent $PSScriptRoot
$e = New-Object Text.UTF8Encoding($false)
if (Test-Path $Dest) { Get-ChildItem $Dest -Force | Where-Object { $_.Name -ne ".venv" } | Remove-Item -Recurse -Force }
New-Item -ItemType Directory -Force $Dest, "$Dest\skills", "$Dest\voci", "$Dest\dati\kokoro" | Out-Null

# codice (senza cache, senza programmi che servono solo alla casa di Tommaso)
robocopy "$src\alisai" "$Dest\alisai" /E /XD __pycache__ /XF *.pyc /NFL /NDL /NJH /NJS | Out-Null
foreach ($f in "client.py", "app.py", "ui.py", "ricevitore.py") { Remove-Item "$Dest\alisai\$f" -Force -ErrorAction SilentlyContinue }
Remove-Item "$Dest\alisai\web\avatar\video" -Recurse -Force -ErrorAction SilentlyContinue

# file di configurazione e avvio della versione standalone
Copy-Item "$src\server\standalone\*" $Dest -Force
Copy-Item "$src\skills\esempio_lancia_dado.py" "$Dest\skills" -Force
# librerie Microsoft Visual C++ (le stesse di Windows, firmate): vanno accanto a python.exe, così non serve installare nulla nel sistema
New-Item -ItemType Directory -Force "$Dest\runtime" | Out-Null
foreach ($n in "msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "concrt140.dll") {
  $p = Join-Path $env:SystemRoot "System32\$n"
  if (-not (Test-Path $p)) { continue }
  $s = Get-AuthenticodeSignature $p
  if ($s.Status -ne "Valid" -or $s.SignerCertificate.Subject -notmatch "Microsoft") { throw "$n in System32 non ha la firma Microsoft attesa: non lo metto nel pacchetto." }
  Copy-Item $p "$Dest\runtime" -Force
}
if (-not (Test-Path "$Dest\runtime\msvcp140.dll")) { throw "msvcp140.dll non trovata in System32: installa il runtime Visual C++ su questo PC prima di costruire." }
# le voci (Kokoro, Piper) NON si portano nel pacchetto: le scarica la procedura guidata se l'utente le sceglie (alisai\componenti.py)
Set-Content "$Dest\VERSIONE.txt" -Encoding utf8 "AlisAI $Versione ($(Get-Date -Format yyyy-MM-dd))"
# segnalazioni anonime: indirizzo e chiave del server di Tommaso (il consenso resta SPENTO finche' chi usa AlisAI non lo accende in Impostazioni -> Segnalazioni)
if ($SegnalaUrl -and $SegnalaChiave) { [IO.File]::WriteAllText("$Dest\dati\config_utente.yaml", "segnala:`n  url: $SegnalaUrl`n  chiave: $SegnalaChiave`n  consenso: no`n", $e) }

# domande rapide adatte a un PC singolo
$idx = "$Dest\alisai\web\index.html"; $h = [IO.File]::ReadAllText($idx, $e)
$h = [regex]::Replace($h, 'const DOMANDE0 = \[.*?\];', 'const DOMANDE0 = ["Che tempo fa domani?", "Che ore sono?", "Raccontami una battuta", "Ricordami di bere tra un''ora", "Cerca le ultime notizie", "Spiegami una curiosità"];', 'Singleline')
foreach ($par in @(@("ALISAI  v5.0", "ALISAI  $Versione"), @("collegamento al nucleo SERVER", "collegamento al nucleo locale"), @('<span id="srv-name">SERVER</span>', '<span id="srv-name">QUESTO PC</span>'), @('<span id="l-srv" class="led">SERVER</span><span id="l-pc" class="led off">PC</span>', '<span id="l-srv" class="led">PC</span><span id="l-pc" class="led off" style="display:none">PC</span>'), @('data-t="t-srv">SERVER</button>', 'data-t="t-srv">PC</button>'), @("CPU SERVER ·", "PROCESSORE ·"), @('|| "Xeon"', '|| "Processore"'), @("TERMINALE · SERVER", "TERMINALE"))) { $h = $h.Replace($par[0], $par[1]) }
[IO.File]::WriteAllText($idx, $h, $e)

# testi che nominano l'hardware o le persone di casa di Tommaso: nella beta diventano neutri (le funzioni restano, attivabili dalle Impostazioni)
function Sostituisci($rel, $coppie) {
  if ($coppie[0] -is [string]) { $coppie = @(, $coppie) }   # una sola coppia: PowerShell la «srotola» e si sostituirebbero singole lettere
  $p = "$Dest\alisai\$rel"; $t = [IO.File]::ReadAllText($p, $e)
  foreach ($c in $coppie) { if (-not $t.Contains($c[0])) { Write-Host "ATTENZIONE: in $rel non trovo: $($c[0])" -ForegroundColor Yellow } else { $t = $t.Replace($c[0], $c[1]) } }
  [IO.File]::WriteAllText($p, $t, $e)
}
Sostituisci "modelli.py" @(
  @("Ideale per la 1050 Ti e per lo Xeon.", "Ideale per schede video piccole (4-6 GB) o per il solo processore."),
  @("Perfetto per la 4070 Ti.", "Perfetto per schede video da 8-12 GB."),
  @("La scelta migliore per la 4070 Ti (12 GB)", "La scelta migliore per una scheda da 12 GB"),
  @(" (già in uso sullo Xeon)", ""),
  @("per la 4070 Ti.", "per una scheda da 12 GB."),
  @("Server (1050 Ti)", "Scheda secondaria"),
  @("Xeon CPU del server", "Processore"),
  @("non è sullo Xeon:", "non è sul processore:"),
  @("Xeon: {m}", "Processore: {m}")
)
Sostituisci "web\modelli.js" @(
  @("Lo Xeon resta a 8192 al massimo.", "Il processore resta a 8192 al massimo."),
  @('u.id === "cpu" ? "Xeon"', 'u.id === "cpu" ? "Processore"'),
  @("Server e Xeon insieme", "Tutte le unità insieme")
)
Sostituisci "impostazioni.py" @(
  @("della seconda persona (Giada)", "della seconda persona"),
  @("(di solito Giada)", ""),
  @("tua e di Giada", "tua e della seconda persona"),
  @(" (vedi server/DISCORD.md)", ""),
  @('"discord.utente2_nome": "Giada"', '"discord.utente2_nome": "Ospite"'),
  @('"rebrain.alias": "Tommy=Tommaso;Tom=Tommaso;Nome=Tommaso"', '"rebrain.alias": ""'),
  @("nel formato Tommy=Tommaso;Tom=Tommaso.", "nel formato Soprannome=Nome;Altro=Nome.")
)
Sostituisci "rebrain.py" @(
  @('"alias": "Tommy=Tommaso;Tom=Tommaso;Nome=Tommaso"', '"alias": ""'),
  @("(Tommy, Tom…) tornano al nome vero: impostazione «alias» (Tommy=Tommaso;…)", "tornano al nome vero: impostazione «alias» (Soprannome=Nome;…)")
)
Sostituisci "mente.py" @(
  @("La compagna di {nome} si chiama Giada", "Un'amica di {nome} si chiama Marta")
)
Sostituisci "salute.py" @(
  @("Su Unraid, scheda Docker: avvia il contenitore giusto (ollama / ollama-cpu).", "Riavvia AlisAI: il motore si riavvia da solo."),
  @("del server (1050 Ti)", "della scheda secondaria"), @("sul processore (Xeon)", "sul processore"),
  @("la condivisione del NAS sia attiva su Unraid.", "la condivisione del NAS sia attiva."), @("la condivisione su Unraid.", "la condivisione."),
  @("Controlla su Unraid che la VM Home Assistant sia accesa.", "Controlla che Home Assistant sia acceso."), @("Avvia n8n su Unraid (server/N8N.md).", "Avvia n8n."),
  @("Motore IA Xeon", "Motore IA processore"), @("Ollama Xeon", "Ollama processore")
)
Sostituisci "diario.py" @(
  @("Ollama Xeon", "Ollama processore"), @("sul processore del server (Xeon)", "sul processore"), @("della scheda video del server (1050 Ti)", "della scheda video secondaria"),
  @("Su Unraid, scheda Docker: avvia il contenitore ollama-cpu (o riavvia AlisAI).", "Riavvia AlisAI."),
  @("Su Unraid, scheda Docker: avvia il contenitore ollama; se è già acceso aspetta un minuto e riprova.", "Riavvia AlisAI; se è già acceso aspetta un minuto e riprova."),
  @("Controlla su Unraid che la VM sia accesa;", "Controlla che Home Assistant sia acceso;"), @("Avvia n8n su Unraid (server/N8N.md) e", "Avvia n8n e"),
  @("Controlla su Unraid che la condivisione", "Controlla che la condivisione"), @("Controlla Unraid; l'avviso è già arrivato anche su Telegram.", "Controlla il programma; l'avviso è già arrivato anche su Telegram.")
)
Sostituisci "web\index.html" @(
  @("e il server Unraid.", "e l'eventuale server di casa."), @("shell dell'host Unraid · da qui puoi usare anche ssh", "shell del computer"),
  @("rete, casa, PC in uso, server Unraid, Alisa", "rete, casa, PC in uso, Alisa"), @('["sez:server", "Solo server Unraid", "dischi, Docker, schede, notifiche", []], ', ""),
  @("capire meglio te e Giada.", "capire meglio te.")
)

# PULIZIA FINALE: nel pacchetto non deve restare NESSUN nome, hardware o indirizzo di casa (nemmeno in commenti/docstring).
# Vale per Portable, Docker e Mac (tutti passano da qui). Solo la firma dell'autore (DannyDanno) resta, per scelta.
$scrub = @(
  @('DannyDanno', '@@AUTORE@@'),
  @('Path(r"C:\AlisAI")', 'Path.home()'), @('r"C:\AlisAI"', 'str(Path.home())'), @('C:\AlisAI', '<cartella-utente>'),
  @('GiadaRossi', 'Ospite'), @('Giada', 'Ospite'), @('GIADA', 'OSPITE'), @('giada', 'ospite'), @('Giada', 'Ospite'),
  @('Tommaso', 'Utente'), @('TOMMASO', 'UTENTE'), @('tommaso', 'utente'),
  @('Tommy', 'Soprannome'), @('TOMMY', 'UTENTE'), @('Tom', 'Archivio'), @('TOM', 'ARCHIVIO'), @('tom', 'archivio'),
  @('tuo_bot_bot', 'tuo_bot'), @('tuo_bot', 'tuo_bot'),
  @('Mario_99', 'Mario'), @('Nimriel', 'Mario'),
  @('RTX 3080', 'scheda video'), @('3080', 'scheda video'), @('4070 Ti', 'scheda video'), @('1050 Ti', 'scheda video'),
  @('Xeon', 'processore'), @('SERVER', 'LOCALE'), @('Server', 'Locale'), @('server', 'locale'),
  @('UNRAID', 'SERVER'), @('Unraid', 'server'),
  @('tua-tailnet', 'esempio'), @('utente', 'utente'),
  @('Jarvis', 'AlisAI'), @('JARVIS', 'ALISAI'), @('jarvis', 'alisai')
)
# riferimenti a marchi altrui (non devono comparire nel pacchetto pubblico): testo neutro
$scrub = @(
  @('un reattore ARC come quello di Iron Man', 'un reattore ARC'), @('Un reattore ARC come quello di Iron Man', 'Un reattore ARC'),
  @('stile J.A.R.V.I.S.', 'luminoso'), @('J.A.R.V.I.S.', 'AlisAI'), @('Tony Stark', 'AlisAI'), @('Iron Man', 'AlisAI')
) + $scrub
$est = @('.py', '.js', '.html', '.json', '.md', '.txt', '.yaml', '.yml', '.ps1', '.cmd', '.css')
Get-ChildItem $Dest -Recurse -File | Where-Object { $est -contains $_.Extension.ToLower() -and $_.FullName -notmatch '\\vendor\\|\\python\\|\\ollama\\|\\runtime\\' } | ForEach-Object {
  $t0 = [IO.File]::ReadAllText($_.FullName, $e); $t = $t0
  foreach ($c in $scrub) { $t = $t.Replace($c[0], $c[1]) }
  $t = $t.Replace('@@AUTORE@@', 'DannyDanno')
  $t = [regex]::Replace($t, '192\.168\.1\.(2|192)\b', '192.168.1.50')
  if ($t -ne $t0) { [IO.File]::WriteAllText($_.FullName, $t, $e) }
}
# controllo: se resta qualcosa, lo dice
$resto = Get-ChildItem $Dest -Recurse -File | Where-Object { $est -contains $_.Extension.ToLower() -and $_.FullName -notmatch '\\vendor\\|\\python\\|\\ollama\\|\\runtime\\' } |
  Select-String -CaseSensitive -Pattern 'Tommaso|Tommy(?!Tom)|(?<!Tommy)Tom|Giada|Rossi|RTX 3080|4070 Ti|1050 Ti|Xeon|Unraid|Server|192\.168\.1\.(2|192)\b|tail99|tuo_bot' -List
if ($resto) { Write-Host "ATTENZIONE: restano nomi privati in:" -ForegroundColor Yellow; $resto | ForEach-Object { Write-Host "  $($_.Path):$($_.LineNumber): $($_.Line.Trim())" } }

# CONTROLLO FINALE (blocca la costruzione): marchi altrui. Nel pacchetto non deve restare nessun riferimento a Jarvis, Tony Stark, Iron Man.
# La firma dell'autore (DannyDanno) e' l'unica eccezione ammessa e non contiene questi termini.
$marchi = Get-ChildItem $Dest -Recurse -File | Where-Object { $_.FullName -notmatch '\\vendor\\|\\python\\|\\ollama\\|\\runtime\\|\\\.venv\\' } |
  Select-String -Pattern 'j\.?a\.?r\.?v\.?i\.?s\b|tony\s+stark|iron\s*man' -List
if ($marchi) { $marchi | ForEach-Object { Write-Host "  MARCHIO: $($_.Path):$($_.LineNumber)" -ForegroundColor Red }; throw "Nel pacchetto restano riferimenti a Jarvis / Tony Stark / Iron Man (vedi sopra): costruzione fermata." }

& "$PSScriptRoot\firma_pacchetto.ps1" -Dest $Dest -Versione $Versione | Out-Null
Write-Host "Cartella pronta: $Dest"