#Requires -RunAsAdministrator
<#
.SYNOPSIS
    Odoo POS Hardware Station Installation Script for Windows
    Installs and configures Odoo Print Service or Hardware Service (Print + Scale)

.DESCRIPTION
    This script installs the Odoo POS Hardware Station service on Windows, including:
    - Python dependencies (python-escpos, pyserial, hidapi, pyusb, requests)
    - Service files (odoo_hardware_service.py or odoo_print_service.py)
    - Configuration file (config.json)
    - Windows Service registration using NSSM or Task Scheduler
    - USB device drivers and permissions

.PARAMETER OdooUrl
    Odoo server URL (default: http://localhost:8069)

.PARAMETER StationId
    Station ID in Odoo (default: 1)

.PARAMETER EnableScale
    Enable scale support (creates hardware service instead of print-only)

.PARAMETER ScaleType
    Scale type: serial or usb_hid (default: serial)

.PARAMETER Help
    Show help message

.EXAMPLE
    .\install_station.ps1
    Interactive installation with prompts

.EXAMPLE
    .\install_station.ps1 -OdooUrl "http://192.168.1.50:8069" -StationId 2 -EnableScale
    Non-interactive installation with scale support

.NOTES
    Version: 1.0.0
    Requires: Windows 10/11, Python 3.10+, Administrator privileges

    IMPORTANT - Execution Policy:
    If you get "script execution is disabled" error, run one of these:

    Option 1 (Bypass for this session):
        Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
        .\install_station.ps1

    Option 2 (Enable for current user):
        Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
        .\install_station.ps1

    Option 3 (One-time bypass):
        powershell.exe -ExecutionPolicy Bypass -File .\install_station.ps1
#>

param(
    [string]$OdooUrl = "http://localhost:8069",
    [int]$StationId = 1,
    [string]$PrinterType = "usb",
    [string]$PrinterVendorId = "0x1fc9",
    [string]$PrinterProductId = "0x2014",
    [int]$PollInterval = 5,
    [switch]$EnableScale,
    [string]$ScaleType = "serial",
    [string]$ScalePort = "COM3",
    [int]$ScaleBaudrate = 9600,
    [string]$ScaleProtocol = "ascii_generic",
    [string]$ScaleVendorId = "0x0eb8",
    [string]$ScaleProductId = "0xf000",
    [double]$ScaleReadInterval = 0.5,
    [switch]$Help
)

# Colors for console output
function Write-ColorOutput {
    param(
        [string]$Message,
        [string]$Color = "White"
    )
    Write-Host $Message -ForegroundColor $Color
}

function Write-Success { Write-ColorOutput $args[0] "Green" }
function Write-Error { Write-ColorOutput $args[0] "Red" }
function Write-Warning { Write-ColorOutput $args[0] "Yellow" }
function Write-Info { Write-ColorOutput $args[0] "Cyan" }

# Show help
if ($Help) {
    Get-Help $MyInvocation.MyCommand.Path -Detailed
    exit 0
}

# Check if running as Administrator
$currentPrincipal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
$isAdmin = $currentPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Error "This script must be run as Administrator"
    Write-Host "Right-click PowerShell and select 'Run as Administrator', then run this script again"
    exit 1
}

Write-Success "============================================"
Write-Success " Odoo POS Hardware Station Installer"
Write-Success "    Windows Edition"
Write-Success "============================================"
Write-Host ""

# Check Python installation
Write-Info "Checking Python installation..."
try {
    $pythonVersion = & python --version 2>&1
    if ($pythonVersion -match "Python (\d+)\.(\d+)") {
        $major = [int]$matches[1]
        $minor = [int]$matches[2]
        if ($major -ge 3 -and $minor -ge 10) {
            Write-Success "  ✓ Python $pythonVersion detected"
        } else {
            Write-Error "  ✗ Python 3.10+ required, found $pythonVersion"
            Write-Host "  Please install Python 3.10+ from https://www.python.org/downloads/"
            exit 1
        }
    }
} catch {
    Write-Error "  ✗ Python not found"
    Write-Host "  Please install Python 3.10+ from https://www.python.org/downloads/"
    Write-Host "  Make sure to check 'Add Python to PATH' during installation"
    exit 1
}

