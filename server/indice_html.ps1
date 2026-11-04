# Genera docs\INDICE_index_html.md: l'indice di alisai\web\index.html (funzioni, costanti e sezioni CSS con il numero di riga) per muoversi nel monolite
# senza leggerlo tutto (usa poi Grep o letture per intervallo di righe). I numeri di riga cambiano a ogni modifica: rigenera quando serve.
#   powershell -File server\indice_html.ps1
$radice = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$file = Join-Path $radice "alisai\web\index.html"
$righe = [IO.File]::ReadAllLines($file, [Text.Encoding]::UTF8)
$css = New-Object System.Collections.Generic.List[string]; $fun = New-Object System.Collections.Generic.List[string]; $cos = New-Object System.Collections.Generic.List[string]; $ids = New-Object System.Collections.Generic.List[string]
for ($i = 0; $i -lt $righe.Count; $i++) {
  $r = $righe[$i]; $n = $i + 1
  if ($r -match '^\s*/\*\s*-{2,}\s*(.+?)\s*-{2,}\s*\*/') { $css.Add("- riga $n — $($Matches[1])") }
  elseif ($r -match '^(?:async\s+)?function\s+([A-Za-z0-9_$]+)\s*\(') { $fun.Add("- riga $n — ``$($Matches[1])()``") }
  elseif ($r -match '^(?:const|let|var)\s+([A-Za-z0-9_$]+)\s*=') { $cos.Add("- riga $n — ``$($Matches[1])``") }
  if ($r -match '^\s*<(?:section|aside|main|header|div)\b[^>]*\bid="([^"]+)"' -and $n -lt 1300) { $ids.Add("- riga $n — ``#$($Matches[1])``") }
}
$out = New-Object System.Collections.Generic.List[string]
$out.Add("# Indice di alisai/web/index.html")
$out.Add("")
$out.Add("File generato da ``server/indice_html.ps1`` il $(Get-Date -Format 'yyyy-MM-dd HH:mm'). **Totale righe: $($righe.Count)** (~$([math]::Round((Get-Item $file).Length/1KB)) KB). I numeri di riga si spostano a ogni modifica: rigenera con lo script.")
$out.Add("Regola: **non leggere il file per intero**; cerca con Grep o leggi un intervallo di righe.")
$out.Add(""); $out.Add("## Sezioni dello stile (CSS)"); $out.AddRange($css)
$out.Add(""); $out.Add("## Elementi principali della pagina (id, prime 1300 righe)"); $out.AddRange($ids)
$out.Add(""); $out.Add("## Funzioni JavaScript"); $out.AddRange($fun)
$out.Add(""); $out.Add("## Costanti e variabili globali"); $out.AddRange($cos)
$dest = Join-Path $radice "docs\INDICE_index_html.md"
[IO.File]::WriteAllLines($dest, $out, (New-Object Text.UTF8Encoding($false)))
Write-Host ("Creato {0}: {1} sezioni CSS, {2} id, {3} funzioni, {4} costanti" -f $dest, $css.Count, $ids.Count, $fun.Count, $cos.Count)
