param([ValidateSet('due','all')][string]$Mode='due',[string]$ProjectRoot=(Resolve-Path "$PSScriptRoot\..\.."))
$ErrorActionPreference='Stop'
$python=Join-Path $ProjectRoot '.venv\Scripts\python.exe'
$logDir=Join-Path $ProjectRoot 'data\logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$stamp=Get-Date -Format 'yyyyMMddTHHmmss'
$flag=if($Mode -eq 'all'){'--all'}else{'--due'}
& $python -m fiscalizanatel.pipeline run $flag *>&1 | Tee-Object -FilePath (Join-Path $logDir "scheduled_$stamp.log")
exit $LASTEXITCODE
