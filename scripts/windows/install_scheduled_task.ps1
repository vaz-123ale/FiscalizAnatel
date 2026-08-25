param([string]$ProjectRoot=(Resolve-Path "$PSScriptRoot\..\.."),[string]$TaskName='FiscalizAnatel-Pipeline',[string]$Account=$env:USERNAME,[string]$Time='02:00')
$script=Join-Path $ProjectRoot 'scripts\windows\run_pipeline.ps1'
$action=New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`" -Mode due -ProjectRoot `"$ProjectRoot`""
$trigger=New-ScheduledTaskTrigger -Daily -At $Time
Write-Host "Comando preparado para conta $Account. Confirme privilégios antes de instalar."
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -User $Account -Description 'FiscalizAnatel incremental conforme disponibilidade das fontes'
