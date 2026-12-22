param([switch]$Kiwoom)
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
$items = @('KIS_APP_KEY','KIS_APP_SECRET')
$task = 'KStock-Lab-Evening'
$extra = ''
if ($Kiwoom) {
    $items = @('KIWOOM_APP_KEY','KIWOOM_SECRET_KEY','DART_API_KEY')
    $task = 'KStock-Lab-Kiwoom'
    $extra = ' -Kiwoom'
    Write-Host 'OpenDART key is needed for stock selection. Leave blank for collection only.'
}
foreach ($item in $items) {
    $secret = Read-Host $item -AsSecureString
    if (!$secret.Length -and $item -eq 'DART_API_KEY') {
        if (Test-Path (Join-Path $privateDir $item)) { Write-Host 'Using previously saved DART key.' }
        continue
    }
    if (!$secret.Length) { throw 'Empty credential' }
    $secret | ConvertFrom-SecureString | Set-Content (Join-Path $privateDir $item)
}
$runner = Join-Path $PSScriptRoot 'run.ps1'
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -NonInteractive -WindowStyle Hidden -File "'+$runner+'"'+$extra) -WorkingDirectory (Get-Location).Path
$trigger = New-ScheduledTaskTrigger -Daily -At '15:58'
$settings = New-ScheduledTaskSettingsSet -WakeToRun -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 5) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $task -Trigger $trigger -Action $action -Settings $settings -Description 'KOSPI100 evening research (KST)' -ErrorAction Stop
Write-Host 'Registered. Keep this user signed in and PC awake 15:58-19:41 KST. Use the matching dashboard launcher after the first run.'
