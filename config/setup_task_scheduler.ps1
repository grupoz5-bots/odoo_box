#Requires -RunAsAdministrator
<#
.SYNOPSIS
    Setup Windows Task Scheduler for Odoo Hardware Service

.DESCRIPTION
    This script configures Windows Task Scheduler to run the Odoo Hardware Service
    using the start_service.bat batch file. The service will run at startup and
    restart automatically if it crashes.

.EXAMPLE
    .\setup_task_scheduler.ps1
    Run with default settings

.NOTES
    Version: 1.0.0
    Requires: Administrator privileges
#>

Write-Host "========================================" -ForegroundColor Cyan
Write-Host " Odoo Hardware Service" -ForegroundColor Cyan
Write-Host " Task Scheduler Setup" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check if running as Administrator
$currentPrincipal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
$isAdmin = $currentPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Host "ERROR: This script must be run as Administrator" -ForegroundColor Red
    Write-Host "Right-click PowerShell and select 'Run as Administrator'" -ForegroundColor Yellow
    exit 1
}

# Verify batch file exists
$batPath = "C:\Program Files\Odoo\Hardware\start_service.bat"
if (-not (Test-Path $batPath)) {
    Write-Host "ERROR: Batch file not found at: $batPath" -ForegroundColor Red
    Write-Host ""
    Write-Host "Please copy start_service.bat to:" -ForegroundColor Yellow
    Write-Host "  C:\Program Files\Odoo\Hardware\start_service.bat" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "The batch file is located in:" -ForegroundColor Yellow
    Write-Host "  odoo_box\config\start_service.bat" -ForegroundColor Yellow
    exit 1
}

Write-Host "✓ Batch file found: $batPath" -ForegroundColor Green

# Verify service directory exists
$serviceDir = "C:\Program Files\Odoo\Hardware"
if (-not (Test-Path $serviceDir)) {
    Write-Host "ERROR: Service directory not found: $serviceDir" -ForegroundColor Red
    exit 1
}

Write-Host "✓ Service directory found: $serviceDir" -ForegroundColor Green

# Verify config file exists
$configPath = "C:\Program Files\Odoo\Hardware\config\config.json"
if (-not (Test-Path $configPath)) {
    Write-Host "WARNING: Config file not found: $configPath" -ForegroundColor Yellow
    Write-Host "You will need to create it before the service can run." -ForegroundColor Yellow
} else {
    Write-Host "✓ Config file found: $configPath" -ForegroundColor Green
}

# Create logs directory if it doesn't exist
$logsDir = "C:\Program Files\Odoo\Hardware\logs"
if (-not (Test-Path $logsDir)) {
    New-Item -ItemType Directory -Path $logsDir -Force | Out-Null
    Write-Host "✓ Created logs directory: $logsDir" -ForegroundColor Green
} else {
    Write-Host "✓ Logs directory exists: $logsDir" -ForegroundColor Green
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Yellow
Write-Host " Configuring Task Scheduler" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Yellow
Write-Host ""

# Remove existing task if it exists
$taskName = "OdooHardwareService"
$existingTask = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue

if ($existingTask) {
    Write-Host "Removing existing task: $taskName" -ForegroundColor Yellow
    Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
    Write-Host "✓ Existing task removed" -ForegroundColor Green
}

# Create new task
Write-Host "Creating new scheduled task..." -ForegroundColor Yellow

# Task action - run the batch file
$action = New-ScheduledTaskAction `
    -Execute "cmd.exe" `
    -Argument "/c `"$batPath`"" `
    -WorkingDirectory $serviceDir

# Task trigger - run at startup
$trigger = New-ScheduledTaskTrigger -AtStartup

# Task principal - run as SYSTEM with highest privileges
$principal = New-ScheduledTaskPrincipal `
    -UserId "SYSTEM" `
    -LogonType ServiceAccount `
    -RunLevel Highest

# Task settings
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Days 365) `
    -RestartCount 999 `
    -RestartInterval (New-TimeSpan -Minutes 1)

# Register the task
Register-ScheduledTask `
    -TaskName $taskName `
    -Action $action `
    -Trigger $trigger `
    -Principal $principal `
    -Settings $settings `
    -Description "Odoo POS Hardware Station Service - Printer and Scale Support" `
    -Force | Out-Null

Write-Host "✓ Task created successfully" -ForegroundColor Green

Write-Host ""
Write-Host "========================================" -ForegroundColor Yellow
Write-Host " Starting Service" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Yellow
Write-Host ""

# Start the task
Write-Host "Starting task: $taskName" -ForegroundColor Yellow
Start-ScheduledTask -TaskName $taskName

# Wait a moment
Start-Sleep -Seconds 5

# Check status
$taskInfo = Get-ScheduledTask -TaskName $taskName
$taskState = $taskInfo.State

Write-Host ""
if ($taskState -eq "Running") {
    Write-Host "Task State: $taskState" -ForegroundColor Green
} else {
    Write-Host "Task State: $taskState" -ForegroundColor Yellow
}

# Check if Python process is running
$pythonProc = Get-Process python -ErrorAction SilentlyContinue
if ($pythonProc)
{
    $pid = $pythonProc[0].Id
    Write-Host "Python process is running (PID: $pid)" -ForegroundColor Green
}
else
{
    Write-Host "Python process not detected (may take a moment to start)" -ForegroundColor Yellow
}

# Check logs
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host " Service Logs" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

$logFile = "C:\Program Files\Odoo\Hardware\logs\service.log"
if (Test-Path $logFile) {
    Write-Host "Recent log entries:" -ForegroundColor Yellow
    Get-Content $logFile -Tail 15 | ForEach-Object {
        if ($_ -match "ERROR") {
            Write-Host "  $_" -ForegroundColor Red
        } elseif ($_ -match "WARNING") {
            Write-Host "  $_" -ForegroundColor Yellow
        } else {
            Write-Host "  $_"
        }
    }
} else {
    Write-Host "No logs yet. Logs will appear in:" -ForegroundColor Yellow
    Write-Host "  $logFile" -ForegroundColor Cyan
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host " Setup Complete!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""

Write-Host "Service Information:" -ForegroundColor Cyan
Write-Host "  Task Name:        $taskName"
Write-Host "  State:            $taskState"
Write-Host "  Batch File:       $batPath"
Write-Host "  Config File:      $configPath"
Write-Host "  Logs Directory:   $logsDir"
Write-Host ""

Write-Host "Useful Commands:" -ForegroundColor Yellow
Write-Host "  View logs (real-time):"
Write-Host "    Get-Content `"$logFile`" -Wait -Tail 20" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Check task status:"
Write-Host "    Get-ScheduledTask -TaskName '$taskName'" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Stop service:"
Write-Host "    Stop-ScheduledTask -TaskName '$taskName'" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Start service:"
Write-Host "    Start-ScheduledTask -TaskName '$taskName'" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Remove task:"
Write-Host "    Unregister-ScheduledTask -TaskName '$taskName' -Confirm:`$false" -ForegroundColor Cyan
Write-Host ""

Write-Host "Next Steps:" -ForegroundColor Yellow
Write-Host "  1. Verify the service is running (check logs above)"
Write-Host "  2. Update config.json with your Odoo server URL"
Write-Host "  3. Test connection to Odoo"
Write-Host ""

Write-Host "Press any key to exit..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
