# Odoo POS Hardware Station - Installation Scripts

This directory contains installation scripts for deploying Odoo POS Hardware Station on different platforms.

## 📁 Available Scripts

| Script | Platform | Description |
|--------|----------|-------------|
| `install_station_enhanced.sh` | Linux/WSL2 | Enhanced installer with scale support for Ubuntu/Debian |
| `install_station.ps1` | Windows | PowerShell installer for Windows 10/11 |
| `start_wsl_docker.ps1` | Windows | Starts WSL2, Docker, and Odoo automatically (for WSL2 installations) |
| `setup_wsl_autostart.ps1` | Windows | Configures Windows to auto-start WSL2/Docker/Odoo on boot |
| `setup_wsl_port_forwarding.ps1` | Windows | Sets up network port forwarding for WSL2 |
| `setup_docker_nopasswd.sh` | WSL2 | Configures passwordless Docker service startup |
| `test_scale.py` | All | Scale testing utility |

---

## 🐧 Linux/WSL2 Installation

### Prerequisites
- Ubuntu 20.04+ or Debian 11+
- Python 3.10+
- Root/sudo access

### Quick Start

```bash
cd odoo_box/scripts
sudo bash install_station_enhanced.sh
```

### With Parameters

```bash
sudo bash install_station_enhanced.sh \
  --odoo-url http://192.168.1.50:8069 \
  --station-id 2 \
  --enable-scale \
  --scale-type serial \
  --scale-port /dev/ttyUSB1
```

---

## 🪟 Windows Installation

