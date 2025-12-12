# Windows Scale Setup Guide - Odoo POS Hardware Station

Complete guide for setting up weight scales on Windows 10/11 for the Odoo POS Hardware Station.

**Status:** Windows 10/11 Native Support
**Platform:** Windows (For Linux, see [SCALE_SETUP.md](SCALE_SETUP.md))

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Supported Scale Types](#supported-scale-types)
3. [Quick Start](#quick-start)
4. [Hardware Identification](#hardware-identification)
5. [Driver Installation](#driver-installation)
6. [Serial Scale Setup (RS-232)](#serial-scale-setup-rs-232)
7. [USB HID Scale Setup](#usb-hid-scale-setup)
8. [Configuration](#configuration)
9. [Testing](#testing)
10. [Troubleshooting](#troubleshooting)
11. [Advanced Topics](#advanced-topics)

---

## Prerequisites

### Required Software

- **Windows 10/11** (64-bit recommended)
- **Python 3.10+** installed and added to PATH
  - Download from: https://www.python.org/downloads/
  - ✅ Check "Add Python to PATH" during installation
- **Administrator privileges**
- **PowerShell 5.1+** (comes with Windows)

### Required Python Packages

```powershell
# For Serial (RS-232) Scales
pip install pyserial

# For USB HID Scales
pip install hidapi

# Already installed if you ran install_station.ps1
pip install python-escpos requests pyusb
```

### Hardware Requirements

- **Serial Scale (RS-232):**
  - USB-to-Serial adapter (CH340, FTDI, or Prolific chipset)
  - RS-232 cable (DB9 or custom connector)
  - Available USB port

- **USB HID Scale:**
  - Direct USB connection
  - HID-compatible scale (most modern USB scales)
  - Available USB port

---

## Supported Scale Types

| Type | Protocol | Connection | Windows Support | Complexity |
|------|----------|------------|-----------------|------------|
| **USB HID** | HID Standard | Direct USB | ✅ Native | ⭐ Easy |
| **RS-232 Serial** | ASCII Generic | USB-to-Serial | ✅ Via drivers | ⭐⭐ Medium |
| **RS-232 Serial** | Toledo 8217 | USB-to-Serial | ✅ Via drivers | ⭐⭐ Medium |
| **RS-232 Serial** | Toledo Generic | USB-to-Serial | ✅ Via drivers | ⭐⭐ Medium |
| **Network Scale** | TCP/IP | Ethernet | ⏳ Phase 3 | ⭐⭐⭐ Advanced |

---

## Quick Start

### Automated Installation (Recommended)

```powershell
# Open PowerShell as Administrator

# Enable script execution
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# Run installer with scale support
cd odoo_box\scripts
.\install_station.ps1 -EnableScale
```

The installer will:
- ✅ Detect available COM ports
- ✅ Prompt for scale type and configuration
- ✅ Install required Python packages
- ✅ Create configuration file
- ✅ Set up Windows Service

---

## Hardware Identification

### Method 1: Device Manager (GUI)

**Step-by-step:**

1. Press `Win + X` → Select **"Device Manager"**

2. **For Serial Scales:**
   - Expand **"Ports (COM & LPT)"**
   - Look for your USB-to-Serial adapter
   - Note the COM port (e.g., **COM3**, **COM5**)
   - Common names: "USB-SERIAL CH340", "USB Serial Port", "Prolific USB-to-Serial"

3. **For USB HID Scales:**
   - Expand **"Human Interface Devices"**
   - Look for entries like "USB Input Device" or scale manufacturer name
   - Right-click → **Properties** → **Details** tab
   - Select **"Hardware Ids"** from dropdown
   - Look for: `HID\VID_xxxx&PID_yyyy`

**Finding Hardware IDs:**

![Device Manager Example]

```
Example Hardware ID:
HID\VID_0EB8&PID_F000&REV_0100

Breaking it down:
- VID_0EB8  →  Vendor ID = 0x0eb8
- PID_F000  →  Product ID = 0xf000
```

### Method 2: PowerShell (Command Line)

**List all COM ports:**

```powershell
# Get all serial ports
[System.IO.Ports.SerialPort]::GetPortNames()
```

**Output example:**
```
COM3
COM5
```

**Get detailed COM port information:**

```powershell
Get-WmiObject Win32_SerialPort | Select-Object Name, DeviceID, Description | Format-Table -AutoSize
```

**Output example:**
```
Name                          DeviceID  Description
----                          --------  -----------
USB-SERIAL CH340 (COM3)       COM3      USB-SERIAL CH340
Prolific USB-to-Serial (COM5) COM5      Prolific USB-to-Serial Comm Port
```

**List USB HID devices:**

```powershell
Get-PnpDevice -Class "HIDClass" | Where-Object {$_.Status -eq "OK"} |
  Select-Object FriendlyName, InstanceId | Format-Table -AutoSize
```

**Get USB device details:**

```powershell
Get-PnpDevice | Where-Object {$_.InstanceId -like "*VID*"} |
  Select-Object FriendlyName, InstanceId | Out-GridView
```

---

## Driver Installation

### USB-to-Serial Drivers (for RS-232 Scales)

Most USB-to-Serial adapters require drivers. Windows 10/11 includes drivers for some chipsets, but manual installation may be needed.

#### CH340/CH341 Drivers (Most Common)

**Download:**
- Official: http://www.wch.cn/downloads/CH341SER_ZIP.html
- Alternative: Search "CH340 driver Windows 10" on manufacturer site

**Installation:**
1. Download the ZIP file
2. Extract to a folder
3. Right-click **CH341SER.INF** → **Install**
4. Or run **SETUP.EXE**
5. **Reboot Windows**
6. Verify in Device Manager → Ports (COM & LPT)

#### FTDI Drivers

**Download:**
- Official: https://ftdichip.com/drivers/vcp-drivers/

**Installation:**
1. Download appropriate installer for your Windows version
2. Run installer as Administrator
3. Follow prompts
4. **Reboot Windows**

#### Prolific PL2303 Drivers

**Download:**
- Official: http://www.prolific.com.tw/US/ShowProduct.aspx?p_id=225&pcid=41

**Warning:** Many counterfeit PL2303 chips exist. Official drivers may not work with clones.

**Installation:**
1. Download latest driver
2. Uninstall old driver if present (Device Manager → Uninstall)
3. Run installer
4. **Reboot Windows**

### USB HID Scales (No Driver Usually Needed)

Most USB HID scales work natively in Windows 10/11 without drivers. Windows automatically installs generic HID drivers.

**Verify HID installation:**

```powershell
# Check if scale appears as HID device
Get-PnpDevice -Class "HIDClass" | Where-Object {$_.Status -eq "OK"}
```

---

## Serial Scale Setup (RS-232)

### Step 1: Connect Hardware

1. **Connect scale to USB-to-Serial adapter**
   - DB9 connector or custom cable
   - Verify cable pinout matches scale documentation
   - Common pinouts:
     - Pin 2: RX (Receive Data)
     - Pin 3: TX (Transmit Data)
     - Pin 5: GND (Ground)

2. **Plug USB adapter into computer**

3. **Wait for Windows to detect device**
   - Check Device Manager for new COM port
   - Note the COM port number (e.g., COM3)

### Step 2: Identify COM Port

```powershell
# List all COM ports
[System.IO.Ports.SerialPort]::GetPortNames()
```

### Step 3: Determine Scale Settings

Check your scale's manual for:
- **Baud Rate:** Usually 9600, 19200, or 38400
- **Data Bits:** Usually 8
- **Parity:** Usually None
- **Stop Bits:** Usually 1
- **Protocol:** ASCII or Binary

**Common configurations:**

| Scale Model | Baud Rate | Protocol | Notes |
|-------------|-----------|----------|-------|
| Mettler Toledo 8217 | 9600 | Toledo 8217 | 8-N-1 |
| Generic Retail Scale | 9600 | ASCII Generic | 8-N-1 |
| CAS AP-1 | 9600 | ASCII | 8-N-1 |
| Avery Berkel | 9600 | ASCII | 8-N-1 |

### Step 4: Test COM Port Connection

```powershell
# Create test script
@'
$port = New-Object System.IO.Ports.SerialPort
$port.PortName = "COM3"        # Change to your COM port
$port.BaudRate = 9600          # Change to your baud rate
$port.DataBits = 8
$port.Parity = [System.IO.Ports.Parity]::None
$port.StopBits = [System.IO.Ports.StopBits]::One
$port.ReadTimeout = 1000

try {
    $port.Open()
    Write-Host "Port opened successfully" -ForegroundColor Green

    # Place weight on scale, then:
    Write-Host "Reading from scale (place weight on scale)..." -ForegroundColor Yellow

    for ($i = 0; $i -lt 10; $i++) {
        try {
            $data = $port.ReadLine()
            Write-Host "Received: $data" -ForegroundColor Cyan
        } catch {
            Write-Host "." -NoNewline
        }
        Start-Sleep -Milliseconds 500
    }
} catch {
    Write-Host "Error: $_" -ForegroundColor Red
} finally {
    if ($port.IsOpen) {
        $port.Close()
        Write-Host "`nPort closed" -ForegroundColor Green
    }
}
'@ | Set-Content -Path test_serial.ps1

# Run test
.\test_serial.ps1
```

**Expected output (when weight placed on scale):**
```
Port opened successfully
Reading from scale (place weight on scale)...
Received:    2.500 kg
Received:    2.500 kg
Received:    2.500 kg
Port closed
```

### Step 5: Configure Service

Create or edit configuration file:

**Location:** `C:\Program Files\Odoo\Hardware\config\config.json`

```json
{
  "odoo_url": "http://192.168.1.50:8069",
  "database": "your_database",
  "station_id": 1,
  "poll_interval": 5,
  "printer": {
    "type": "usb",
    "vendor_id": "0x1fc9",
    "product_id": "0x2014"
  },
  "scale": {
    "enabled": true,
    "type": "serial",
    "port": "COM3",
    "baudrate": 9600,
    "protocol": "ascii_generic",
    "timeout": 1.0,
    "read_interval": 0.5,
    "webhook_on_change": true,
    "change_threshold": 0.01
  },
  "log_level": "DEBUG"
}
```

**Protocol options:**
- `"ascii_generic"` - Most compatible, works with most scales
- `"toledo_8217"` - Mettler Toledo 8217 specific
- `"toledo_generic"` - Generic Toledo protocol

**Configuration parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `enabled` | boolean | false | Enable scale support |
| `type` | string | - | "serial" for RS-232 scales |
| `port` | string | - | COM port (e.g., "COM3") |
| `baudrate` | integer | 9600 | Communication speed |
| `protocol` | string | ascii_generic | Scale protocol |
| `timeout` | float | 1.0 | Read timeout in seconds |
| `read_interval` | float | 0.5 | Time between reads (seconds) |
| `webhook_on_change` | boolean | true | Only send when weight changes |
| `change_threshold` | float | 0.01 | Minimum change to trigger webhook (kg) |

---

## USB HID Scale Setup

### Step 1: Connect Hardware

1. **Plug USB scale directly into computer**
2. **Wait for Windows to detect**
   - Windows will automatically install HID drivers
   - No additional drivers usually needed

### Step 2: Identify USB Device

**Using Device Manager:**

1. Open Device Manager (`Win + X` → Device Manager)
2. Expand **"Human Interface Devices"**
3. Right-click your scale → **Properties**
4. **Details** tab → Select **"Hardware Ids"**
5. Look for: `HID\VID_xxxx&PID_yyyy`

**Example:**
```
HID\VID_0EB8&PID_F000&REV_0100
VID = 0x0eb8
PID = 0xf000
```

**Using PowerShell:**

```powershell
Get-PnpDevice -Class "HIDClass" |
  Where-Object {$_.FriendlyName -like "*scale*" -or $_.FriendlyName -like "*balance*"} |
  Select-Object FriendlyName, InstanceId
```

### Step 3: Test USB HID Access

```powershell
# Install hidapi if not already installed
pip install hidapi

# Test script
python -c @"
import hid

# List all HID devices
print('Available HID devices:')
for device in hid.enumerate():
    print(f'VID: 0x{device['vendor_id']:04x}, PID: 0x{device['product_id']:04x}')
    print(f'  Product: {device['product_string']}')
    print(f'  Manufacturer: {device['manufacturer_string']}')
    print()

# Try to open your scale (replace with your VID/PID)
try:
    scale = hid.device()
    scale.open(0x0eb8, 0xf000)  # Replace with your IDs
    print('Scale opened successfully!')

    # Read data
    print('Reading weight (place item on scale)...')
    for i in range(10):
        data = scale.read(64, timeout_ms=1000)
        if data:
            print(f'Raw data: {data}')

    scale.close()
except Exception as e:
    print(f'Error: {e}')
"@
```

### Step 4: Configure Service

**Location:** `C:\Program Files\Odoo\Hardware\config\config.json`

```json
{
  "odoo_url": "http://192.168.1.50:8069",
  "database": "your_database",
  "station_id": 1,
  "poll_interval": 5,
  "printer": {
    "type": "usb",
    "vendor_id": "0x1fc9",
    "product_id": "0x2014"
  },
  "scale": {
    "enabled": true,
    "type": "usb_hid",
    "vendor_id": "0x0eb8",
    "product_id": "0xf000",
    "read_interval": 0.5,
    "webhook_on_change": true,
    "change_threshold": 0.01
  },
  "log_level": "DEBUG"
}
```

**Configuration parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `enabled` | boolean | false | Enable scale support |
| `type` | string | - | "usb_hid" for USB HID scales |
| `vendor_id` | string | - | USB Vendor ID (hex) |
| `product_id` | string | - | USB Product ID (hex) |
| `read_interval` | float | 0.5 | Time between reads (seconds) |
| `webhook_on_change` | boolean | true | Only send when weight changes |
| `change_threshold` | float | 0.01 | Minimum change to trigger (kg) |

---

## Configuration

### Complete Configuration Examples

#### Example 1: Printer + Serial Scale (Most Common)

```json
{
  "odoo_url": "http://192.168.1.100:8069",
  "database": "pos_production",
  "station_id": 1,
  "poll_interval": 5,
  "printer": {
    "type": "usb",
    "vendor_id": "0x1fc9",
    "product_id": "0x2014"
  },
  "scale": {
    "enabled": true,
    "type": "serial",
    "port": "COM3",
    "baudrate": 9600,
    "protocol": "ascii_generic",
    "timeout": 1.0,
    "read_interval": 0.5,
    "webhook_on_change": true,
    "change_threshold": 0.01
  },
  "log_level": "INFO"
}
```

#### Example 2: Printer + USB HID Scale

```json
{
  "odoo_url": "http://192.168.1.100:8069",
  "database": "pos_production",
  "station_id": 2,
  "poll_interval": 5,
  "printer": {
    "type": "usb",
    "vendor_id": "0x1fc9",
    "product_id": "0x2014"
  },
  "scale": {
    "enabled": true,
    "type": "usb_hid",
    "vendor_id": "0x0eb8",
    "product_id": "0xf000",
    "read_interval": 0.5,
    "webhook_on_change": true,
    "change_threshold": 0.01
  },
  "log_level": "INFO"
}
```

#### Example 3: Mettler Toledo 8217 Scale

```json
{
  "odoo_url": "http://192.168.1.100:8069",
  "database": "pos_production",
  "station_id": 3,
  "poll_interval": 5,
  "printer": {
    "type": "usb",
    "vendor_id": "0x1fc9",
    "product_id": "0x2014"
  },
  "scale": {
    "enabled": true,
    "type": "serial",
    "port": "COM5",
    "baudrate": 9600,
    "protocol": "toledo_8217",
    "timeout": 1.0,
    "read_interval": 0.5,
    "webhook_on_change": true,
    "change_threshold": 0.01
  },
  "log_level": "DEBUG"
}
```

### Configuration Best Practices

**For stable weight readings:**
```json
"scale": {
  "webhook_on_change": true,
  "change_threshold": 0.01,    // 10 grams minimum change
  "read_interval": 0.5         // Read twice per second
}
```

**For continuous weight monitoring:**
```json
"scale": {
  "webhook_on_change": false,  // Send every reading
  "read_interval": 0.2         // Read 5 times per second
}
```

**For debugging:**
```json
{
  "log_level": "DEBUG"          // Shows detailed scale readings
}
```

---

## Testing

### Test 1: Manual Service Test

Run the service manually to see real-time logs:

```powershell
# Open PowerShell as Administrator
cd "C:\Program Files\Odoo\Hardware"

# Set environment variable
$env:ODOO_HARDWARE_CONFIG = "C:\Program Files\Odoo\Hardware\config\config.json"

# Run service
python odoo_hardware_service.py
```

**Expected output:**
```
[INFO] Odoo Hardware Service Starting
[INFO] Config loaded from: C:\Program Files\Odoo\Hardware\config\config.json
[INFO] Station ID: 1
[INFO] Printer initialized: USB (0x1fc9:0x2014)
[INFO] Scale initialized: Serial COM3 @ 9600 baud
[INFO] Scale reading thread started
[INFO] Print polling thread started
[DEBUG] Scale raw: b'   2.500 kg\r\n'
[DEBUG] Parsed weight: 2.500 kg, stable: True
[INFO] Weight webhook sent: 2.500 kg
```

Press **Ctrl+C** to stop.

### Test 2: Scale Reading Only

Test just the scale reader module:

```powershell
python -c @"
import sys
sys.path.insert(0, 'C:/Program Files/Odoo/Hardware')

from scale_reader import create_scale_reader

# Serial scale config
config = {
    'type': 'serial',
    'port': 'COM3',
    'baudrate': 9600,
    'protocol': 'ascii_generic',
    'timeout': 1.0
}

# Or USB HID scale config:
# config = {
#     'type': 'usb_hid',
#     'vendor_id': '0x0eb8',
#     'product_id': '0xf000'
# }

scale = create_scale_reader(config)

print('Place weight on scale...')
for i in range(10):
    weight_data = scale.read()
    if weight_data:
        print(f'Weight: {weight_data['weight']:.3f} {weight_data['unit']}, Stable: {weight_data['stable']}')
    else:
        print('No reading')
    import time; time.sleep(0.5)
"@
```

### Test 3: Service Status Check

**If using NSSM:**

```powershell
cd "C:\Program Files\Odoo\Hardware"
.\nssm.exe status OdooHardwareService
```

**If using Task Scheduler:**

```powershell
Get-ScheduledTask -TaskName "OdooHardwareService" | Format-List
```

### Test 4: View Service Logs

```powershell
# View recent logs
Get-Content "C:\Program Files\Odoo\Hardware\logs\service.log" -Tail 50

# Monitor logs in real-time
Get-Content "C:\Program Files\Odoo\Hardware\logs\service.log" -Wait -Tail 20

# Filter for scale readings
Get-Content "C:\Program Files\Odoo\Hardware\logs\service.log" -Wait | Select-String "weight|scale"
```

### Test 5: Webhook Test from Odoo

1. Login to Odoo web interface
2. Go to **Point of Sale > Configuration > Hardware Stations**
3. Open your station
4. **Debug Menu** → **View Webhook Logs**
5. Place weight on scale
6. Check webhook log for weight readings:

```sql
SELECT * FROM pos_hardware_webhook_log
WHERE event_type = 'weight_reading'
ORDER BY timestamp DESC
LIMIT 10;
```

---

## Troubleshooting

### Issue: COM Port Not Found

**Symptoms:**
```
[ERROR] Failed to open COM port: COM3
[ERROR] Could not find a part of the path 'COM3'
```

**Solutions:**

1. **Verify COM port exists:**
   ```powershell
   [System.IO.Ports.SerialPort]::GetPortNames()
   ```

2. **Check Device Manager:**
   - Look for yellow warning icons in "Ports (COM & LPT)"
   - Update or reinstall driver

3. **Try different COM port:**
   - Unplug and replug USB adapter
   - Check if COM port number changed

4. **COM port > COM9:**
   Windows requires special syntax for ports > COM9:
   ```json
   "port": "\\\\.\\COM10"
   ```

### Issue: Access Denied to COM Port

**Symptoms:**
```
[ERROR] Access to the port 'COM3' is denied
```

**Solutions:**

1. **Close other applications using the port:**
   ```powershell
   # List processes using COM ports
   Get-Process | Where-Object {$_.Modules.ModuleName -like "*serial*"}
   ```

2. **Check if another service is running:**
   ```powershell
   Get-Service | Where-Object {$_.Name -like "*hardware*"}
   ```

3. **Restart the service:**
   ```powershell
   # If using NSSM:
   cd "C:\Program Files\Odoo\Hardware"
   .\nssm.exe restart OdooHardwareService
   ```

### Issue: No Weight Readings

**Symptoms:**
```
[DEBUG] Scale raw: b''
[WARNING] No data from scale
```

**Solutions:**

1. **Check cable connections**
   - Ensure scale is powered on
   - Verify cable is securely connected

2. **Verify baud rate:**
   Common baud rates: 9600, 19200, 38400
   ```json
   "baudrate": 19200  // Try different values
   ```

3. **Test with different protocol:**
   ```json
   "protocol": "toledo_generic"  // Instead of ascii_generic
   ```

4. **Check scale is transmitting:**
   - Some scales require manual transmission trigger
   - Check scale manual for "continuous transmission mode"

5. **Test with Windows terminal:**
   ```powershell
   # Using PuTTY or similar:
   # 1. Download PuTTY
   # 2. Select "Serial"
   # 3. COM port: COM3, Speed: 9600
   # 4. Open connection
   # 5. Place weight on scale
   # 6. Verify you see data
   ```

### Issue: Incorrect Weight Values

**Symptoms:**
```
[DEBUG] Parsed weight: 999999.000 kg
[DEBUG] Parsed weight: -0.001 kg
```

**Solutions:**

1. **Wrong protocol selected:**
   ```json
   // Try different protocol
   "protocol": "toledo_8217"  // Instead of ascii_generic
   ```

2. **Enable DEBUG logging:**
   ```json
   "log_level": "DEBUG"
   ```
   Check raw data format in logs.

3. **Scale not zeroed:**
   - Zero/tare the scale manually
   - Check scale calibration

### Issue: USB HID Scale Not Detected

**Symptoms:**
```
[ERROR] USB HID device not found: 0x0eb8:0xf000
```

**Solutions:**

1. **Verify vendor/product IDs:**
   ```powershell
   pip install hidapi
   python -c "import hid; [print(f'VID: 0x{d[\"vendor_id\"]:04x}, PID: 0x{d[\"product_id\"]:04x}') for d in hid.enumerate()]"
   ```

2. **Check Device Manager:**
   - Ensure device shows under "Human Interface Devices"
   - No yellow warning icons

3. **Try different USB port:**
   - Some USB 3.0 ports have issues with older HID devices
   - Try USB 2.0 port

4. **Install libusb (if needed):**
   Some HID devices need libusb backend.
   - Download from: https://github.com/libusb/libusb/releases
   - Extract `libusb-1.0.dll` to Python directory

### Issue: Service Won't Start

**Symptoms:**
- Service status shows "Stopped"
- No logs in log file

**Solutions:**

1. **Check Python path:**
   ```powershell
   # Verify Python is in PATH
   where.exe python

   # Should show something like:
   # C:\Python310\python.exe
   ```

2. **Verify config file exists:**
   ```powershell
   Test-Path "C:\Program Files\Odoo\Hardware\config\config.json"
   ```

3. **Check config JSON is valid:**
   ```powershell
   # Test JSON parsing
   Get-Content "C:\Program Files\Odoo\Hardware\config\config.json" | ConvertFrom-Json
   ```

4. **Run manually to see errors:**
   ```powershell
   cd "C:\Program Files\Odoo\Hardware"
   $env:ODOO_HARDWARE_CONFIG = ".\config\config.json"
   python odoo_hardware_service.py
   ```

5. **Check service configuration (NSSM):**
   ```powershell
   cd "C:\Program Files\Odoo\Hardware"
   .\nssm.exe dump OdooHardwareService
   ```

### Issue: Firewall Blocking Webhooks

**Symptoms:**
```
[ERROR] Webhook failed: Connection refused
[ERROR] Failed to send webhook to http://192.168.1.100:8069
```

**Solutions:**

1. **Check firewall rule:**
   ```powershell
   Get-NetFirewallRule -DisplayName "*Odoo*"
   ```

2. **Create firewall rule:**
   ```powershell
   $PythonPath = (Get-Command python).Source
   New-NetFirewallRule -DisplayName "Odoo Hardware Service - Outbound" `
     -Direction Outbound `
     -Program $PythonPath `
     -Action Allow
   ```

3. **Test network connectivity:**
   ```powershell
   # Ping Odoo server
   Test-NetConnection -ComputerName 192.168.1.100 -Port 8069
   ```

4. **Check Odoo server is reachable:**
   ```powershell
   Invoke-WebRequest -Uri "http://192.168.1.100:8069/web/health" -UseBasicParsing
   ```

---

## Advanced Topics

### Custom Scale Protocols

If your scale uses a custom protocol, you can modify `scale_reader.py`:

**Location:** `C:\Program Files\Odoo\Hardware\scale_reader.py`

```python
class CustomScaleReader:
    def __init__(self, config):
        self.port = serial.Serial(
            port=config['port'],
            baudrate=config['baudrate'],
            timeout=config.get('timeout', 1.0)
        )

    def read(self):
        """Read and parse custom scale data"""
        try:
            raw_data = self.port.readline()
            # Custom parsing logic here
            weight = self._parse_custom_format(raw_data)
            return {
                'weight': weight,
                'unit': 'kg',
                'stable': True
            }
        except Exception as e:
            return None
```

### Multiple Scales per Station

**Not currently supported**, but architecture allows extension:

```json
{
  "scales": [
    {
      "id": "scale_1",
      "type": "serial",
      "port": "COM3"
    },
    {
      "id": "scale_2",
      "type": "usb_hid",
      "vendor_id": "0x0eb8"
    }
  ]
}
```

Requires code modification in `odoo_hardware_service.py`.

### Network Scale Support (Phase 3)

TCP/IP network scales planned for Phase 3:

```json
{
  "scale": {
    "enabled": true,
    "type": "network",
    "host": "192.168.1.50",
    "port": 8001,
    "protocol": "tcp"
  }
}
```

### Debugging Tools

**COM Port Monitor:**
- Download "Free Serial Port Monitor" or similar
- Monitor all data transmitted on COM port
- Useful for reverse-engineering protocols

**USB Analyzer:**
- Use Wireshark with USBPcap
- Capture USB HID traffic
- Analyze data packets

**PowerShell Serial Terminal:**

```powershell
# Simple serial terminal
$port = New-Object System.IO.Ports.SerialPort "COM3", 9600
$port.Open()

while ($true) {
    if ($port.BytesToRead -gt 0) {
        $data = $port.ReadLine()
        Write-Host $data
    }
    Start-Sleep -Milliseconds 100
}

$port.Close()
```

---

## Quick Reference

### Common Commands

```powershell
# List COM ports
[System.IO.Ports.SerialPort]::GetPortNames()

# View service status
cd "C:\Program Files\Odoo\Hardware"
.\nssm.exe status OdooHardwareService

# Restart service
.\nssm.exe restart OdooHardwareService

# View logs
Get-Content "C:\Program Files\Odoo\Hardware\logs\service.log" -Wait -Tail 20

# Test scale manually
cd "C:\Program Files\Odoo\Hardware"
$env:ODOO_HARDWARE_CONFIG = ".\config\config.json"
python odoo_hardware_service.py

# Edit config
notepad "C:\Program Files\Odoo\Hardware\config\config.json"
```

### Config File Locations

| File | Windows Path |
|------|--------------|
| Config JSON | `C:\Program Files\Odoo\Hardware\config\config.json` |
| Service Script | `C:\Program Files\Odoo\Hardware\odoo_hardware_service.py` |
| Scale Reader | `C:\Program Files\Odoo\Hardware\scale_reader.py` |
| Service Logs | `C:\Program Files\Odoo\Hardware\logs\service.log` |
| Error Logs | `C:\Program Files\Odoo\Hardware\logs\service_error.log` |
| NSSM | `C:\Program Files\Odoo\Hardware\nssm.exe` |

---

## Additional Resources

- **Linux Scale Setup:** [SCALE_SETUP.md](SCALE_SETUP.md)
- **Installation Guide:** [scripts/README.md](../scripts/README.md)
- **Main Documentation:** [CLAUDE.md](../CLAUDE.md)
- **Python Serial Library:** https://pyserial.readthedocs.io/
- **HIDApi Documentation:** https://github.com/libusb/hidapi

---

## Support

**Having issues?**

1. Check this guide's [Troubleshooting](#troubleshooting) section
2. Review service logs for errors
3. Test hardware manually with PowerShell commands
4. Verify drivers are installed correctly
5. Check [scripts/README.md](../scripts/README.md) for common issues

**Common mistakes:**
- ❌ Wrong COM port number
- ❌ Incorrect baud rate
- ❌ Missing USB drivers
- ❌ Another application using COM port
- ❌ Invalid JSON in config file
- ❌ Wrong vendor/product IDs for USB HID
- ❌ Scale not in continuous transmission mode

---

**Last Updated:** December 2025
**Version:** 1.0.0
**Platform:** Windows 10/11