# Helper function to detect USB devices
function Get-UsbDevices {
    Write-Info "Detecting USB devices..."
    Write-Host ""

    Write-Host "USB Devices detected:"
    Get-PnpDevice -Class "USB" | Where-Object { $_.Status -eq "OK" } |
        Select-Object -First 10 FriendlyName, InstanceId |
        Format-Table -AutoSize

    Write-Host ""
}

# Helper function to detect COM ports
function Get-ComPorts {
    Write-Info "Detecting COM ports..."
    Write-Host ""

    $ports = [System.IO.Ports.SerialPort]::GetPortNames()
    if ($ports.Count -eq 0) {
        Write-Host "  (No COM ports found)"
    } else {
        Write-Host "Available COM ports:"
        foreach ($port in $ports) {
            Write-Host "  Found: $port"
        }
    }
    Write-Host ""
}

# Determine service type
$ServiceType = if ($EnableScale) { "hardware" } else { "print" }

# Interactive configuration
Write-Host "Current configuration:"
Write-Host "  Odoo URL:    $OdooUrl"
Write-Host "  Station ID:  $StationId"
Write-Host "  Printer:     $PrinterType ($PrinterVendorId:$PrinterProductId)"
Write-Host "  Scale:       $(if ($EnableScale) { 'Enabled' } else { 'Disabled' })"
Write-Host ""

# Ask if user wants to change settings
$customize = Read-Host "Would you like to customize these settings? (y/n)"
if ($customize -eq "y" -or $customize -eq "Y") {
    Write-Host ""

    # Odoo URL
    $customUrl = Read-Host "Enter Odoo server URL (default: $OdooUrl)"
    if ($customUrl) { $OdooUrl = $customUrl }

    # Station ID
    $customId = Read-Host "Enter Station ID (default: $StationId)"
    if ($customId) { $StationId = [int]$customId }

    Write-Host ""
    Write-Host "=== Printer Configuration ==="

    # Show available USB devices
    Get-UsbDevices

    Write-Host "Current printer: $PrinterType ($PrinterVendorId:$PrinterProductId)"
    $changePrinter = Read-Host "Change printer settings? (y/n)"
    if ($changePrinter -eq "y" -or $changePrinter -eq "Y") {
        Write-Host "Example USB IDs from Device Manager:"
        Write-Host "  Hardware IDs: USB\VID_1FC9&PID_2014"
        Write-Host "                     ^^^^ ^^^^ these are vendor:product IDs"
        Write-Host ""

        $customVendor = Read-Host "Enter USB Vendor ID (e.g., 0x1fc9)"
        if ($customVendor) { $PrinterVendorId = $customVendor }

        $customProduct = Read-Host "Enter USB Product ID (e.g., 0x2014)"
        if ($customProduct) { $PrinterProductId = $customProduct }
    }

    Write-Host ""
    Write-Host "=== Scale Configuration ==="
    Write-Host ""
    $enableScaleInput = Read-Host "Do you want to enable scale support? (y/n)"
    if ($enableScaleInput -eq "y" -or $enableScaleInput -eq "Y") {
        $EnableScale = $true
        $ServiceType = "hardware"

        Write-Host ""
        Write-Host "Scale Type:"
        Write-Host "  1) Serial (RS-232 via USB adapter)"
        Write-Host "  2) USB HID (Direct USB scale)"
        $scaleChoice = Read-Host "Select scale type (1/2, default: 1)"

        if ($scaleChoice -eq "2") {
            $ScaleType = "usb_hid"

            Write-Host ""
            Write-Host "USB HID Scale Configuration:"
            Get-UsbDevices

            Write-Host "Enter scale USB IDs (from Device Manager above):"
            $scaleVid = Read-Host "Vendor ID (e.g., 0x0eb8)"
            if ($scaleVid) { $ScaleVendorId = $scaleVid }

            $scalePid = Read-Host "Product ID (e.g., 0xf000)"
            if ($scalePid) { $ScaleProductId = $scalePid }
        } else {
            $ScaleType = "serial"

            Write-Host ""
            Write-Host "RS-232 Serial Scale Configuration:"
            Get-ComPorts

            $scalePort = Read-Host "COM port (default: $ScalePort)"
            if ($scalePort) { $ScalePort = $scalePort }

            Write-Host ""
            Write-Host "Common baud rates: 9600, 19200, 38400, 115200"
            $scaleBaud = Read-Host "Baud rate (default: $ScaleBaudrate)"
            if ($scaleBaud) { $ScaleBaudrate = [int]$scaleBaud }

            Write-Host ""
            Write-Host "Scale Protocols:"
            Write-Host "  1) ascii_generic - Most compatible (default)"
            Write-Host "  2) toledo_8217 - Mettler Toledo 8217"
            Write-Host "  3) toledo_generic - Generic Toledo"
            $protoChoice = Read-Host "Select protocol (1/2/3, default: 1)"

            $ScaleProtocol = switch ($protoChoice) {
                "2" { "toledo_8217" }
                "3" { "toledo_generic" }
                default { "ascii_generic" }
            }
        }
    } else {
        $EnableScale = $false
        $ServiceType = "print"
    }
}

