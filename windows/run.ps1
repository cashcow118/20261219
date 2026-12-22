param([switch]$Check,[switch]$Kiwoom)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$privateDir = Join-Path $env:LOCALAPPDATA 'KStock-Lab'
$items = @('KIS_APP_KEY','KIS_APP_SECRET')
$provider = 'kis'
if ($Kiwoom) {
    $provider = 'kiwoom'
    $items = @('KIWOOM_APP_KEY','KIWOOM_SECRET_KEY')
    if (Test-Path (Join-Path $privateDir 'DART_API_KEY')) { $items += 'DART_API_KEY' }
}
foreach ($item in $items) {
    $secure = Get-Content (Join-Path $privateDir $item) | ConvertTo-SecureString
    $plain = [System.Net.NetworkCredential]::new('', $secure).Password
    [Environment]::SetEnvironmentVariable($item,$plain,'Process')
}
if ($Check) {
    & .\.venv\Scripts\python.exe -m kstock_lab.live --provider $provider --check
    exit $LASTEXITCODE
}
New-Item -ItemType Directory -Force -Path output | Out-Null
& .\.venv\Scripts\python.exe -u -m kstock_lab.live --provider $provider >> "output\$provider-collector.log"
exit $LASTEXITCODE
