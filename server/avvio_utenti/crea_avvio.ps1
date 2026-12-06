# Crea i file "AlisAI - <Nome>.cmd": con un doppio clic aprono AlisAI in una finestra tutta sua (Edge in modalità app),
# già collegata al server e con il microfono abilitato anche sulla rete di casa.
param([string]$Server = "", [string[]]$Persone = @(), [string]$Uscita = $PSScriptRoot)
. (Join-Path $PSScriptRoot "..\_locale.ps1")   # valori di questa installazione: server\locale.ps1
if (-not $Server) { $Server = "http://$($AlisaiServer):8765" }
if (-not $Persone) { $Persone = @($AlisaiPersone) }
if (-not $Persone) { throw "Indica le persone: -Persone Nome1,Nome2 (la prima e' il proprietario) oppure AlisaiPersone in server\locale.ps1." }
$proprietario = $Persone[0]
$token = (Get-Content (Join-Path $PSScriptRoot "..\..\dati\token.txt") -Raw -ErrorAction SilentlyContinue)
if (-not $token) { $token = (Get-Content "\\$AlisaiServer\Docker\alisai\dati\token.txt" -Raw) }
$token = $token.Trim()
# token riservato del terminale: solo nel file del proprietario (la prima persona)
$admin = (Get-Content "\\$AlisaiServer\Docker\alisai\dati\token_admin.txt" -Raw -ErrorAction SilentlyContinue)
$predef = try { (Get-ItemProperty "HKCU:\Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice").ProgId } catch { "" }   # il file principale usa il browser predefinito di Windows
foreach ($p in $Persone) {
    $extra = if ($p -eq $proprietario -and $admin) { "&admin=$($admin.Trim())" } else { "" }
    # sul PC del proprietario il file avvia anche il client in background (presta la scheda video; una sola copia per volta)
    # il programma che presta la GPU parte con la finestra e si chiude quando la finestra si chiude
    $bg = if ($p -eq $proprietario) { "if exist C:\AlisAI\.venv\Scripts\pythonw.exe start `"`" /D C:\AlisAI C:\AlisAI\.venv\Scripts\pythonw.exe -m alisai --sfondo --legato $p`r`n" }
          else { "for /f `"delims=`" %%P in ('py -3.12 -c `"import sys,os;print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))`"') do if exist `"%LOCALAPPDATA%\AlisAIAgente\agente_gpu.py`" start `"`" `"%%P`" `"%LOCALAPPDATA%\AlisAIAgente\agente_gpu.py`" --legato $p`r`n" }
    $cmd = @"
@echo off
$bg
rem Apre AlisAI per $p. Il microfono funziona grazie all'opzione unsafely-treat-insecure-origin-as-secure,
rem valida solo per l'indirizzo del server di casa e solo in questa finestra (profilo separato).
start "" msedge --app="$Server/#utente=$p&token=$token$extra" --user-data-dir="%LOCALAPPDATA%\AlisAIApp\$p" --unsafely-treat-insecure-origin-as-secure=$Server --window-size=1180,800 --no-first-run --no-default-browser-check --disable-background-mode --hide-crash-restore-bubble --disable-features=msEdgeStartupBoost,msRestoreOnStartup
"@
    $cmdChrome = $cmd.Replace('start "" msedge ', 'start "" chrome ').Replace('AlisAIApp\', 'AlisAIAppChrome\').Replace('--disable-features=msEdgeStartupBoost,msRestoreOnStartup', '')
    $principale = if ($predef -eq "ChromeHTML") { $cmdChrome } else { $cmd }
    [IO.File]::WriteAllText((Join-Path $Uscita "AlisAI - $p.cmd"), $principale, [Text.Encoding]::ASCII)
    [IO.File]::WriteAllText((Join-Path $Uscita "AlisAI - $p (Chrome).cmd"), $cmdChrome, [Text.Encoding]::ASCII)
}
