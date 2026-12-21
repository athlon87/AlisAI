# Costruisce il file unico "Installa AlisAI 2.0.1b.cmd" (circa 6 MB): doppio clic, scompatta in %USERPROFILE%\AlisAI e avvia l'installazione.
# Dentro c'e' tutto (un archivio zip in base64 dopo un marcatore); non serve altro. Se la cartella esiste gia' aggiorna solo
# il codice: dati, componenti scaricati e ambiente Python restano, e AlisAI si avvia.
# Uso:  powershell -File server\costruisci_avvio.ps1 [-Versione 2.0.1b] [-Uscita "$env:USERPROFILE\Desktop\AlisAI-2.0.1b.cmd"] [-SegnalaUrl ... -SegnalaChiave ...]
param([string]$Versione = "2.0.1b", [string]$Uscita = "", [string]$SegnalaUrl = "", [string]$SegnalaChiave = "")
$ErrorActionPreference = "Stop"
if (-not $Uscita) { $Uscita = "$env:USERPROFILE\Desktop\AlisAI-$Versione-Windows-Portable.cmd" }
New-Item -ItemType Directory -Force (Split-Path -Parent $Uscita) | Out-Null
$qui = Split-Path -Parent $MyInvocation.MyCommand.Path
$tmp = Join-Path $env:TEMP "alisai_avvio_$([guid]::NewGuid().ToString('N').Substring(0,8))"
$cart = Join-Path $tmp "AlisAI"
New-Item -ItemType Directory -Force $cart | Out-Null
try {
  & "$qui\costruisci_beta.ps1" -Dest $cart -Versione $Versione -SegnalaUrl $SegnalaUrl -SegnalaChiave $SegnalaChiave | Out-Null
  Get-ChildItem $cart -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
  $zip = Join-Path $tmp "AlisAI.zip"
  Compress-Archive -Path "$cart\*" -DestinationPath $zip -CompressionLevel Optimal
  $b64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes($zip))

  # versione .exe con l'icona di AlisAI: stesso pacchetto dentro come risorsa, compilata col compilatore C# che c'e' in ogni Windows (.NET Framework 4)
  $csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
  $ico = Join-Path $cart 'alisai\web\brand\alisai.ico'
  if ((Test-Path $csc) -and (Test-Path $ico)) {
    $cs = Join-Path $tmp 'Installa.cs'
    $src = @'
using System; using System.Diagnostics; using System.IO; using System.IO.Compression; using System.Reflection; using System.Runtime.InteropServices; using System.Text;
static class Installa {
  [DllImport("kernel32.dll")] static extern IntPtr GetStdHandle(int n);
  [DllImport("kernel32.dll")] static extern bool GetConsoleMode(IntPtr h, out uint m);
  [DllImport("kernel32.dll")] static extern bool SetConsoleMode(IntPtr h, uint m);
  static void Di(string t, ConsoleColor c) { Console.ForegroundColor = c; Console.WriteLine(t); Console.ResetColor(); }
  static int Main() {
    try { IntPtr h = GetStdHandle(-10); uint m; if (GetConsoleMode(h, out m)) SetConsoleMode(h, (m & ~0x40u) | 0x80u); } catch { }   // niente "selezione" che mette in pausa la finestra
    try { Console.OutputEncoding = new UTF8Encoding(false); Console.Title = "AlisAI"; } catch { }
    Console.WriteLine(); Di("   A L I S A I   __VERSIONE__", ConsoleColor.Cyan); Di("   sviluppata da DannyDanno - 2026", ConsoleColor.DarkGray); Console.WriteLine();
    try {
      string exe = Assembly.GetExecutingAssembly().Location, dir = Path.GetDirectoryName(exe);
      if (dir.IndexOf("\\AppData\\Local\\Temp\\", StringComparison.OrdinalIgnoreCase) >= 0) throw new Exception("Questo file e' dentro uno zip o una cartella temporanea: salvalo prima in una cartella tua (per esempio sul Desktop) e riaprilo da li.");
      string dest = Path.Combine(dir, "AlisAI");
      bool esiste = File.Exists(Path.Combine(dest, "python\\python.exe"));
      Di("   Creo la cartella: " + dest, ConsoleColor.Yellow);
      Di("   E' portatile: dentro c'e' tutto (programma, Python, Ollama, i tuoi dati). Non si installa nulla in Windows;", ConsoleColor.DarkGray);
      Di("   per togliere AlisAI basta cancellare quella cartella.", ConsoleColor.DarkGray);
      Directory.CreateDirectory(dest);
      string base_ = Path.GetFullPath(dest).TrimEnd('\\') + "\\";
      using (Stream s = Assembly.GetExecutingAssembly().GetManifestResourceStream("AlisAI.zip"))
      using (ZipArchive za = new ZipArchive(s, ZipArchiveMode.Read)) {
        foreach (ZipArchiveEntry en in za.Entries) {
          string rel = en.FullName.Replace('/', '\\');
          if (rel.Length == 0 || rel.EndsWith("\\")) continue;
          string target = Path.GetFullPath(Path.Combine(dest, rel));
          if (!target.StartsWith(base_, StringComparison.OrdinalIgnoreCase)) continue;
          Directory.CreateDirectory(Path.GetDirectoryName(target));
          using (Stream o = File.Create(target)) using (Stream i = en.Open()) i.CopyTo(o);
        }
      }
      if (Environment.GetEnvironmentVariable("ALISAI_SOLO_ESTRAI") != null) { Console.WriteLine("   (solo estrazione, prova)"); return 0; }
      if (esiste) { Di("   AlisAI era gia' installata: ho aggiornato il programma. La avvio.", ConsoleColor.Green); Avvia(Path.Combine(dest, "AVVIA.cmd"), dest); }
      else { Di("   Avvio l'installazione guidata...", ConsoleColor.Green); Avvia(Path.Combine(dest, "INSTALLA.cmd"), dest); }
      return 0;
    } catch (Exception e) {
      Console.WriteLine(); Di("   ! Non riesco a preparare i file: " + e.Message, ConsoleColor.Red);
      Di("   (se AlisAI e' aperta, chiudila e riprova)", ConsoleColor.DarkGray);
      Console.Write("   Premi Invio per chiudere"); Console.ReadLine(); return 1;
    }
  }
  static void Avvia(string file, string cwd) { ProcessStartInfo p = new ProcessStartInfo(file); p.WorkingDirectory = cwd; p.UseShellExecute = true; Process.Start(p); }
}
'@
    [IO.File]::WriteAllText($cs, $src.Replace('__VERSIONE__', $Versione), (New-Object Text.UTF8Encoding($true)))
    $exeOut = [IO.Path]::ChangeExtension($Uscita, '.exe')
    if (Test-Path $exeOut) { Remove-Item $exeOut -Force }
    $fw = Split-Path $csc
    & $csc /nologo /target:exe /optimize+ "/out:$exeOut" "/win32icon:$ico" "/resource:$zip,AlisAI.zip" "/r:$fw\System.IO.Compression.dll" "/r:$fw\System.IO.Compression.FileSystem.dll" $cs | Out-Null
    if (Test-Path $exeOut) { Write-Host ("Creato: {0} ({1:N1} MB)" -f $exeOut, ((Get-Item $exeOut).Length / 1MB)) } else { Write-Host 'ATTENZIONE: il .exe non e'' stato creato' }
  }

  # prima riga: cmd lancia PowerShell, che legge questo stesso file e ne esegue la parte tra i due marcatori; poi cmd esce
  $riga1 = '@echo off&chcp 65001>nul&title AlisAI&powershell -NoProfile -ExecutionPolicy Bypass -Command "$p=''%~f0''; $t=[IO.File]::ReadAllText($p); $a=''#P''+''S#''; $s=$t.IndexOf($a)+$a.Length; $e=$t.IndexOf($a,$s); iex $t.Substring($s,$e-$s)"&exit /b'
  $ps = @'