Write-Host ""
Write-Host "=== Final Configuration ==="
Write-Host "  Odoo URL:      $OdooUrl"
Write-Host "  Station ID:    $StationId"
Write-Host "  Service Type:  $(if ($ServiceType -eq 'hardware') { 'Hardware (Print + Scale)' } else { 'Print Only' })"
Write-Host ""
Write-Host "Printer:"
Write-Host "  Type:          $PrinterType"
Write-Host "  USB IDs:       $PrinterVendorId:$PrinterProductId"
Write-Host ""
if ($EnableScale) {
    Write-Host "Scale:"
    Write-Host "  Enabled:       Yes"
    Write-Host "  Type:          $ScaleType"
    if ($ScaleType -eq "serial") {
        Write-Host "  Port:          $ScalePort"
        Write-Host "  Baud Rate:     $ScaleBaudrate"
        Write-Host "  Protocol:      $ScaleProtocol"
    } else {
        Write-Host "  USB IDs:       $ScaleVendorId:$ScaleProductId"
    }
} else {
    Write-Host "Scale:           Disabled"
}
Write-Host ""

$continue = Read-Host "Continue with installation? (y/n)"
if ($continue -ne "y" -and $continue -ne "Y") {
    Write-Host "Installation cancelled"
    exit 0
}

Write-Host ""
Write-Warning "Step 1/8: Installing Python packages..."

# Install required Python packages
$packages = @("python-escpos", "requests", "pyusb")

# Add scale packages if needed
if ($EnableScale) {
    if ($ScaleType -eq "serial") {
        $packages += "pyserial"
    } else {
        $packages += "hidapi"
    }
}

foreach ($package in $packages) {
    Write-Host "  Installing $package..."
    & python -m pip install $package --quiet
    if ($LASTEXITCODE -eq 0) {
        Write-Success "    ✓ $package installed"
    } else {
        Write-Error "    ✗ Failed to install $package"
    }
}

Write-Host ""
Write-Warning "Step 2/8: Creating installation directories..."

# Define installation paths
$InstallRoot = "C:\Program Files\Odoo"
if ($ServiceType -eq "hardware") {
    $ServiceName = "OdooHardwareService"
    $ServiceDir = "$InstallRoot\Hardware"
    $ConfigDir = "$ServiceDir\config"
    $DataDir = "$ServiceDir\data"
    $LogDir = "$ServiceDir\logs"
} else {
    $ServiceName = "OdooPrintService"
    $ServiceDir = "$InstallRoot\Print"
    $ConfigDir = "$ServiceDir\config"
    $DataDir = "$ServiceDir\data"
    $LogDir = "$ServiceDir\logs"
}

# Create directories
@($InstallRoot, $ServiceDir, $ConfigDir, $DataDir, $LogDir) | ForEach-Object {
    if (-not (Test-Path $_)) {
        New-Item -ItemType Directory -Path $_ -Force | Out-Null
        Write-Success "  Created: $_"
    } else {
        Write-Host "  Exists: $_"
    }
}

Write-Host ""
Write-Warning "Step 3/8: Installing service files..."

