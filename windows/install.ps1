$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if ((Get-TimeZone).Id -ne 'Korea Standard Time') { throw 'Set Windows time zone to Seoul first.' }
python -c "import sys; assert sys.version_info >= (3,11)"
if ($LASTEXITCODE) { throw 'Python 3.11+ required' }
python -m venv .venv
if ($LASTEXITCODE) { throw 'venv setup failed' }
& .\.venv\Scripts\python.exe -m pip install -e .
if ($LASTEXITCODE) { throw 'Package installation failed' }
$privateDir = Join-Path $env:LOCALAPPDATA 'KStock-Lab'
New-Item -ItemType Directory -Force -Path $privateDir | Out-Null
foreach ($item in 'KIS_APP_KEY','KIS_APP_SECRET') {
    $secret = Read-Host $item -AsSecureString
    if (!$secret.Length) { throw 'Empty credential' }
    $secret | ConvertFrom-SecureString | Set-Content (Join-Path $privateDir $item)
}
$runner = Join-Path $PSScriptRoot 'run.ps1'
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -NonInteractive -WindowStyle Hidden -File "'+$runner+'"') -WorkingDirectory (Get-Location).Path
$trigger = New-ScheduledTaskTrigger -Daily -At '15:58'
$settings = New-ScheduledTaskSettingsSet -WakeToRun -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 5) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'KStock-Lab-Evening' -Trigger $trigger -Action $action -Settings $settings -Description 'KOSPI100 evening research (KST)' -ErrorAction Stop
Write-Host 'Registered. Keep this user signed in and PC awake 15:58-19:41 KST. Open output/dashboard.html after the first run.'
