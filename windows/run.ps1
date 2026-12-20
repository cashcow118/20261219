param([switch]$Check)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$privateDir = Join-Path $env:LOCALAPPDATA 'KStock-Lab'
foreach ($item in 'KIS_APP_KEY','KIS_APP_SECRET') {
    $secure = Get-Content (Join-Path $privateDir $item) | ConvertTo-SecureString
    $plain = [System.Net.NetworkCredential]::new('', $secure).Password
    [Environment]::SetEnvironmentVariable($item,$plain,'Process')
}
if ($Check) {
    & .\.venv\Scripts\python.exe -m kstock_lab.live --check
    exit $LASTEXITCODE
}
New-Item -ItemType Directory -Force -Path output | Out-Null
& .\.venv\Scripts\python.exe -u -m kstock_lab.live >> output\collector.log
exit $LASTEXITCODE