$ErrorActionPreference = 'Stop'
# la finestra nera non deve fermarsi se ci clicchi dentro (la «selezione» di Windows mette in pausa il programma finché non premi Invio)
try {
  Add-Type -Namespace AlisAIWin -Name Con -MemberDefinition '[DllImport("kernel32.dll")] public static extern System.IntPtr GetStdHandle(int n); [DllImport("kernel32.dll")] public static extern bool GetConsoleMode(System.IntPtr h, out uint m); [DllImport("kernel32.dll")] public static extern bool SetConsoleMode(System.IntPtr h, uint m);'
  $h_ = [AlisAIWin.Con]::GetStdHandle(-10); $m_ = [uint32]0
  if ([AlisAIWin.Con]::GetConsoleMode($h_, [ref]$m_)) { [void][AlisAIWin.Con]::SetConsoleMode($h_, (($m_ -band (-bnot [uint32]0x40)) -bor [uint32]0x80)) }
} catch { }
$m = '#' + 'DATA' + '#'
Write-Host ''
Write-Host '   AlisAI   __VERSIONE__' -ForegroundColor Cyan
Write-Host '   assistente personale con intelligenza artificiale' -ForegroundColor Cyan
Write-Host '   sviluppata da DannyDanno - 2026' -ForegroundColor DarkGray
Write-Host ''
try {
  if ($p -like '*\AppData\Local\Temp\*') { throw 'Questo file e'' dentro uno zip o una cartella temporanea: salvalo prima in una cartella tua (per esempio sul Desktop) e riaprilo da li.' }
  $dest = Join-Path (Split-Path -Parent $p) 'AlisAI'   # la cartella nasce accanto a questo file
  $esiste = Test-Path (Join-Path $dest 'python\python.exe')
  Write-Host ('   Creo la cartella: ' + $dest) -ForegroundColor Yellow
  Write-Host '   E'' portatile: dentro c''e'' tutto (programma, Python, Ollama, i tuoi dati). Non si installa nulla in Windows;' -ForegroundColor DarkGray
  Write-Host '   per togliere AlisAI basta cancellare quella cartella.' -ForegroundColor DarkGray
  $i = $t.LastIndexOf($m)
  $bytes = [Convert]::FromBase64String($t.Substring($i + $m.Length).Trim())
  $zip = Join-Path $env:TEMP 'alisai_pacchetto.zip'
  [IO.File]::WriteAllBytes($zip, $bytes)
  New-Item -ItemType Directory -Force $dest | Out-Null
  # estrazione con .NET (il modulo Expand-Archive in alcuni Windows puliti non si carica); i file esistenti vengono sovrascritti
  Add-Type -AssemblyName System.IO.Compression
  Add-Type -AssemblyName System.IO.Compression.FileSystem
  $destFull = [IO.Path]::GetFullPath($dest).TrimEnd('\') + '\'
  $za = [IO.Compression.ZipFile]::OpenRead($zip)
  try {
    foreach ($en in $za.Entries) {
      $rel = $en.FullName -replace '/', '\'
      if (-not $rel -or $rel.EndsWith('\')) { continue }
      $target = [IO.Path]::GetFullPath((Join-Path $dest $rel))
      if (-not $target.StartsWith($destFull, [StringComparison]::OrdinalIgnoreCase)) { continue }
      New-Item -ItemType Directory -Force (Split-Path -Parent $target) | Out-Null
      [IO.Compression.ZipFileExtensions]::ExtractToFile($en, $target, $true)
    }
  } finally { $za.Dispose() }
  Remove-Item $zip -Force -ErrorAction SilentlyContinue
  if ($env:ALISAI_SOLO_ESTRAI) { Write-Host '   (solo estrazione, prova)'; return }
  if ($esiste) {
    Write-Host '   AlisAI era gia'' installata: ho aggiornato il programma. La avvio.' -ForegroundColor Green
    Start-Process -FilePath (Join-Path $dest 'AVVIA.cmd') -WorkingDirectory $dest
  } else {
    Write-Host '   Avvio l''installazione guidata...' -ForegroundColor Green
    Start-Process -FilePath (Join-Path $dest 'INSTALLA.cmd') -WorkingDirectory $dest
  }
} catch {
  Write-Host ''
  Write-Host ('   ! Non riesco a preparare i file: ' + $_.Exception.Message) -ForegroundColor Red
  Write-Host '   (se AlisAI e'' aperta, chiudila e riprova)' -ForegroundColor DarkGray
  Read-Host '   Premi Invio per chiudere'
}
'@
  $ps = $ps.Replace('__VERSIONE__', $Versione)
  $marc = '#P' + 'S#'
  $testo = $riga1 + "`r`n" + $marc + $ps.Replace("`r`n", "`n").Replace("`n", "`r`n") + "`r`n" + $marc + "`r`n" + ('#' + 'DATA' + '#') + "`r`n" + $b64 + "`r`n"
  if (Test-Path $Uscita) { Remove-Item $Uscita -Force }
  [IO.File]::WriteAllText($Uscita, $testo, (New-Object Text.UTF8Encoding($false)))
  Write-Host ("Creato: {0} ({1:N1} MB)" -f $Uscita, ((Get-Item $Uscita).Length / 1MB))
} finally {
  Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
