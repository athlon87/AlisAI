# Fa partire AlisAI in background a ogni accesso a Windows: presta la RTX 4070 Ti al server di casa,
# i comandi del PC e la parola «Hey AlisAI». Nessuna finestra: le risposte si vedono nell'app.
# Per toglierlo:  Unregister-ScheduledTask "AlisAI PC" -Confirm:$false
$pyw = Join-Path $PSScriptRoot ".venv\Scripts\pythonw.exe"
$a  = New-ScheduledTaskAction -Execute $pyw -Argument "-m alisai --sfondo" -WorkingDirectory $PSScriptRoot
$tr = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$st = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0 `
      -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName "AlisAI PC" -Action $a -Trigger $tr -Settings $st -Force | Out-Null
Start-ScheduledTask -TaskName "AlisAI PC"
Write-Host "Fatto: AlisAI parte da solo a ogni accesso e presta la 4070 Ti al server." -ForegroundColor Green
