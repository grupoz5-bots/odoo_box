# Scale Setup Guide

Complete guide for setting up USB HID and RS-232 scales with Odoo POS Hardware Integration.

## Table of Contents

- [Overview](#overview)
- [Supported Scales](#supported-scales)
- [Hardware Connection](#hardware-connection)
- [Configuration](#configuration)
- [Testing](#testing)
- [Troubleshooting](#troubleshooting)

---

## Overview

The Odoo Hardware Service supports two types of scales:

1. **USB HID Scales** - Scales that use USB HID protocol (most modern USB scales)
2. **RS-232 Serial Scales** - Scales with serial communication (via USB-to-Serial adapter)

### How It Works

1. **Continuous Reading**: Service reads weight continuously (default: every 500ms)
2. **Stability Detection**: Automatically detects when weight is stable
3. **Webhook Updates**: Sends weight updates to Odoo via webhooks
4. **Cross-Station Validation**: Odoo validates that weight comes from correct station
5. **POS Integration**: Weight appears in POS UI weight modal in real-time

---

## Supported Scales

### Tested Models

| Brand | Model | Type | Protocol | Status |
|-------|-------|------|----------|--------|
| Mettler Toledo | 8217 | RS-232 | Toledo 8217 | ✅ Tested |
| Generic USB HID | Various | USB HID | HID Standard | ✅ Tested |
| Generic Serial | ASCII Output | RS-232 | ASCII Generic | ✅ Tested |

### Protocol Support

- **Toledo 8217**: Mettler Toledo specific protocol
- **ASCII Generic**: Simple ASCII weight output (e.g., "1.234kg")
- **USB HID**: Standard USB HID scale protocol
- **Auto-detect** (experimental): Attempts to auto-detect protocol

---

## Hardware Connection

### USB HID Scales

**Physical Connection:**
1. Connect scale to station computer via USB
2. Scale should be detected automatically by Linux
3. No drivers needed (uses standard HID protocol)

**Find USB IDs:**
```bash
# List all USB devices
lsusb

# Example output:
# Bus 001 Device 005: ID 0eb8:f000 Mettler Toledo USB Scale

# The important part is "0eb8:f000"
# vendor_id = 0x0eb8
# product_id = 0xf000
```

**Check Device Access:**
```bash
# Check if device is accessible
ls -la /dev/usb/hiddev*
ls -la /dev/bus/usb/*/

# Should show devices owned by root or your user group
```

### RS-232 Serial Scales

**Physical Connection:**
1. Connect scale to station via:
   - Direct RS-232 port (rare on modern PCs), OR
   - USB-to-Serial adapter (most common)
2. Adapter creates a serial device (e.g., `/dev/ttyUSB0` or `/dev/ttyUSB1`)

**Find Serial Port:**
```bash
# Before connecting scale:
ls /dev/ttyUSB*

# Connect scale USB adapter

# After connecting:
ls /dev/ttyUSB*
# New device will appear (e.g., /dev/ttyUSB0)

# Monitor serial output (for testing):
cat /dev/ttyUSB0
# Should show weight readings if scale is outputting data
```

**Serial Port Permissions:**
```bash
# Check current permissions
ls -la /dev/ttyUSB0

# Should show: crw-rw---- 1 root dialout

# Add your user to dialout group
sudo usermod -aG dialout $USER
sudo usermod -aG dialout odoo-hardware

# Logout and login for group membership to take effect
```

---

## Configuration

### Configuration File Location

- **Print-only service**: `/etc/odoo-print-service/config.json`
- **Hardware service (print + scale)**: `/etc/odoo-hardware-service/config.json`

### USB HID Scale Configuration

```json
{
  "odoo_url": "http://192.168.1.50:8069",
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
  "log_level": "INFO"
}
```

**Configuration Options:**

- `enabled`: Set to `true` to enable scale reading
- `type`: `"usb_hid"` for USB HID scales
- `vendor_id`: USB vendor ID (hex string, e.g., `"0x0eb8"`)
- `product_id`: USB product ID (hex string, e.g., `"0xf000"`)
- `read_interval`: How often to read weight in seconds (default: 0.5)
- `webhook_on_change`: Only send webhook when weight changes (default: true)
- `change_threshold`: Minimum weight change to trigger webhook in kg (default: 0.01 = 10g)

### RS-232 Serial Scale Configuration

#### Toledo 8217 Protocol

```json
{
  "odoo_url": "http://192.168.1.50:8069",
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
    "port": "/dev/ttyUSB0",
    "baudrate": 9600,
    "protocol": "toledo_8217",
    "timeout": 1.0,
    "read_interval": 0.5,
    "webhook_on_change": true,
    "change_threshold": 0.01
  },
  "log_level": "INFO"
}
```

#### Generic ASCII Protocol

```json
{
  "scale": {
    "enabled": true,
    "type": "serial",
    "port": "/dev/ttyUSB0",
    "baudrate": 9600,
    "protocol": "ascii_generic",
    "timeout": 1.0,
    "read_interval": 0.5,
    "webhook_on_change": true,
    "change_threshold": 0.01
  }
}
```

**Serial Configuration Options:**

- `type`: `"serial"` or `"rs232"`
- `port`: Serial device path (e.g., `"/dev/ttyUSB0"`, `"/dev/ttyUSB1"`, `"COM3"` on Windows)
- `baudrate`: Serial baud rate (common: `9600`, `19200`, `38400`, `115200`)
- `protocol`: Scale communication protocol:
  - `"toledo_8217"`: Mettler Toledo 8217 protocol
  - `"toledo_generic"`: Generic Toledo ASCII
  - `"ascii_generic"`: Generic ASCII weight output
  - `"auto"`: Auto-detection (experimental)
- `timeout`: Serial read timeout in seconds (default: 1.0)

---

## Installation with Scale Support

### Option 1: Interactive Installation Script

The installation script will prompt for scale configuration:

```bash
sudo bash install_station.sh
```

**During installation, you'll be asked:**
- Enable scale support? (y/n)
- Scale type? (usb_hid / serial)
- Port / USB IDs
- Baud rate (for serial)
- Protocol (for serial)

### Option 2: Manual Installation

**1. Install Dependencies:**

```bash
# For USB HID scales
pip3 install --break-system-packages hidapi

# For RS-232 serial scales
pip3 install --break-system-packages pyserial

# Both are needed for full scale support
pip3 install --break-system-packages hidapi pyserial
```

**2. Copy Service Files:**

```bash
# Copy scale reader module
sudo cp scale_reader.py /usr/local/bin/
sudo chmod +x /usr/local/bin/scale_reader.py

# Copy hardware service (replaces print-only service)
sudo cp odoo_hardware_service.py /usr/local/bin/
sudo chmod +x /usr/local/bin/odoo_hardware_service.py

# Copy systemd service file
sudo cp odoo-hardware-service.service /etc/systemd/system/
```

**3. Create Configuration Directory:**

```bash
sudo mkdir -p /etc/odoo-hardware-service
sudo mkdir -p /var/lib/odoo-hardware

# Create odoo-hardware user if not exists
sudo useradd -r -s /bin/false odoo-hardware

# Add to required groups
sudo usermod -aG dialout odoo-hardware  # For serial ports
sudo usermod -aG plugdev odoo-hardware  # For USB devices

# Set permissions
sudo chown -R odoo-hardware:odoo-hardware /etc/odoo-hardware-service
sudo chown -R odoo-hardware:odoo-hardware /var/lib/odoo-hardware
```

**4. Create Configuration File:**

```bash
sudo nano /etc/odoo-hardware-service/config.json
```

Paste your scale configuration (see examples above), then save.

**5. Enable and Start Service:**

```bash
# Reload systemd
sudo systemctl daemon-reload

# Enable service to start on boot
sudo systemctl enable odoo-hardware-service

# Start service
sudo systemctl start odoo-hardware-service

# Check status
sudo systemctl status odoo-hardware-service
```

---

## Testing

### Test 1: Check Service Logs

```bash
# View live logs
sudo journalctl -u odoo-hardware-service -f

# Should see:
# [INFO] Odoo Hardware Service Starting
# [INFO] Scale initialized successfully
# [INFO] Scale reading thread started
```

### Test 2: Test Scale Reading

**Place item on scale** and watch logs:

```bash
sudo journalctl -u odoo-hardware-service -f | grep -i weight
```

**Expected output:**
```
[DEBUG] Weight webhook acknowledged: 0.234kg (stable: False)
[DEBUG] Weight webhook acknowledged: 0.235kg (stable: False)
[DEBUG] Weight webhook acknowledged: 0.235kg (stable: True)
```

### Test 3: Direct Scale Test

**For Serial Scales:**

```bash
# Read raw data from scale
cat /dev/ttyUSB0

# Should show weight readings like:
# 0.234kg
# 0.235kg
# (format depends on scale protocol)
```

**For USB HID Scales:**

```bash
# Test with Python
python3 << 'EOF'
import hid

# Replace with your vendor/product IDs
h = hid.device()
h.open(0x0eb8, 0xf000)
print("Scale connected:", h.get_manufacturer_string(), h.get_product_string())

# Read data
data = h.read(64)
print("Raw data:", data)
h.close()
EOF
```

### Test 4: Test scale_reader Module

```bash
python3 << 'EOF'
from scale_reader import create_scale_reader
import time

# Configure for your scale
config = {
    'type': 'serial',
    'port': '/dev/ttyUSB0',
    'baudrate': 9600,
    'protocol': 'ascii_generic'
}

# Or for USB HID:
# config = {
#     'type': 'usb_hid',
#     'vendor_id': '0x0eb8',
#     'product_id': '0xf000'
# }

reader = create_scale_reader(config)
if reader:
    print("Scale reader created successfully")
    for i in range(10):
        reading = reader.read()
        if reading:
            print(f"Weight: {reading.weight:.3f}kg, Stable: {reading.stable}")
        time.sleep(0.5)
    reader.close()
else:
    print("Failed to create scale reader")
EOF
```

### Test 5: Test Webhook in Odoo

1. Open Odoo POS Hardware > Webhook Logs
2. Filter by event type: "weight_reading"
3. Place item on scale
4. Refresh webhook log - should see new entries

**Example webhook payload:**
```json
{
  "weight": 0.235,
  "unit": "kg",
  "stable": true,
  "timestamp": "2025-11-20T14:30:00Z",
  "webhook_uuid": "weight-1-1700491800000"
}
```

---

## Troubleshooting

### Issue 1: Scale Not Detected (USB HID)

**Symptoms:**
- Service logs: "Failed to connect to USB HID scale"
- `lsusb` shows scale but can't access it

**Solutions:**

1. **Check USB permissions:**
```bash
# Find your scale's bus and device numbers
lsusb
# Example: Bus 001 Device 005: ID 0eb8:f000 Mettler Toledo

# Check permissions
ls -la /dev/bus/usb/001/005

# If owned by root, create udev rule:
sudo nano /etc/udev/rules.d/99-usb-scale.rules

# Add line (replace with your vendor/product IDs):
SUBSYSTEM=="usb", ATTR{idVendor}=="0eb8", ATTR{idProduct}=="f000", MODE="0666", GROUP="plugdev"

# Reload udev rules
sudo udevadm control --reload-rules
sudo udevadm trigger

# Unplug and replug scale
```

2. **Check if hidapi is installed:**
```bash
python3 -c "import hid; print('hidapi OK')"

# If error:
pip3 install --break-system-packages hidapi
```

3. **Test with different tool:**
```bash
# Install libhidapi-hidraw0 (alternative library)
sudo apt-get install libhidapi-hidraw0 libhidapi-libusb0

# Retry
sudo systemctl restart odoo-hardware-service
```

### Issue 2: Serial Port Permission Denied

**Symptoms:**
- Service logs: "Permission denied: '/dev/ttyUSB0'"
- Can't read from serial port

**Solutions:**

1. **Check port ownership:**
```bash
ls -la /dev/ttyUSB0
# Should show: crw-rw---- 1 root dialout

# Add service user to dialout group
sudo usermod -aG dialout odoo-hardware
sudo usermod -aG dialout $USER

# Logout and login (or reboot)
```

2. **Check if port exists:**
```bash
# List all serial ports
ls -la /dev/ttyUSB*
ls -la /dev/ttyACM*  # Some adapters use ttyACM

# If nothing shows, USB adapter may not be detected
dmesg | grep -i tty
# Should show device detection
```

3. **Test port access:**
```bash
# Try reading as root
sudo cat /dev/ttyUSB0

# If works as root but not as user, it's a permission issue
```

### Issue 3: Scale Readings Are Garbage/Invalid

**Symptoms:**
- Service logs: "Error parsing Toledo/ASCII data"
- Weights show as 0.000 or random values

**Solutions:**

1. **Wrong baud rate:**
```bash
# Try different baud rates in config.json:
# Common values: 9600, 19200, 38400, 115200

# Test manually:
stty -F /dev/ttyUSB0 9600  # Set baud rate
cat /dev/ttyUSB0  # Check if output is readable
```

2. **Wrong protocol:**
```bash
# Try different protocols in config:
"protocol": "ascii_generic"  # Most compatible
"protocol": "toledo_8217"    # For Mettler Toledo
"protocol": "toledo_generic"  # For generic Toledo

# Enable debug logging to see raw data:
"log_level": "DEBUG"

# Restart service and check logs:
sudo systemctl restart odoo-hardware-service
sudo journalctl -u odoo-hardware-service -f
```

3. **Scale not in continuous output mode:**
```bash
# Some scales need manual configuration to output continuously
# Check scale manual for "continuous output" or "streaming mode"
# May need to press button sequence on scale
```

### Issue 4: Weight Not Appearing in POS

**Symptoms:**
- Scale reads weight correctly (visible in logs)
- Webhooks sent successfully
- But weight doesn't show in POS UI

**Solutions:**

1. **Check Odoo webhook logs:**
```sql
-- In Odoo database
SELECT * FROM pos_hardware_webhook_log
WHERE event_type = 'weight_reading'
ORDER BY timestamp DESC LIMIT 10;

-- Should show recent weight webhooks
```

2. **Check session binding:**
```sql
-- Check if POS session is bound to correct station
SELECT
    s.id,
    s.name,
    s.session_binding_id
FROM pos_hardware_station s
WHERE s.id = 1;  -- Your station_id

-- session_binding_id should match active POS session
```

3. **Check POS JavaScript integration:**
- POS JavaScript client (weight modal) needs to be implemented
- See TASK.md Module 1E for frontend integration tasks
- This is pending Phase 2 implementation

### Issue 5: Service Crashes or Stops

**Symptoms:**
- Service status shows "failed" or "inactive"
- Stops after a while

**Solutions:**

1. **Check logs for errors:**
```bash
sudo journalctl -u odoo-hardware-service -n 100

# Look for:
# - Import errors (missing dependencies)
# - Device disconnection
# - Odoo connection failures
```

2. **Check service restart policy:**
```bash
sudo systemctl status odoo-hardware-service

# Should show:
# Restart=always
# RestartSec=10

# If not, edit service file:
sudo nano /etc/systemd/system/odoo-hardware-service.service

# Reload and restart:
sudo systemctl daemon-reload
sudo systemctl restart odoo-hardware-service
```

3. **Test service manually:**
```bash
# Stop systemd service
sudo systemctl stop odoo-hardware-service

# Run manually to see errors directly
sudo -u odoo-hardware /usr/bin/python3 /usr/local/bin/odoo_hardware_service.py

# Press Ctrl+C to stop
# Fix any errors shown
# Restart systemd service
sudo systemctl start odoo-hardware-service
```

### Issue 6: Weight Readings Unstable

**Symptoms:**
- Weight constantly changes by small amounts
- Never shows as "stable"
- Too many webhooks being sent

**Solutions:**

1. **Adjust stability threshold:**
```json
{
  "scale": {
    "change_threshold": 0.05  // Increase from 0.01 (50g vs 10g)
  }
}
```

2. **Adjust stability detection:**
```python
# In scale_reader.py, modify __init__:
stability_threshold=0.05  # Increase from 0.01
stability_timeout=3.0  # Increase from 2.0 seconds
```

3. **Check scale calibration:**
- Scale may need recalibration
- Check scale manual for calibration procedure
- Ensure scale is on stable surface

### Issue 7: pyserial or hidapi Not Available

**Symptoms:**
- Service logs: "pyserial not installed"
- Service logs: "hidapi not available"

**Solutions:**

```bash
# For Debian/Ubuntu
sudo apt-get update
sudo apt-get install python3-serial python3-hid

# Or via pip
pip3 install --break-system-packages pyserial hidapi

# Verify installation
python3 -c "import serial; print('pyserial OK')"
python3 -c "import hid; print('hidapi OK')"

# Restart service
sudo systemctl restart odoo-hardware-service
```

---

## Advanced Configuration

### Multi-Station Scale Deployment

Each POS station can have its own independent scale with different hardware and configuration.

**Deployment Scenarios:**

**Scenario 1: All Stations with Scales**
```
Station 1: Serial Toledo 8217 scale @ /dev/ttyUSB0
Station 2: USB HID scale (0x0eb8:0xf000)
Station 3: Serial Generic scale @ /dev/ttyUSB0
Station 4: Serial Toledo scale @ /dev/ttyUSB1
```

**Scenario 2: Mixed Configuration**
```
Station 1: Print + Serial Scale (cashier station with weighing)
Station 2: Print only (express checkout, no weighing)
Station 3: Print + USB HID Scale (produce section)
Station 4: Print only (customer service)
```

### Multi-Station Configuration Examples

**Station 1 - Toledo 8217 Serial Scale:**
```json
{
  "odoo_url": "http://192.168.1.50:8069",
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
    "port": "/dev/ttyUSB0",
    "baudrate": 9600,
    "protocol": "toledo_8217",
    "timeout": 1.0,
    "read_interval": 0.5,
    "webhook_on_change": true,
    "change_threshold": 0.01
  },
  "log_level": "INFO"
}
```

**Station 2 - USB HID Scale:**
```json
{
  "odoo_url": "http://192.168.1.50:8069",
  "database": "pos_production",
  "station_id": 2,
  "poll_interval": 5,
  "printer": {
    "type": "usb",
    "vendor_id": "0x04b8",
    "product_id": "0x0202"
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

**Station 3 - ASCII Generic Serial Scale:**
```json
{
  "odoo_url": "http://192.168.1.50:8069",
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
    "port": "/dev/ttyUSB0",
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

**Station 4 - Print Only (No Scale):**
```json
{
  "odoo_url": "http://192.168.1.50:8069",
  "database": "pos_production",
  "station_id": 4,
  "poll_interval": 5,
  "printer": {
    "type": "usb",
    "vendor_id": "0x1fc9",
    "product_id": "0x2014"
  },
  "log_level": "INFO"
}
```

### Cross-Station Prevention

**Critical Rule:** POS sessions bind to one station. Weight readings from other stations are rejected.

**How It Works:**
1. Cashier opens POS session at Station 1 → session binds to Station 1
2. Cashier selects weight-based product → POS shows: "Place item on scale at Station 1"
3. If weight reading arrives from Station 2 → Odoo rejects with error
4. Cashier must complete transaction at original station

**Validation Flow:**
```
Weight Reading Webhook Arrives
    ↓
Odoo checks: webhook.station_id == session.station_id
    ↓
Match? → Accept reading, send to POS UI
    ↓
Mismatch? → Reject with 400 error: "Wrong station"
```

**Why This Matters:**
- Prevents accidental cross-contamination of transactions
- Ensures audit trail integrity (each transaction tied to one station)
- Avoids confusion in multi-cashier environments

### Deploying Multiple Scales

**Method 1: Sequential Installation**

On each station computer:

```bash
# Station 1
sudo bash install_station_enhanced.sh \
  --odoo-url http://192.168.1.50:8069 \
  --station-id 1 \
  --enable-scale --scale-type serial --scale-port /dev/ttyUSB0

# Station 2
sudo bash install_station_enhanced.sh \
  --odoo-url http://192.168.1.50:8069 \
  --station-id 2 \
  --enable-scale --scale-type usb_hid

# Station 3
sudo bash install_station_enhanced.sh \
  --odoo-url http://192.168.1.50:8069 \
  --station-id 3 \
  --enable-scale --scale-type serial

# Station 4 (no scale)
sudo bash install_station_enhanced.sh \
  --odoo-url http://192.168.1.50:8069 \
  --station-id 4
```

**Method 2: Network Deployment with SSH**

```bash
# From central management computer
ODOO_URL="http://192.168.1.50:8069"

# Deploy to all stations
for station_num in 1 2 3 4; do
  case $station_num in
    1)
      ssh "station${station_num}" "bash /tmp/install_station_enhanced.sh \
        --odoo-url $ODOO_URL --station-id $station_num \
        --enable-scale --scale-type serial --scale-port /dev/ttyUSB0"
      ;;
    2)
      ssh "station${station_num}" "bash /tmp/install_station_enhanced.sh \
        --odoo-url $ODOO_URL --station-id $station_num \
        --enable-scale --scale-type usb_hid"
      ;;
    3)
      ssh "station${station_num}" "bash /tmp/install_station_enhanced.sh \
        --odoo-url $ODOO_URL --station-id $station_num \
        --enable-scale --scale-type serial"
      ;;
    4)
      ssh "station${station_num}" "bash /tmp/install_station_enhanced.sh \
        --odoo-url $ODOO_URL --station-id $station_num"
      ;;
  esac
done
```

### Testing Multi-Station Scales

**Test Each Station Independently:**

```bash
# Station 1
ssh station1 'sudo journalctl -u odoo-hardware-service -f | grep -i weight'

# Station 2
ssh station2 'sudo journalctl -u odoo-hardware-service -f | grep -i weight'

# Station 3
ssh station3 'sudo journalctl -u odoo-hardware-service -f | grep -i weight'
```

**Verify Cross-Station Prevention:**

1. Open POS session at Station 1
2. Select weight-based product
3. Place item on Station 2's scale
4. **Expected Result:** Odoo rejects weight reading with error
5. Move item to Station 1's scale
6. **Expected Result:** Weight appears in POS UI

**Check All Stations from Odoo:**

```sql
-- In Odoo database
SELECT
    s.id as station_id,
    s.name,
    s.is_online,
    s.last_heartbeat,
    d.name as scale_name,
    d.device_type,
    d.connection_type
FROM pos_hardware_station s
LEFT JOIN pos_hardware_device d ON d.station_id = s.id AND d.device_type = 'scale'
ORDER BY s.id;
```

**Monitor All Scale Webhooks:**

```sql
-- Recent weight readings from all stations
SELECT
    station_id,
    event_type,
    payload->>'weight' as weight,
    payload->>'unit' as unit,
    payload->>'stable' as stable,
    timestamp
FROM pos_hardware_webhook_log
WHERE event_type = 'weight_reading'
ORDER BY timestamp DESC
LIMIT 20;
```

### Troubleshooting Multi-Station Issues

**Issue: Weight from Station 2 shows at Station 1**

This should NOT happen due to cross-station prevention. If it does:

1. **Check session binding:**
```sql
SELECT id, station_id, session_binding_id
FROM pos_hardware_station
WHERE id IN (1, 2);
```

2. **Check webhook validation:**
```python
# In webhook receiver (addons/pos_hardware/controllers/webhook.py)
# Ensure validation exists:
if webhook_station_id != session.station_id:
    return {'error': 'Wrong station'}, 400
```

**Issue: Same /dev/ttyUSB0 on Different Stations**

This is NORMAL. Each station is a separate computer, so /dev/ttyUSB0 is local to that machine.

```
Station 1 Computer: /dev/ttyUSB0 → Toledo scale
Station 2 Computer: /dev/ttyUSB0 → Generic scale (different hardware)
Station 3 Computer: /dev/ttyUSB0 → Another scale
```

No conflict because they're different machines.

**Issue: One Station's Scale Works, Others Don't**

**Check each station individually:**

```bash
# On each station computer
sudo systemctl status odoo-hardware-service
sudo journalctl -u odoo-hardware-service -n 50

# Check scale connection
lsusb | grep -i scale  # For USB HID
ls -la /dev/ttyUSB*     # For serial

# Test scale reading manually
cat /dev/ttyUSB0        # Should show weight data
```

**Verify configuration differences:**

```bash
# On each station
cat /etc/odoo-hardware-service/config.json | grep -A 10 '"scale"'

# Compare station_id values
cat /etc/odoo-hardware-service/config.json | grep station_id
```

### Scale Auto-Detection (Experimental)

```json
{
  "scale": {
    "type": "serial",
    "port": "/dev/ttyUSB0",
    "protocol": "auto",  // Will attempt to detect protocol
    "baudrate": 9600
  }
}
```

**Note:** Auto-detection is experimental and may not work with all scales.

### Custom Scale Protocols

To add support for a custom scale protocol:

1. Edit `scale_reader.py`
2. Add new `ScaleProtocol` enum value
3. Implement new parsing method (e.g., `_parse_custom_protocol`)
4. Add to protocol selection in `read()` method

---

## Resources

- **Scale Reader Module**: [`scale_reader.py`](../scale_reader.py)
- **Hardware Service**: [`odoo_hardware_service.py`](../odoo_hardware_service.py)
- **Main Installation Guide**: [INSTALLATION.md](INSTALLATION.md)
- **Station Setup**: [STATION_SETUP.md](STATION_SETUP.md)
- **Planning Document**: [PLANNING.md](../PLANNING.md)

---

## FAQ

**Q: Do I need to configure the scale in Odoo UI?**
A: Yes, you still need to create a Hardware Device in Odoo for the scale and link it to your Hardware Station.

**Q: Can I use the same USB port for printer and scale?**
A: No, each device needs its own USB port. USB printers typically use vendor-specific protocols, while scales may use HID or serial.

**Q: Does the scale need special drivers on Linux?**
A: No, Linux has built-in support for USB HID and serial devices. You only need `pyserial` and `hidapi` Python libraries.

**Q: What's the minimum weight the scale can read?**
A: Depends on your scale hardware. The software doesn't impose limits. Set `change_threshold` based on your scale's precision.

**Q: Can I use a network (Ethernet/WiFi) scale?**
A: Not currently supported. USB HID and RS-232 only. Network scales could be added in Phase 3.

**Q: How do I calibrate the scale?**
A: Scale calibration is done on the hardware itself, not in software. Refer to your scale's manual.

**Q: Can each station have a different type of scale?**
A: Yes! Station 1 can have a USB HID scale, Station 2 can have a serial Toledo scale, Station 3 can have no scale, etc. Each station's configuration is independent.

**Q: Can I use /dev/ttyUSB0 on multiple stations?**
A: Yes, because each station is a separate computer. /dev/ttyUSB0 on Station 1 is different hardware from /dev/ttyUSB0 on Station 2.

**Q: What happens if I weigh a product on the wrong station's scale?**
A: Odoo will reject the weight reading. POS sessions bind to one station, and weights from other stations are automatically rejected to prevent cross-station transaction errors.

**Q: Can I have multiple scales on one station?**
A: Not currently. Each station supports one scale. If you need multiple scales, deploy multiple stations (each with its own station_id).

---

**Last Updated**: 2025-11-20
**Status**: Phase 2 - Scale Support Implementation
