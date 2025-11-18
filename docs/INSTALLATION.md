# Installation Guide - POS Hardware Integration

Complete installation and deployment guide for the `pos_hardware` Odoo module and PyWebDriver stations.

## Table of Contents

1. [System Requirements](#system-requirements)
2. [Odoo Module Installation](#odoo-module-installation)
3. [Python Dependencies](#python-dependencies)
4. [PyWebDriver Station Setup](#pywebdriver-station-setup)
5. [Hardware Configuration](#hardware-configuration)
6. [Station Registration](#station-registration)
7. [Verification & Testing](#verification--testing)
8. [Troubleshooting](#troubleshooting)

---

## System Requirements

### Odoo Server

- **Odoo Version:** 18.0 or later
- **Python:** 3.10 or later
- **PostgreSQL:** 12 or later
- **OS:** Linux (Ubuntu 20.04+), Windows, or macOS
- **RAM:** Minimum 4GB (8GB recommended)
- **Network:** All stations must reach Odoo server on HTTP/HTTPS

### Each Station (PyWebDriver)

- **Python:** 3.10 or later
- **OS:** Linux (Ubuntu 20.04+) or Windows 10/11
- **RAM:** Minimum 2GB
- **USB Ports:** 1-2 (for printer and scale)
- **Network:** Static IP recommended for stability

### Supported Hardware

**Printers (ESC/POS compatible):**
- 3nStar TSP100/TSP150 (recommended)
- Epson TM-T20II, TM-T88V
- Any ESC/POS-compatible receipt printer

**Scales:**
- USB HID scales (no driver needed)
- RS-232 serial scales (Toledo, generic ASCII protocol)
- Network scales (optional, Phase 3)

---

## Odoo Module Installation

### Step 1: Copy Module to Addons Directory

```bash
# Navigate to Odoo addons directory
cd /path/to/odoo/addons

# If using custom addons directory (recommended)
cd /path/to/custom_addons

# Copy or symlink pos_hardware module
cp -r /path/to/pos_hardware ./
# OR
ln -s /path/to/pos_hardware ./pos_hardware
```

### Step 2: Install Python Dependencies

The module requires `python-escpos` for ESC/POS byte generation:

```bash
# Activate Odoo virtual environment (if using one)
source /path/to/odoo-venv/bin/activate

# Install python-escpos
pip install python-escpos>=3.0
```

**Verify installation:**
```bash
python -c "import escpos; print(escpos.__version__)"
# Expected output: 3.0 or later
```

### Step 3: Update Odoo Apps List

```bash
# Restart Odoo with update flag
./odoo-bin -c odoo.conf -d <database> --stop-after-init --update=all

# OR restart Odoo server
sudo systemctl restart odoo
```

Then in Odoo web interface:
1. Go to **Apps** menu
2. Click **Update Apps List**
3. Search for "POS Hardware Integration"
4. Click **Install**

### Step 4: Verify Installation

Check that module is installed:
```bash
# Via Odoo CLI
./odoo-bin shell -c odoo.conf -d <database>
>>> env['ir.module.module'].search([('name', '=', 'pos_hardware'), ('state', '=', 'installed')])
# Should return a record

# Via PostgreSQL
psql <database> -c "SELECT name, state FROM ir_module_module WHERE name = 'pos_hardware';"
# Expected: pos_hardware | installed
```

---

## Python Dependencies

Install dependencies on **both Odoo server and each station**.

### Odoo Server Dependencies

```bash
pip install python-escpos>=3.0
```

### PyWebDriver Station Dependencies

Each station needs PyWebDriver and hardware libraries:

```bash
# Core PyWebDriver (if not already installed)
git clone https://github.com/Tecnativa/pywebdriver.git
cd pywebdriver
pip install -e .

# Hardware dependencies
pip install python-escpos>=3.0  # ESC/POS printing
pip install pyserial>=3.5       # RS-232 scales
pip install pyusb>=1.2          # USB devices
pip install hidapi>=0.12        # USB HID scales

# Optional but recommended
pip install requests>=2.28      # For API calls
```

### Linux-Specific Dependencies

On Ubuntu/Debian:
```bash
sudo apt-get update
sudo apt-get install -y \
    libusb-1.0-0-dev \
    libudev-dev \
    python3-dev \
    python3-pip
```

### USB Device Permissions (Linux)

Grant permissions for USB printer/scale:

```bash
# Create udev rules file
sudo nano /etc/udev/rules.d/99-pos-hardware.rules
```

Add the following (adjust vendor/product IDs for your hardware):
```
# 3nStar Printer (example: vendor=0x0519, product=0x0001)
SUBSYSTEM=="usb", ATTR{idVendor}=="0519", ATTR{idProduct}=="0001", MODE="0666", GROUP="plugdev"

# USB HID Scale (example: vendor=0x0eb8, product=0xf000)
SUBSYSTEM=="usb", ATTR{idVendor}=="0eb8", ATTR{idProduct}=="f000", MODE="0666", GROUP="plugdev"

# Serial ports for RS-232 scales
KERNEL=="ttyUSB[0-9]*", MODE="0666", GROUP="dialout"
```

Reload udev rules:
```bash
sudo udevadm control --reload-rules
sudo udevadm trigger

# Add user to groups
sudo usermod -a -G plugdev,dialout $USER

# Log out and back in for group changes to take effect
```

**Find your device IDs:**
```bash
# List USB devices
lsusb
# Example output: Bus 001 Device 005: ID 0519:0001 3nStar

# For serial devices
ls -la /dev/ttyUSB*
```

---

## PyWebDriver Station Setup

### Step 1: Install PyWebDriver

On each station computer:

```bash
# Clone PyWebDriver
git clone https://github.com/Tecnativa/pywebdriver.git
cd pywebdriver

# Install in development mode
pip install -e .

# Verify installation
pywebdriver --version
```

### Step 2: Configure PyWebDriver

Create `config.ini` in PyWebDriver directory:

```ini
[server]
# Port for PyWebDriver web interface
port = 8069

# Odoo server URL
odoo_url = http://192.168.1.50:8069

[station]
# Station IP (this computer)
ip = 192.168.1.100

# Station hostname
hostname = pos-station-1

# Odoo database name
database = production_db

[polling]
# How often to poll for print jobs (seconds)
queue_interval = 5

# How often to send heartbeat (seconds)
heartbeat_interval = 30

# How often to check scale (seconds)
scale_interval = 0.5

[logging]
level = INFO
log_file = pywebdriver.log
```

### Step 3: Create Systemd Service (Linux)

For automatic startup on Linux:

```bash
sudo nano /etc/systemd/system/pywebdriver.service
```

Add:
```ini
[Unit]
Description=PyWebDriver POS Hardware Service
After=network.target

[Service]
Type=simple
User=pos
WorkingDirectory=/home/pos/pywebdriver
ExecStart=/usr/bin/python3 /home/pos/pywebdriver/pywebdriver_server.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable pywebdriver
sudo systemctl start pywebdriver

# Check status
sudo systemctl status pywebdriver

# View logs
journalctl -u pywebdriver -f
```

### Step 4: Windows Service Setup

For Windows, use NSSM (Non-Sucking Service Manager):

```batch
# Download NSSM from https://nssm.cc/download

# Install as service
nssm install PyWebDriver "C:\Python310\python.exe" "C:\pywebdriver\pywebdriver_server.py"

# Set startup directory
nssm set PyWebDriver AppDirectory "C:\pywebdriver"

# Start service
nssm start PyWebDriver

# Check status
nssm status PyWebDriver
```

---

## Hardware Configuration

### Step 1: Connect Hardware

**Printer:**
- Connect USB cable from printer to station
- Power on printer
- Verify LED status (ready)

**Scale:**
- USB: Connect USB cable, driver should install automatically
- RS-232: Connect serial cable to USB-serial adapter, then to station

**Verify devices:**
```bash
# Linux - list USB devices
lsusb
# Should show printer and scale

# Check serial ports
ls -la /dev/ttyUSB*
# Should show /dev/ttyUSB0 (or similar)

# Windows - Device Manager
devmgmt.msc
# Check "Ports (COM & LPT)" section
```

### Step 2: Create Devices in Odoo

1. Log into Odoo
2. Go to **Point of Sale > Configuration > Hardware Devices**
3. Click **Create**

**For Printer:**
- Name: `Station A Printer`
- Device Type: `Printer`
- Connection Type: `USB` (or `Serial`, `Network`, `CUPS`)
- Device Path: `/dev/usb/lp0` (Linux) or `COM3` (Windows)
- Device Config (JSON):
  ```json
  {
    "interface": "usb",
    "vendor_id": "0x0519",
    "product_id": "0x0001",
    "timeout": 5000
  }
  ```

**For Scale:**
- Name: `Station A Scale`
- Device Type: `Scale`
- Connection Type: `Serial` (or `USB`, `Network`)
- Device Path: `/dev/ttyUSB0` (Linux) or `COM4` (Windows)
- Device Config (JSON):
  ```json
  {
    "baudrate": 9600,
    "bytesize": 8,
    "parity": "N",
    "stopbits": 1,
    "protocol": "toledo"
  }
  ```

### Step 3: Create Hardware Station

1. Go to **Point of Sale > Configuration > Hardware Stations**
2. Click **Create**

**Station Configuration:**
- Name: `Station A`
- Station IP: `192.168.1.100` (PyWebDriver station IP)
- Station Port: `8069` (PyWebDriver port)
- POS Config: Select your POS configuration
- Printer Device: Select printer created above
- Scale Device: Select scale created above

Click **Save**

---

## Station Registration

### Automatic Registration

PyWebDriver automatically registers on startup:

```bash
# Start PyWebDriver
sudo systemctl start pywebdriver

# Check logs for registration
journalctl -u pywebdriver -f
# Expected output:
# [INFO] Registering station with Odoo at http://192.168.1.50:8069
# [INFO] Station registered: ID 1, Name: Station A
# [INFO] Config downloaded successfully
```

### Manual Registration Test

Test registration endpoint directly:

```bash
curl -X POST http://192.168.1.50:8069/pos/api/station/register \
  -H "Content-Type: application/json" \
  -d '{
    "station_ip": "192.168.1.100",
    "hostname": "pos-station-1",
    "pywebdriver_version": "3.0"
  }'
```

Expected response:
```json
{
  "success": true,
  "station_id": 1,
  "station_name": "Station A",
  "config_url": "http://192.168.1.50:8069/pos/api/station/1/config"
}
```

### Download Configuration

```bash
curl http://192.168.1.50:8069/pos/api/station/1/config
```

Expected response:
```json
{
  "station_id": 1,
  "station_name": "Station A",
  "webhook_url_base": "http://192.168.1.50:8069/pos/api/webhook",
  "printer": {
    "device_type": "printer",
    "connection_type": "usb",
    "device_path": "/dev/usb/lp0",
    "config": {...}
  },
  "scale": {
    "device_type": "scale",
    "connection_type": "serial",
    "device_path": "/dev/ttyUSB0",
    "config": {...}
  }
}
```

---

## Verification & Testing

### Step 1: Test Printer

1. In Odoo, go to **Hardware Stations**
2. Open your station
3. Click **Test Print** button

**Or via API:**
```bash
curl -X POST http://192.168.1.50:8069/pos/api/receipt/test \
  -H "Content-Type: application/json" \
  -u admin:admin \
  -d '{"station_id": 1}'
```

Expected: Printer should print test receipt

### Step 2: Test Scale

1. Place an item on the scale
2. In Odoo, go to **Point of Sale**
3. Open a session
4. Add a product with "To Weigh" enabled
5. Weight modal should appear showing real-time weight

**Or via webhook test:**
```bash
# Simulate weight reading webhook
curl -X POST http://192.168.1.50:8069/pos/api/webhook/scale/1/weight \
  -H "Content-Type: application/json" \
  -d '{
    "weight": 2.5,
    "unit": "kg",
    "stability": true,
    "timestamp": "2025-11-18T14:30:00Z",
    "webhook_uuid": "test-uuid-001"
  }'
```

Expected response:
```json
{
  "acknowledged": false,
  "message": "No active session on this station"
}
```
(Expected because no POS session is bound - this is correct cross-station prevention!)

### Step 3: Test Session Binding

1. Open POS session in Odoo
2. Check station status:
```bash
curl http://192.168.1.50:8069/pos/api/station/1/status
```

Expected response:
```json
{
  "status": "ok",
  "station_id": 1,
  "station_name": "Station A",
  "station_status": "online",
  "last_seen": "2025-11-18T14:35:00Z"
}
```

### Step 4: Test Print Queue (FIFO)

Create multiple print jobs and verify FIFO order:

```bash
# Poll queue
curl http://192.168.1.50:8069/pos/api/queue/1?limit=10
```

Expected: Jobs in chronological order (oldest first)

### Step 5: Run Automated Tests

```bash
cd /path/to/odoo

# Create test database
createdb test_pos_hardware

# Run tests
./odoo-bin -c odoo.conf -d test_pos_hardware \
  --test-enable \
  --stop-after-init \
  -i pos_hardware

# Expected output: 60 tests passed
```

See [TESTING.md](TESTING.md) for complete testing guide.

---

## Troubleshooting

### Module Won't Install

**Error:** `Module pos_hardware not found`

**Solution:**
```bash
# Verify module in addons path
ls -la /path/to/addons/pos_hardware

# Check odoo.conf
grep addons_path /path/to/odoo.conf
# Ensure path includes directory containing pos_hardware

# Update apps list
./odoo-bin -c odoo.conf -d <db> --stop-after-init --update=all
```

---

### Printer Not Detected

**Error:** `Device not found at /dev/usb/lp0`

**Solution:**
```bash
# Check USB connection
lsusb | grep -i printer

# Check permissions
ls -la /dev/usb/lp0
# Should show rw permissions for your user

# Reload udev rules
sudo udevadm control --reload-rules
sudo udevadm trigger

# Test direct printing
echo "Test" > /dev/usb/lp0
```

---

### Scale Not Reading

**Error:** `Serial port /dev/ttyUSB0 not accessible`

**Solution:**
```bash
# Check serial port
ls -la /dev/ttyUSB*

# Add user to dialout group
sudo usermod -a -G dialout $USER
# Log out and back in

# Test serial connection
cat /dev/ttyUSB0
# Place item on scale - should see data

# Check scale protocol in device config
# Ensure baudrate, parity match scale settings
```

---

### Station Shows Offline

**Error:** Station status remains "offline"

**Solution:**
```bash
# Check PyWebDriver is running
sudo systemctl status pywebdriver
# OR
ps aux | grep pywebdriver

# Check PyWebDriver logs
journalctl -u pywebdriver -f

# Test connectivity from station to Odoo
curl http://192.168.1.50:8069/pos/api/station/1/status

# Verify firewall allows port 8069
sudo ufw status
sudo ufw allow 8069/tcp
```

---

### Cross-Station Weight Rejected

**Error:** `No active session on this station`

**Expected Behavior:** This is correct! Weight readings are only accepted when:
1. A POS session is active
2. The session is bound to this specific station

**Solution:**
1. Open POS session in Odoo
2. Ensure session is bound to correct station
3. Try weight reading again

**Verify session binding:**
```python
# In Odoo shell
station = env['pos.hardware.station'].browse(1)
print(f"Bound session: {station.session_binding_id.name if station.session_binding_id else 'None'}")
```

---

### Print Jobs Not Processing

**Error:** Jobs stuck in "pending" status

**Solution:**
```bash
# Check PyWebDriver polling
journalctl -u pywebdriver -f | grep "Polling queue"

# Check FIFO queue order
curl http://192.168.1.50:8069/pos/api/queue/1

# Verify printer is online
# In Odoo: Hardware Devices > Check printer status

# Check print job status
# In Odoo shell
jobs = env['pos.hardware.print_job'].search([('station_id', '=', 1)])
for job in jobs:
    print(f"{job.job_uuid}: {job.status} at {job.created_at}")
```

---

## Next Steps

After successful installation:

1. **Deploy to additional stations** - Repeat PyWebDriver setup for each station
2. **Configure POS products** - Enable "To Weigh" for weight-based products
3. **Train staff** - Show weight modal workflow and device status indicators
4. **Monitor logs** - Set up log aggregation (Graylog, ELK stack)
5. **Plan Phase 2** - Multi-station testing, webhook retry queue

## Support

- **Documentation:** See [PLANNING.md](../PLANNING.md) for architecture details
- **API Reference:** See [API_REFERENCE.md](API_REFERENCE.md) for complete API specs
- **Testing:** See [TESTING.md](TESTING.md) for test suite details
- **Issues:** Check logs in `/var/log/odoo/` and `journalctl -u pywebdriver`

## Security Notes

**Phase 1** has no API authentication (local network trust only).

**For production:**
- Use HTTPS for Odoo server
- Implement API key authentication (Phase 2)
- Restrict network access (firewall rules, VLANs)
- Enable Odoo access logs

See [PLANNING.md](../PLANNING.md) Section 8.1 for security roadmap.