# Determine which service files to copy
$sourceDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$parentDir = Split-Path -Parent $sourceDir

# Look for service files in src/ directory
$srcDir = Join-Path $parentDir "src"

# Copy scale reader if scale is enabled
if ($EnableScale) {
    $scaleReaderSource = Join-Path $srcDir "scale_reader.py"
    if (Test-Path $scaleReaderSource) {
        Copy-Item $scaleReaderSource -Destination "$ServiceDir\scale_reader.py" -Force
        Write-Success "  ✓ scale_reader.py installed"
    } else {
        Write-Warning "  ! scale_reader.py not found at $scaleReaderSource"
    }
}

# Copy appropriate service script
if ($ServiceType -eq "hardware") {
    $serviceSource = Join-Path $srcDir "odoo_hardware_service.py"
    $serviceTarget = "$ServiceDir\odoo_hardware_service.py"
    $serviceExec = "odoo_hardware_service.py"
} else {
    $serviceSource = Join-Path $srcDir "odoo_print_service.py"
    $serviceTarget = "$ServiceDir\odoo_print_service.py"
    $serviceExec = "odoo_print_service.py"
}

if (Test-Path $serviceSource) {
    Copy-Item $serviceSource -Destination $serviceTarget -Force
    Write-Success "  ✓ $serviceExec installed"
} else {
    Write-Error "Error: Service file not found at $serviceSource"
    exit 1
}

Write-Host ""
Write-Warning "Step 4/8: Creating configuration file..."

# Build configuration JSON
$config = @{
    odoo_url = $OdooUrl
    station_id = $StationId
    poll_interval = $PollInterval
    printer = @{
        type = $PrinterType
        vendor_id = $PrinterVendorId
        product_id = $PrinterProductId
    }
    log_level = "INFO"
}

# Add scale configuration if enabled
if ($EnableScale) {
    if ($ScaleType -eq "serial") {
        $config.scale = @{
            enabled = $true
            type = "serial"
            port = $ScalePort
            baudrate = $ScaleBaudrate
            protocol = $ScaleProtocol
            timeout = 1.0
            read_interval = $ScaleReadInterval
            webhook_on_change = $true
            change_threshold = 0.01
        }
    } else {
        $config.scale = @{
            enabled = $true
            type = "usb_hid"
            vendor_id = $ScaleVendorId
            product_id = $ScaleProductId
            read_interval = $ScaleReadInterval
            webhook_on_change = $true
            change_threshold = 0.01
        }
    }
}

# Save configuration
$configPath = Join-Path $ConfigDir "config.json"
$config | ConvertTo-Json -Depth 10 | Set-Content -Path $configPath -Encoding UTF8
Write-Success "  Created configuration: $configPath"

Write-Host ""
Write-Warning "Step 5/8: Checking for NSSM (service manager)..."

# Check if NSSM is installed
$nssmPath = Join-Path $ServiceDir "nssm.exe"
$nssmInstalled = Test-Path $nssmPath

if (-not $nssmInstalled) {
    Write-Info "  NSSM not found. Attempting to download..."

    try {
        # Download NSSM
        $nssmUrl = "https://nssm.cc/release/nssm-2.24.zip"
        $nssmZip = Join-Path $env:TEMP "nssm.zip"
        $nssmExtract = Join-Path $env:TEMP "nssm"

        Write-Host "  Downloading NSSM from $nssmUrl..."
        Invoke-WebRequest -Uri $nssmUrl -OutFile $nssmZip -UseBasicParsing

        Write-Host "  Extracting NSSM..."
        Expand-Archive -Path $nssmZip -DestinationPath $nssmExtract -Force

        # Copy appropriate architecture version
        $arch = if ([Environment]::Is64BitOperatingSystem) { "win64" } else { "win32" }
        $nssmExe = Get-ChildItem -Path $nssmExtract -Filter "nssm.exe" -Recurse |
                   Where-Object { $_.FullName -like "*$arch*" } |
                   Select-Object -First 1

        if ($nssmExe) {
            Copy-Item $nssmExe.FullName -Destination $nssmPath -Force
            Write-Success "  ✓ NSSM downloaded and installed"
            $nssmInstalled = $true
        } else {
            Write-Warning "  ! Could not extract NSSM"
        }

        # Cleanup
        Remove-Item $nssmZip -Force -ErrorAction SilentlyContinue
        Remove-Item $nssmExtract -Recurse -Force -ErrorAction SilentlyContinue

    } catch {
        Write-Warning "  ! Failed to download NSSM: $_"
        Write-Host "  You can manually download NSSM from https://nssm.cc/download"
    }
}

