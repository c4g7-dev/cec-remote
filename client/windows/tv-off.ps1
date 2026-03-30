# tv-off.ps1 – Turn TV off (Windows)
# Set $BananaPiIP to your CEC controller's IP!

$BananaPiIP = "192.168.x.x"
$Port = "5001"

try {
    Invoke-RestMethod -Uri "http://${BananaPiIP}:${Port}/tv/off" -Method POST -TimeoutSec 10
    Write-Host "[tv-off] TV standby sent" -ForegroundColor Green
} catch {
    Write-Host "[tv-off] Error: $_" -ForegroundColor Red
    exit 1
}
