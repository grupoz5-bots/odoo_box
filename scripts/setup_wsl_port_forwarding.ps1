# WSL2 Port Forwarding for Odoo
# Run this script as Administrator after each WSL2 restart

# Get WSL2 IP address
$wslIP = (wsl hostname -I).Trim()

if ([string]::IsNullOrWhiteSpace($wslIP)) {
    Write-Host "ERROR: Could not get WSL2 IP address. Is WSL2 running?" -ForegroundColor Red
    exit 1
}

Write-Host "WSL2 IP Address: $wslIP" -ForegroundColor Green

# Ports to forward
$ports = @(8069, 8072)

foreach ($port in $ports) {
    Write-Host "Setting up port forwarding for port $port..." -ForegroundColor Yellow

    # Remove existing port forwarding (if any)
    netsh interface portproxy delete v4tov4 listenport=$port listenaddress=0.0.0.0 2>$null

    # Add new port forwarding
    netsh interface portproxy add v4tov4 listenport=$port listenaddress=0.0.0.0 connectport=$port connectaddress=$wslIP

    # Add firewall rule
    $ruleName = "WSL2 Odoo Port $port"
    Remove-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
    New-NetFirewallRule -DisplayName $ruleName -Direction Inbound -LocalPort $port -Protocol TCP -Action Allow | Out-Null
}

Write-Host "`nPort forwarding configured successfully!" -ForegroundColor Green
Write-Host "Odoo should now be accessible at:" -ForegroundColor Cyan
Write-Host "  - From this PC: http://localhost:8069 or http://192.168.1.2:8069" -ForegroundColor Cyan
Write-Host "  - From other devices: http://192.168.1.2:8069" -ForegroundColor Cyan

Write-Host "`nCurrent port forwarding rules:" -ForegroundColor Yellow
netsh interface portproxy show all
