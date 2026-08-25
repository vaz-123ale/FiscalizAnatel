param([string]$TaskName='FiscalizAnatel-Pipeline')
Unregister-ScheduledTask -TaskName $TaskName -Confirm