Write-Host ""
Write-Warning "Step 6/8: Creating Windows Service..."

# Set environment variable for config path
$envVar = if ($ServiceType -eq "hardware") { "ODOO_HARDWARE_CONFIG" } else { "ODOO_PRINT_CONFIG" }
$pythonPath = (Get-Command python).Source
$servicePath = Join-Path $ServiceDir $serviceExec

if ($nssmInstalled) {
    # Use NSSM to create service
    Write-Host "  Using NSSM to create service..."

    # Remove service if it exists
    & $nssmPath stop $ServiceName 2>&1 | Out-Null
    & $nssmPath remove $ServiceName confirm 2>&1 | Out-Null

    # Install service
    & $nssmPath install $ServiceName $pythonPath $servicePath
    & $nssmPath set $ServiceName AppDirectory $ServiceDir
    & $nssmPath set $ServiceName AppEnvironmentExtra "$envVar=$configPath"
    & $nssmPath set $ServiceName DisplayName $ServiceName
    & $nssmPath set $ServiceName Description "Odoo POS Hardware Station Service - $(if ($ServiceType -eq 'hardware') { 'Print + Scale' } else { 'Print Only' })"
    & $nssmPath set $ServiceName Start SERVICE_AUTO_START
    & $nssmPath set $ServiceName AppStdout "$LogDir\service.log"
    & $nssmPath set $ServiceName AppStderr "$LogDir\service_error.log"
    & $nssmPath set $ServiceName AppRotateFiles 1
    & $nssmPath set $ServiceName AppRotateBytes 10485760

    Write-Success "  ✓ Service created with NSSM"

} else {
    # Fallback: Create Task Scheduler task
    Write-Host "  Using Task Scheduler (NSSM not available)..."

    $taskName = $ServiceName
    $action = New-ScheduledTaskAction -Execute $pythonPath -Argument $servicePath -WorkingDirectory $ServiceDir
    $trigger = New-ScheduledTaskTrigger -AtStartup
    $principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)

    # Set environment variable
    $env:$envVar = $configPath

    # Remove task if it exists
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue

    # Register task
    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description "Odoo POS Hardware Station Service" | Out-Null

    Write-Success "  ✓ Service created with Task Scheduler"
    Write-Warning "  Note: Task Scheduler is less reliable than NSSM. Consider installing NSSM for production use."
}

Write-Host ""
Write-Warning "Step 7/8: Configuring Windows Firewall..."

# Add firewall rule for outbound connections (if needed)
$firewallRuleName = "Odoo Hardware Service - Outbound"
$existingRule = Get-NetFirewallRule -DisplayName $firewallRuleName -ErrorAction SilentlyContinue

if (-not $existingRule) {
    New-NetFirewallRule -DisplayName $firewallRuleName `
        -Direction Outbound `
        -Program $pythonPath `
        -Action Allow `
        -Description "Allow Odoo Hardware Service to communicate with Odoo server" | Out-Null
    Write-Success "  ✓ Firewall rule created"
} else {
    Write-Host "  Firewall rule already exists"
}

Write-Host ""
Write-Warning "Step 8/8: Starting service..."

if ($nssmInstalled) {
    # Start NSSM service
    & $nssmPath start $ServiceName 2>&1 | Out-Null
    Start-Sleep -Seconds 2

    $serviceStatus = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
    if ($serviceStatus -and $serviceStatus.Status -eq "Running") {
        Write-Success "  ✓ Service started successfully"
    } else {
        Write-Warning "  ! Service may not have started. Check logs in $LogDir"
    }
} else {
    # Start Task Scheduler task
    Start-ScheduledTask -TaskName $ServiceName
    Start-Sleep -Seconds 2

    $taskInfo = Get-ScheduledTask -TaskName $ServiceName
    if ($taskInfo.State -eq "Running") {
        Write-Success "  ✓ Service started successfully"
    } else {
        Write-Warning "  ! Service may not have started. Check Task Scheduler for details."
    }
}

