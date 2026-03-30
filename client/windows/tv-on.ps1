# tv-on.ps1 – Turn TV on (Windows)
# Set $BananaPiIP to your CEC controller's IP!

$BananaPiIP = "192.168.x.x"
$Port = "5001"

try {
    Invoke-RestMethod -Uri "http://${BananaPiIP}:${Port}/tv/on" -Method POST -TimeoutSec 10
    Write-Host "[tv-on] TV power on sent" -ForegroundColor Green
} catch {
    Write-Host "[tv-on] Error: $_" -ForegroundColor Red
    exit 1
}
