<#
Controllo di emergenza del server tramite il KVM GL.iNet (GLKVM, Comet).

La password NON sta in questo file ne' nel repository: si scrive una sola volta con -Configura e resta cifrata da Windows
(solo il tuo utente, su questo PC, puo' riaprirla) in %USERPROFILE%\.alisai\kvm.cred.xml. Il certificato del KVM e' autofirmato:
non si disattiva il controllo, si riconosce il SUO certificato con l'impronta (salvata in kvm.json) e si rifiuta qualsiasi altro.

Uso (PowerShell, dalla radice del progetto):
  powershell -ExecutionPolicy Bypass -File server\kvm_server.ps1 -Configura        (una volta: indirizzo, utente, password)
  powershell -ExecutionPolicy Bypass -File server\kvm_server.ps1 -Azione Stato      (sola lettura: il server e' acceso o spento?)
  powershell -ExecutionPolicy Bypass -File server\kvm_server.ps1 -Azione Spegni -Conferma SI       (spegnimento FORZATO, come tenere premuto il tasto)
  powershell -ExecutionPolicy Bypass -File server\kvm_server.ps1 -Azione Accendi -Conferma SI
  powershell -ExecutionPolicy Bypass -File server\kvm_server.ps1 -Azione Riavvia -Conferma SI     (forzato + riaccensione dopo 15 secondi)

Regola per gli agenti: Spegni, Accendi e Riavvia solo dopo un "si" scritto in chat dall'utente per QUELLA azione, e solo se il server non
risponde da piu' di 10 minuti (ping e SSH). Lo spegnimento forzato puo' lasciare il controllo parita' da rifare. Mai in cicli o in automatico.
#>
param(
    [switch]$Configura,
    [ValidateSet("Stato", "Spegni", "Accendi", "Riavvia")][string]$Azione = "Stato",
    [string]$Conferma = ""
)
$ErrorActionPreference = "Stop"
$cartella = Join-Path $env:USERPROFILE ".alisai"
$fileCred = Join-Path $cartella "kvm.cred.xml"
$fileCfg = Join-Path $cartella "kvm.json"

Add-Type @"
using System.Net.Security;
using System.Security.Cryptography.X509Certificates;
public static class PinKvm {
    public static string Impronta = "";
    public static bool Controlla(object s, X509Certificate c, X509Chain ch, SslPolicyErrors e) {
        return c != null && new X509Certificate2(c).Thumbprint.Equals(Impronta, System.StringComparison.OrdinalIgnoreCase);
    }
    public static RemoteCertificateValidationCallback Callback { get { return Controlla; } }
}
"@

function Leggi-Impronta([string]$ip) {
    $tcp = New-Object Net.Sockets.TcpClient($ip, 443)
    try {
        $ssl = New-Object Net.Security.SslStream($tcp.GetStream(), $false, ([Net.Security.RemoteCertificateValidationCallback]{ $true }))
        $ssl.AuthenticateAsClient($ip)
        return (New-Object Security.Cryptography.X509Certificates.X509Certificate2($ssl.RemoteCertificate)).Thumbprint
    } finally { $tcp.Close() }
}

if ($Configura) {
    New-Item -ItemType Directory -Force -Path $cartella | Out-Null
    $ip = Read-Host "Indirizzo del KVM"
    if (-not $ip) { throw "Serve l'indirizzo del KVM." }
    $imp = Leggi-Impronta $ip
    Write-Host "Impronta del certificato di $ip : $imp"
    if ((Read-Host "E' quella che vedi nella pagina del KVM (o ti fidi del dispositivo di casa tua)? Scrivi SI") -ne "SI") { Write-Host "Annullato."; exit 1 }
    $cred = Get-Credential -Message "Utente e password del KVM (restano cifrati su questo PC)"
    $cred | Export-Clixml -Path $fileCred
    @{ ip = $ip; impronta = $imp } | ConvertTo-Json | Set-Content -Path $fileCfg -Encoding ascii
    Write-Host "Salvato in $cartella. Ora prova: -Azione Stato"
    exit 0
}

if (-not (Test-Path $fileCfg) -or -not (Test-Path $fileCred)) { Write-Host "Prima esegui con -Configura." -ForegroundColor Red; exit 1 }
$cfg = Get-Content $fileCfg -Raw | ConvertFrom-Json
$cred = Import-Clixml -Path $fileCred
[PinKvm]::Impronta = $cfg.impronta
[Net.ServicePointManager]::ServerCertificateValidationCallback = [PinKvm]::Callback
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$base = "https://$($cfg.ip)"

$sessione = $null
$corpo = "user=$([uri]::EscapeDataString($cred.UserName))&passwd=$([uri]::EscapeDataString($cred.GetNetworkCredential().Password))&expire=300"
try {
    Invoke-WebRequest -Uri "$base/api/auth/login" -Method Post -Body $corpo -ContentType "application/x-www-form-urlencoded" `
        -SessionVariable sessione -UseBasicParsing -TimeoutSec 15 | Out-Null
} catch {
    Write-Host "Accesso al KVM non riuscito: $($_.Exception.Message)" -ForegroundColor Red; exit 1
}
$corpo = $null

function Atx([string]$metodo, [string]$percorso) {
    $r = Invoke-WebRequest -Uri "$base$percorso" -Method $metodo -WebSession $sessione -UseBasicParsing -TimeoutSec 20
    return ($r.Content | ConvertFrom-Json)
}
function Stato-Server {
    $a = (Atx "Get" "/api/atx").result
    $acceso = [bool]$a.leds.power
    Write-Host ("Server (secondo il LED di alimentazione del KVM): " + $(if ($acceso) { "ACCESO" } else { "SPENTO" }))
    Write-Host "Nota: senza la scheda ATX del KVM lo stato letto non e' affidabile; controlla anche ping e SSH."
    return $acceso
}

if ($Azione -eq "Stato") { Stato-Server | Out-Null; exit 0 }

if ($Conferma -ne "SI") { Write-Host "Azione '$Azione' non eseguita: serve -Conferma SI (dopo il si dell'utente in chat)." -ForegroundColor Yellow; exit 2 }

switch ($Azione) {
    "Spegni"  { Atx "Post" "/api/atx/power?action=off_hard" | Out-Null; Write-Host "Spegnimento forzato inviato." }
    "Accendi" { Atx "Post" "/api/atx/power?action=on" | Out-Null; Write-Host "Accensione inviata." }
    "Riavvia" {
        Atx "Post" "/api/atx/power?action=off_hard" | Out-Null
        Write-Host "Spegnimento forzato inviato, attendo 15 secondi..."
        Start-Sleep -Seconds 15
        Atx "Post" "/api/atx/power?action=on" | Out-Null
        Write-Host "Accensione inviata."
    }
}
Start-Sleep -Seconds 5
Stato-Server | Out-Null
