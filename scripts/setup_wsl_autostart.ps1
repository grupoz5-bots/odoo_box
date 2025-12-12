# Setup automatic WSL2, Docker, and port forwarding on Windows startup
# Run this script ONCE as Administrator

$scriptPath = "$PSScriptRoot\start_wsl_docker.ps1"

if (!(Test-Path $scriptPath)) {
    Write-Host "ERROR: start_wsl_docker.ps1 not found in the same directory!" -ForegroundColor Red
    exit 1
}

Write-Host "Setting up automatic WSL2 and Docker startup..." -ForegroundColor Cyan

# Create scheduled task to run at startup
$taskName = "WSL2 Odoo Startup"
$action = New-ScheduledTaskAction -Execute "PowerShell.exe" -Argument "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$scriptPath`""
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -RunLevel Highest

# Configure task settings
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

# Remove existing task if present
Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue

# Register new task
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description "Automatically start WSL2, Docker service, and configure port forwarding for Odoo"

Write-Host "`nScheduled task created successfully!" -ForegroundColor Green
Write-Host "The following will now run automatically at Windows startup:" -ForegroundColor Cyan
Write-Host "  1. WSL2 starts silently" -ForegroundColor White
Write-Host "  2. Docker service starts inside WSL2" -ForegroundColor White
Write-Host "  3. Port forwarding configured (8069, 8072)" -ForegroundColor White
Write-Host "`nTo test now, run:" -ForegroundColor Yellow
Write-Host "  .\start_wsl_docker.ps1" -ForegroundColor White
Write-Host "`nTo view scheduled task:" -ForegroundColor Yellow
Write-Host "  Get-ScheduledTask -TaskName 'WSL2 Odoo Startup' | Format-List" -ForegroundColor White
