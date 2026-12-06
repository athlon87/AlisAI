<#
Compone il link con cui il telefono (o un altro dispositivo tuo) entra nelle Impostazioni di Alisa da fuori casa, passando da Tailscale.

Cosa fa:
  - si collega al server con la chiave SSH gia' usata per l'amministrazione (non chiede e non salva password)
  - legge dal contenitore di Alisa il token dell'app e il token del proprietario (da variabile d'ambiente o dai file in dati/)
  - compone il link e lo copia negli appunti: NON lo mostra a schermo e non lo scrive su file
  - dopo 60 secondi pulisce gli appunti

Uso (PowerShell, dalla radice del progetto):
  powershell -ExecutionPolicy Bypass -File server\link_impostazioni_telefono.ps1
  powershell -ExecutionPolicy Bypass -File server\link_impostazioni_telefono.ps1 -Prova          (controlla soltanto che i token esistano)
  powershell -ExecutionPolicy Bypass -File server\link_impostazioni_telefono.ps1 -InviaA nome-del-telefono   (invia il link al telefono con Taildrop)

Il link contiene i tuoi token: usalo solo sui tuoi dispositivi e non condividerlo. Per togliere un dispositivo: nell'app, "Esci da questo dispositivo".
#>
param(
    [switch]$Prova,
    [string]$InviaA = "",
    [switch]$Qr,
    [string]$Server = "",
    [string]$Chiave = "",
    [string]$Indirizzo = ""
)
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "_locale.ps1")   # valori di questa installazione: server\locale.ps1
if (-not $Server) { $Server = "root@$AlisaiServer" }
if (-not $Chiave) { $Chiave = $AlisaiChiave }
if (-not $Indirizzo) { $Indirizzo = $AlisaiIndirizzo }
if (-not $Indirizzo) { Write-Host "Manca l'indirizzo pubblico di AlisAI (AlisaiIndirizzo in server\locale.ps1)." -ForegroundColor Red; exit 1 }
$OutputEncoding = New-Object System.Text.UTF8Encoding($false)   # senza BOM: lo script remoto parte pulito

if (-not (Test-Path $Chiave)) { Write-Host "Non trovo la chiave SSH: $Chiave" -ForegroundColor Red; exit 1 }

# Script che gira DENTRO il contenitore di Alisa. In modalita' prova stampa solo se i token esistono, mai i valori.
$remoto = @'
T="${ALISAI_TOKEN:-}"; [ -n "$T" ] || T="$(cat /app/dati/token.txt 2>/dev/null)"
A="${ALISAI_ADMIN_TOKEN:-}"; [ -n "$A" ] || A="$(cat /app/dati/token_admin.txt 2>/dev/null)"
if [ "$1" = "prova" ]; then
  [ -n "$T" ] && echo "token app: trovato" || echo "token app: MANCA"
  [ -n "$A" ] && echo "token proprietario: trovato" || echo "token proprietario: MANCA"
else
  printf '%s\n%s\n' "$T" "$A"
fi
'@ -replace "`r`n", "`n"

$modo = if ($Prova) { "prova" } else { "leggi" }
$opzioni = @("-i", $Chiave, "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8")
$uscita = $remoto | ssh @opzioni $Server "tr -d '\r' | sed '1s/^\xEF\xBB\xBF//' | docker exec -i alisai sh -s -- $modo"
if ($LASTEXITCODE -ne 0) { Write-Host "Non riesco a leggere dal server (SSH o contenitore fermo)." -ForegroundColor Red; exit 1 }

if ($Prova) {
    $uscita | ForEach-Object { Write-Host $_ }
    exit 0
}

$righe = @($uscita)
$t = if ($righe.Count -ge 1) { "$($righe[0])".Trim() } else { "" }
$a = if ($righe.Count -ge 2) { "$($righe[1])".Trim() } else { "" }
if (-not $t -or -not $a) {
    Write-Host "Manca un token (usa -Prova per vedere quale). Non compongo il link." -ForegroundColor Red
    exit 1
}

$link = "$Indirizzo/#token=$([uri]::EscapeDataString($t))&admin=$([uri]::EscapeDataString($a))&imp=1"
$t = $null; $a = $null; $righe = $null; $uscita = $null

if ($Qr) {
    # codice QR da inquadrare con la fotocamera del telefono: l'immagine sta in una cartella temporanea e si cancella dopo 90 secondi
    $py = Join-Path (Split-Path -Parent $PSScriptRoot) ".venv\Scripts\python.exe"
    $cartella = Join-Path $env:TEMP ("alisa_" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $cartella | Out-Null
    $png = Join-Path $cartella "qr.png"
    try {
        $link | & $py -I -c "import sys,segno; segno.make(sys.stdin.read().strip(), error='m').save(sys.argv[1], scale=10, border=4)" $png
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path $png)) { Write-Host "Non riesco a creare il QR." -ForegroundColor Red; exit 1 }
        Start-Process $png
        Write-Host "QR aperto: inquadralo con la fotocamera del telefono e tocca il link. Si cancella tra 90 secondi." -ForegroundColor Green
        Start-Sleep -Seconds 90
    } finally { Remove-Item -Recurse -Force $cartella -ErrorAction SilentlyContinue }
    $link = $null; exit 0
}
if ($InviaA) {
    $tailscale = (Get-Command tailscale -ErrorAction SilentlyContinue).Source
    if (-not $tailscale) { $tailscale = "C:\Program Files\Tailscale\tailscale.exe" }
    if (-not (Test-Path $tailscale)) { Write-Host "Non trovo tailscale.exe: copio il link negli appunti." -ForegroundColor Yellow; $InviaA = "" }
}
if ($InviaA) {
    $cartella = Join-Path $env:TEMP ("alisa_" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $cartella | Out-Null
    $file = Join-Path $cartella "apri-impostazioni-alisa.txt"
    try {
        [IO.File]::WriteAllText($file, $link + "`n")
        & $tailscale file cp $file "${InviaA}:"
        if ($LASTEXITCODE -eq 0) { Write-Host "Inviato a $InviaA con Taildrop: aprilo dall'app Tailscale del telefono." -ForegroundColor Green }
        else { Write-Host "Taildrop non e' riuscito: controlla il nome del dispositivo (tailscale status) e che il telefono sia acceso." -ForegroundColor Red }
    } finally {
        Remove-Item -Recurse -Force $cartella -ErrorAction SilentlyContinue
    }
} else {
    Set-Clipboard -Value $link
    Write-Host "Link copiato negli appunti (non lo mostro a schermo)." -ForegroundColor Green
    Write-Host "Mandalo al telefono in un modo che consideri sicuro e aprilo nel browser. Pulisco gli appunti tra 60 secondi (Ctrl+C per farlo subito)."
    try { Start-Sleep -Seconds 60 } finally {
        try { if ((Get-Clipboard -Raw) -and ((Get-Clipboard -Raw).Trim() -eq $link)) { Set-Clipboard -Value " " } } catch { }
    }
}
$link = $null