### Prerequisites
- Windows 10/11
- Python 3.10+ (with pip) - [Download here](https://www.python.org/downloads/)
- Administrator privileges

### ⚠️ IMPORTANT: Execution Policy

Windows blocks PowerShell scripts by default. Before running the installer, you must enable script execution.

#### Option 1: Bypass for This Session (Recommended for Testing)

```powershell
# Open PowerShell as Administrator
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# Run the script
cd odoo_box\scripts
.\install_station.ps1
```

#### Option 2: Enable for Current User (Permanent)

```powershell
# Open PowerShell as Administrator
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned

# Run the script
cd odoo_box\scripts
.\install_station.ps1
```

#### Option 3: One-Time Bypass (Single Command)

```powershell
# Open PowerShell as Administrator
cd odoo_box\scripts
powershell.exe -ExecutionPolicy Bypass -File .\install_station.ps1
```

### Quick Start

```powershell
# After enabling execution policy:
cd odoo_box\scripts
.\install_station.ps1
```

### With Parameters

```powershell
.\install_station.ps1 `
  -OdooUrl "http://192.168.1.50:8069" `
  -StationId 2 `
  -EnableScale `
  -ScaleType serial `
  -ScalePort COM3 `
  -ScaleBaudrate 9600
```

### Check Current Execution Policy

```powershell
Get-ExecutionPolicy -List
```

### Troubleshooting

**Error: "script execution is disabled"**
- **Cause:** Windows PowerShell execution policy is set to Restricted
- **Fix:** Use one of the three options above to enable script execution

**Error: "Python not found"**
- **Cause:** Python not installed or not in PATH
- **Fix:** Install Python 3.10+ from https://www.python.org/downloads/
- **Important:** Check "Add Python to PATH" during installation

**Error: "Access denied" or "Administrator privileges required"**
- **Cause:** Not running as Administrator
- **Fix:** Right-click PowerShell → "Run as Administrator"

**Service won't start**
- Check logs in `C:\Program Files\Odoo\Hardware\logs\service.log`
- Verify Python dependencies: `pip list | findstr escpos`
- Check USB device drivers in Device Manager

---

## 🔄 WSL2 Automatic Startup (Windows 11/10)

If you're running Odoo in Docker **inside WSL2**, you can configure Windows to automatically start everything on boot.

### What Gets Started

1. ✅ WSL2 (silently, no window)
2. ✅ Docker service
3. ✅ Odoo containers
4. ✅ Network port forwarding (makes Odoo accessible from 192.168.1.x)

### Quick Setup

**Step 1: Configure Passwordless Docker (in WSL2)**

```bash
cd /home/gor/Documents/devs/odoo_box/scripts
chmod +x setup_docker_nopasswd.sh
./setup_docker_nopasswd.sh
```

**Step 2: Configure Auto-Start (in Windows as Administrator)**

```powershell
cd odoo_box\scripts
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\setup_wsl_autostart.ps1
```

**Step 3: Test**

```powershell
# Test manually first
.\start_wsl_docker.ps1

# Or just restart Windows and verify everything starts automatically
```

### Verify It's Working

```powershell
# Check WSL is running
wsl --list --running

# Check Docker containers
wsl docker ps

# Check port forwarding
netsh interface portproxy show all

# Test Odoo access
# From Windows: http://localhost:8069
# From network: http://192.168.1.2:8069
```

### Troubleshooting WSL2 Autostart

**WSL doesn't start**
```powershell
Get-ScheduledTask -TaskName "WSL2 Odoo Startup" | Format-List
# Should show Status: Ready
```

**Docker asks for password**
```bash
# In WSL2, re-run:
./scripts/setup_docker_nopasswd.sh
```

**Can't access from network**
```powershell
# Check firewall rules
Get-NetFirewallRule -DisplayName "WSL2 Odoo*"
```

**See full guide:** [docs/WSL_AUTOSTART_GUIDE.md](../docs/WSL_AUTOSTART_GUIDE.md)

---

## 🔧 Common Parameters

### Linux Script Options

```bash
--odoo-url URL          # Odoo server URL (default: http://localhost:8069)
--station-id ID         # Station ID in Odoo (default: 1)
--printer-type TYPE     # Printer type: usb, serial, network (default: usb)
--vendor-id ID          # USB vendor ID (default: 0x1fc9)
--product-id ID         # USB product ID (default: 0x2014)
--enable-scale          # Enable scale support
--scale-type TYPE       # Scale type: serial, usb_hid (default: serial)
--scale-port PORT       # Serial port for scale (default: /dev/ttyUSB0)
--help                  # Show help message
```

### Windows Script Options

```powershell
-OdooUrl             # Odoo server URL (default: http://localhost:8069)
-StationId           # Station ID in Odoo (default: 1)
-PrinterType         # Printer type: usb, serial, network
-PrinterVendorId     # USB vendor ID (default: 0x1fc9)
-PrinterProductId    # USB product ID (default: 0x2014)
-EnableScale         # Enable scale support (switch, no value needed)
-ScaleType           # Scale type: serial, usb_hid (default: serial)
-ScalePort           # COM port for scale (default: COM3)
-ScaleBaudrate       # Baud rate for serial scale (default: 9600)
-ScaleProtocol       # Protocol: ascii_generic, toledo_8217, toledo_generic
-Help                # Show help message
```

---

## 📝 Post-Installation

### Verify Installation

**Linux:**
```bash
sudo systemctl status odoo-hardware-service
sudo journalctl -u odoo-hardware-service -f
```

**Windows:**
```powershell
# If using NSSM:
C:\Program Files\Odoo\Hardware\nssm.exe status OdooHardwareService

# View logs:
Get-Content "C:\Program Files\Odoo\Hardware\logs\service.log" -Tail 50 -Wait
```

### Test from Odoo

1. Login to Odoo web interface
2. Go to **Point of Sale > Configuration > Hardware Stations**
3. Open your station (the ID you specified during installation)
4. Click **"Test Print"** button
5. Check that receipt prints successfully

### Next Steps

1. **Verify hardware connections**
   - Printer shows in Device Manager (Windows) or `lsusb` (Linux)
   - Scale connected to correct COM port (Windows) or `/dev/ttyUSB*` (Linux)

2. **Install USB drivers if needed**
   - Printer drivers from manufacturer website
   - CH340/FTDI drivers for USB-to-Serial adapters

3. **Monitor service logs**
   - Watch for connection errors
   - Verify scale readings appear (if enabled)
   - Check webhook status

---

## 📚 Documentation

For detailed setup and troubleshooting:
- **[SCALE_SETUP.md](../docs/SCALE_SETUP.md)** - Comprehensive scale configuration guide
- **[STATION_SETUP.md](../docs/STATION_SETUP.md)** - Multi-station deployment guide
- **[INSTALLATION.md](../docs/INSTALLATION.md)** - Full installation guide
- **[CLAUDE.md](../CLAUDE.md)** - Quick reference guide

---

## 🆘 Getting Help

**Common Issues:**

1. **USB permissions (Linux)**
   ```bash
   sudo usermod -aG dialout,plugdev odoo-hardware
   sudo chmod 666 /dev/ttyUSB*
   ```

2. **Python module not found**
   ```bash
   # Linux:
   pip3 install python-escpos requests pyusb pyserial

   # Windows:
   pip install python-escpos requests pyusb pyserial
   ```

3. **Service won't start**
   - Check Python path in service configuration
   - Verify all dependencies installed
   - Check config.json is valid JSON
   - Review service logs for errors

**Need more help?** Check the troubleshooting sections in the documentation files listed above.
