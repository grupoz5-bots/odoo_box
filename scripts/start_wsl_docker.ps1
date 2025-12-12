# Start WSL2 and Docker service silently
# This script starts WSL2, Docker service, and sets up port forwarding

# Start WSL2 (if not already running)
wsl --distribution Ubuntu --exec echo "WSL2 started" | Out-Null

# Wait a moment for WSL to fully initialize
Start-Sleep -Seconds 3

# Start Docker service inside WSL
wsl --distribution Ubuntu --exec sudo service docker start

# Wait for Docker to be ready
Write-Host "Waiting for Docker to be ready..."
$maxAttempts = 30
$attempt = 0
$dockerReady = $false

while ($attempt -lt $maxAttempts -and !$dockerReady) {
    $dockerStatus = wsl --distribution Ubuntu --exec sudo service docker status 2>&1
    if ($dockerStatus -match "running") {
        $dockerReady = $true
        Write-Host "Docker is running" -ForegroundColor Green
    } else {
        $attempt++
        Start-Sleep -Seconds 2
    }
}

if (!$dockerReady) {
    Write-Host "WARNING: Docker did not start within expected time" -ForegroundColor Yellow
    exit 1
}

# Start Odoo containers
Write-Host "Starting Odoo containers..." -ForegroundColor Cyan
$composeResult = wsl --distribution Ubuntu --exec bash -c "cd /home/gor/Documents/devs/odoo_box && docker-compose -f docker-compose.prod.yml up -d" 2>&1

if ($LASTEXITCODE -eq 0) {
    Write-Host "Odoo containers started successfully" -ForegroundColor Green
} else {
    Write-Host "WARNING: Failed to start Odoo containers: $composeResult" -ForegroundColor Yellow
}

# Get WSL2 IP address
$wslIP = (wsl hostname -I).Trim()

if ([string]::IsNullOrWhiteSpace($wslIP)) {
    Write-Host "ERROR: Could not get WSL2 IP address" -ForegroundColor Red
    exit 1
}

Write-Host "WSL2 IP Address: $wslIP" -ForegroundColor Green

# Setup port forwarding
$ports = @(8069, 8072)

foreach ($port in $ports) {
    # Remove existing port forwarding
    netsh interface portproxy delete v4tov4 listenport=$port listenaddress=0.0.0.0 2>$null

    # Add new port forwarding
    netsh interface portproxy add v4tov4 listenport=$port listenaddress=0.0.0.0 connectport=$port connectaddress=$wslIP

    # Add firewall rule
    $ruleName = "WSL2 Odoo Port $port"
    Remove-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
    New-NetFirewallRule -DisplayName $ruleName -Direction Inbound -LocalPort $port -Protocol TCP -Action Allow | Out-Null
}

Write-Host "Port forwarding configured successfully!" -ForegroundColor Green
Write-Host "Odoo accessible at: http://localhost:8069 or http://$(Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias 'Ethernet*','Wi-Fi*' | Select-Object -First 1 -ExpandProperty IPAddress):8069" -ForegroundColor Cyan