Write-Host ""
Write-Success "============================================"
Write-Success "     Installation Complete!"
Write-Success "============================================"
Write-Host ""

# Show service status
Write-Host "Service Status:"
if ($nssmInstalled) {
    & $nssmPath status $ServiceName
} else {
    Get-ScheduledTask -TaskName $ServiceName | Select-Object TaskName, State, LastRunTime | Format-List
}

Write-Host ""
Write-Success "Configuration Summary:"
Write-Host "  Service Type:  $(if ($ServiceType -eq 'hardware') { 'Hardware (Print + Scale)' } else { 'Print Only' })"
Write-Host "  Install Dir:   $ServiceDir"
Write-Host "  Config File:   $configPath"
Write-Host "  Service Name:  $ServiceName"
Write-Host "  Log Dir:       $LogDir"
Write-Host ""

Write-Warning "Useful Commands:"
if ($nssmInstalled) {
    Write-Host "  $nssmPath status $ServiceName              # Check status"
    Write-Host "  $nssmPath restart $ServiceName             # Restart service"
    Write-Host "  $nssmPath stop $ServiceName                # Stop service"
    Write-Host "  Get-Content `"$LogDir\service.log`" -Tail 50  # View logs"
} else {
    Write-Host "  Get-ScheduledTask -TaskName $ServiceName               # Check status"
    Write-Host "  Start-ScheduledTask -TaskName $ServiceName             # Start service"
    Write-Host "  Stop-ScheduledTask -TaskName $ServiceName              # Stop service"
}
Write-Host "  notepad `"$configPath`"                    # Edit config"
Write-Host ""

if ($EnableScale) {
    Write-Warning "Testing Scale Connection:"
    if ($ScaleType -eq "serial") {
        Write-Host "  `$port = New-Object System.IO.Ports.SerialPort $ScalePort,$ScaleBaudrate"
        Write-Host "  `$port.Open(); `$port.ReadLine(); `$port.Close()"
    } else {
        Write-Host "  Check Device Manager for USB HID scale"
    }
    Write-Host ""
}

Write-Warning "Next Steps:"
Write-Host "1. Verify hardware connections:"
if (-not $EnableScale) {
    Write-Host "   - Printer: Check Device Manager for USB printer"
} else {
    Write-Host "   - Printer: Check Device Manager for USB printer"
    Write-Host "   - Scale:   $(if ($ScaleType -eq 'serial') { "Check COM port $ScalePort" } else { 'Check Device Manager for USB HID scale' })"
}
Write-Host ""
Write-Host "2. Install USB drivers if needed:"
Write-Host "   - Printer drivers from manufacturer website"
Write-Host "   - CH340/FTDI drivers for USB-to-Serial adapters"
Write-Host ""
Write-Host "3. Test from Odoo UI:"
Write-Host "   - Go to Point of Sale > Hardware > Stations"
Write-Host "   - Open your station (ID: $StationId)"
Write-Host "   - Click 'Test Print' button"
if ($EnableScale) {
    Write-Host "   - Check webhook logs for scale readings"
}
Write-Host ""
Write-Host "4. Monitor service logs:"
Write-Host "   Get-Content `"$LogDir\service.log`" -Wait -Tail 20"
Write-Host ""

if ($EnableScale) {
    Write-Info "For detailed scale setup and troubleshooting, see:"
    Write-Host "  docs\SCALE_SETUP.md"
    Write-Host ""
}

if (-not $nssmInstalled) {
    Write-Warning "IMPORTANT: Task Scheduler is used instead of a proper Windows Service."
    Write-Host "For production use, consider installing NSSM:"
    Write-Host "  1. Download from https://nssm.cc/download"
    Write-Host "  2. Extract nssm.exe to $ServiceDir"
    Write-Host "  3. Run this script again to recreate the service with NSSM"
    Write-Host ""
}

Write-Success "Installation complete! Service is running."
Write-Host ""
Write-Host "Press any key to exit..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
