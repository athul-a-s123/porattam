# Launch Porattam Dedicated Multiplayer Server locally (Wi-Fi LAN) + optional free public tunnel
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

$lanIp = (Get-NetIPAddress -AddressFamily IPv4 |
    Where-Object { $_.InterfaceAlias -notmatch "Loopback|vEthernet|Docker|WSL" -and $_.IPAddress -notlike "169.254.*" } |
    Select-Object -First 1 -ExpandProperty IPAddress)
if (-not $lanIp) { $lanIp = "127.0.0.1" }

Write-Host ""
Write-Host "===============================================" -ForegroundColor Green
Write-Host "  PORATTAM DEDICATED MULTIPLAYER SERVER" -ForegroundColor Yellow
Write-Host "===============================================" -ForegroundColor Green
Write-Host "  Same Wi-Fi (Phone/PC) URL : $($lanIp):8765" -ForegroundColor Cyan
Write-Host "  Same PC (Local) URL       : 127.0.0.1:8765" -ForegroundColor Cyan
Write-Host ""
Write-Host "If cloudflared is installed, run in a second terminal for free Internet testing:" -ForegroundColor Gray
Write-Host "  cloudflared tunnel --url http://127.0.0.1:8765" -ForegroundColor White
Write-Host "Press Ctrl+C to stop the server." -ForegroundColor Gray
Write-Host ""

& $py -m multiplayer.server --host 0.0.0.0 --port 8765
