# POS Station Setup Guide

Complete guide for installing and configuring Odoo Hardware Service on POS stations. Supports both print-only and hardware (print + scale) modes.

---

## Quick Start (5 Minutes)

### Prerequisites

- Linux computer (Ubuntu 20.04+, Debian 11+, or similar)
- ESC/POS receipt printer (USB, Serial, or Network)
- *Optional:* USB HID or RS-232 scale
- Network access to Odoo server
- Root/sudo access

### Step 1: Download Installation Script

On the POS station computer:

```bash
# Download from your Odoo server or git repository
wget http://your-odoo-server/path/to/install_station_enhanced.sh

# Or copy from USB drive, etc.
```

**Note:** Use `install_station_enhanced.sh` (the current version with scale support). The older `install_station.sh` is deprecated.

### Step 2: Run Installation

**Interactive installation** (recommended for first-time setup):

```bash
sudo bash install_station_enhanced.sh
```

The script will:
1. Show current default configuration
2. Ask if you want to customize settings
3. Prompt for Odoo server URL (e.g., http://192.168.1.50:8069 or http://localhost:8069)
4. Prompt for Station ID
5. Ask if you want to enable scale support
6. Auto-detect USB devices and serial ports
7. Optionally prompt for printer USB IDs
8. Optionally configure scale (type, port, protocol)
9. Show final configuration before installing

**Example interactive session (print + scale):**
```
Current configuration:
  Odoo URL:    http://localhost:8069
  Station ID:  1
  Printer:     usb (0x1fc9:0x2014)
  Scale:       Disabled

Would you like to customize these settings? (y/n) y

Enter Odoo server URL (default: http://localhost:8069): http://192.168.1.50:8069
Enter Station ID (default: 1): 2

=== Printer Configuration ===
Detecting USB devices...
USB Printers detected:
  Bus 001 Device 005: ID 1fc9:2014 3nStar TSP143

Change printer settings? (y/n) n

=== Scale Configuration ===
Do you want to enable scale support? (y/n) y

Scale Type:
  1) Serial (RS-232 via USB adapter)
  2) USB HID (Direct USB scale)
Select scale type (1/2, default: 1): 1

RS-232 Serial Scale Configuration:
Detecting serial ports...
  Found: /dev/ttyUSB0

Serial port (default: /dev/ttyUSB0):
Baud rate (default: 9600):
Scale Protocols:
  1) ascii_generic - Most compatible (default)
  2) toledo_8217 - Mettler Toledo 8217
  3) toledo_generic - Generic Toledo
Select protocol (1/2/3, default: 1): 1

=== Final Configuration ===
  Odoo URL:      http://192.168.1.50:8069
  Station ID:    2
  Service Type:  Hardware (Print + Scale)

Printer:
  Type:          usb
  USB IDs:       0x1fc9:0x2014

Scale:
  Enabled:       Yes
  Type:          serial
  Port:          /dev/ttyUSB0
  Baud Rate:     9600
  Protocol:      ascii_generic

Continue with installation? (y/n) y
```

**Non-interactive installation** (print-only):

```bash
sudo bash install_station_enhanced.sh \
  --odoo-url http://192.168.1.50:8069 \
  --station-id 2
```

**Full installation with scale support:**

```bash
sudo bash install_station_enhanced.sh \
  --odoo-url http://192.168.1.50:8069 \
  --station-id 3 \
  --enable-scale \
  --scale-type serial \
  --scale-port /dev/ttyUSB0
```

**Custom printer IDs:**

```bash
sudo bash install_station_enhanced.sh \
  --odoo-url http://192.168.1.50:8069 \
  --station-id 1 \
  --vendor-id 0x04b8 \
  --product-id 0x0202
```

### Step 3: Verify Installation

The service name depends on whether you enabled scale support:
- **Print-only mode:** `odoo-print-service`
- **Hardware mode (print + scale):** `odoo-hardware-service`

```bash
# Check service status (print-only)
sudo systemctl status odoo-print-service

# Or for hardware mode (print + scale)
sudo systemctl status odoo-hardware-service

# View live logs
sudo journalctl -u odoo-hardware-service -f
```

### Step 4: Test Hardware

**Testing Printer:**
1. Open Odoo web interface
2. Go to **Point of Sale → Hardware → Stations**
3. Click on your station
4. Click **"Test Print"** button
5. Receipt should print within 5 seconds!

**Testing Scale** (if enabled):
1. Place an item on the scale
2. Check the service logs for weight readings:
   ```bash
   sudo journalctl -u odoo-hardware-service -f
   ```
3. You should see messages like:
   ```
   Weight reading: 0.125 kg (stable)
   Sending weight webhook to Odoo...
   ```
4. In POS UI, weight readings will appear automatically when weighing products

---

## Finding Your Printer's USB IDs

If the auto-installation doesn't find your printer:

```bash
# List all USB devices
lsusb

# Example output:
# Bus 002 Device 005: ID 04b8:0202 Seiko Epson Corp. TM-T20
#                         ^^^^:^^^^
#                      Vendor  Product
```

Use the vendor and product IDs in the installation command:

```bash
sudo bash install_station.sh \
  --vendor-id 0x04b8 \
  --product-id 0x0202
```

---

## Configuration

Configuration location depends on service type:
- **Print-only:** `/etc/odoo-print-service/config.json`
- **Hardware mode:** `/etc/odoo-hardware-service/config.json`

### Print-Only Configuration

**`/etc/odoo-print-service/config.json`**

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
  "log_level": "INFO"
}
```

### Hardware Mode Configuration (Print + Scale)

**`/etc/odoo-hardware-service/config.json`**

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
    "protocol": "ascii_generic",
    "timeout": 1.0,
    "read_interval": 0.5,
    "webhook_on_change": true,
    "change_threshold": 0.01
  },
  "log_level": "INFO"
}
```

### Printer Configuration Options

**USB Printer:**
```json
"printer": {
  "type": "usb",
  "vendor_id": "0x04b8",
  "product_id": "0x0202"
}
```

**Serial Printer (RS-232):**
```json
"printer": {
  "type": "serial",
  "device": "/dev/ttyUSB0",
  "baudrate": 9600
}
```

**Network Printer:**
```json
"printer": {
  "type": "network",
  "host": "192.168.1.200",
  "port": 9100
}
```

### Scale Configuration Options

**RS-232 Serial Scale:**
```json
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
```

**USB HID Scale:**
```json
"scale": {
  "enabled": true,
  "type": "usb_hid",
  "vendor_id": "0x0eb8",
  "product_id": "0xf000",
  "read_interval": 0.5,
  "webhook_on_change": true,
  "change_threshold": 0.01
}
```

**Scale Protocols** (for serial scales):
- `ascii_generic` - Most compatible, works with many scales
- `toledo_8217` - Mettler Toledo 8217 protocol
- `toledo_generic` - Generic Toledo protocol

For detailed scale setup and troubleshooting, see [SCALE_SETUP.md](SCALE_SETUP.md).

### Applying Configuration Changes

After editing configuration files:

```bash
# For print-only service
sudo systemctl restart odoo-print-service

# For hardware service (print + scale)
sudo systemctl restart odoo-hardware-service
```

---

## Common Commands

### Service Management

```bash
# Start service
sudo systemctl start odoo-print-service

# Stop service
sudo systemctl stop odoo-print-service

# Restart service
sudo systemctl restart odoo-print-service

# Enable auto-start on boot
sudo systemctl enable odoo-print-service

# Disable auto-start
sudo systemctl disable odoo-print-service

# Check status
sudo systemctl status odoo-print-service
```

### Logging

```bash
# View last 50 log lines
sudo journalctl -u odoo-print-service -n 50

# Follow logs in real-time
sudo journalctl -u odoo-print-service -f

# View logs since boot
sudo journalctl -u odoo-print-service -b

# View logs for last hour
sudo journalctl -u odoo-print-service --since "1 hour ago"
```

### Diagnostics

```bash
# Check if service is running
systemctl is-active odoo-print-service

# Check if service is enabled
systemctl is-enabled odoo-print-service

# Test network connectivity to Odoo
curl http://192.168.1.50:8069/web/health

# Check printer connection
lsusb | grep -i printer

# View configuration
cat /etc/odoo-print-service/config.json
```

---

## Troubleshooting

### Service Won't Start

**Check logs:**
```bash
sudo journalctl -u odoo-print-service -n 100
```

**Common issues:**

1. **Can't connect to Odoo:**
   - Verify Odoo URL in config: `cat /etc/odoo-print-service/config.json`
   - Should be `"odoo_url": "http://localhost:8069"` if Odoo is on the same machine
   - Or `"odoo_url": "http://192.168.1.50:8069"` for remote Odoo server
   - Test connectivity: `curl http://your-odoo:8069/web/health`
   - Check firewall: `sudo ufw status`
   - Test from station: `ping your-odoo-server`

2. **Printer not found:**
   - List USB devices: `lsusb`
   - Check permissions: `ls -la /dev/bus/usb/`
   - Verify vendor/product IDs in config

3. **Permission denied:**
   - Check USB udev rules: `/etc/udev/rules.d/99-odoo-printer.rules`
   - Reload udev: `sudo udevadm control --reload-rules && sudo udevadm trigger`

4. **Missing USB library (printer doesn't print):**
   - Error: `Printing with USB connection requires a usb library`
   - Solution: Install pyusb
   ```bash
   pip3 install --break-system-packages pyusb
   sudo systemctl restart odoo-print-service
   ```
   - Test if it works:
   ```bash
   python3 << 'EOF'
   from escpos.printer import Usb
   printer = Usb(0x1fc9, 0x2014)  # Use your IDs
   printer.text("Test\n")
   printer.cut()
   print("Success!")
   EOF
   ```

### Print Jobs Not Processing

**Check queue:**
```bash
# From station, check if jobs are visible
curl http://your-odoo:8069/pos/api/queue/1
```

**Verify service is polling:**
```bash
sudo journalctl -u odoo-print-service -f
# Should see "Found N print job(s)" messages
```

**Manual test:**
```bash
# Stop service
sudo systemctl stop odoo-print-service

# Run manually to see detailed output
sudo /usr/bin/python3 /usr/local/bin/odoo_print_service.py
# Press Ctrl+C to stop
```

### Printer Prints Garbage

**Causes:**
- Wrong baud rate (serial printers)
- Wrong encoding
- Incompatible ESC/POS commands

**Solutions:**
1. Test with simple text print from command line
2. Check printer manual for supported commands
3. Verify printer is ESC/POS compatible

---

## Uninstallation

To completely remove the service:

```bash
# Stop and disable service
sudo systemctl stop odoo-print-service
sudo systemctl disable odoo-print-service

# Remove service files
sudo rm /etc/systemd/system/odoo-print-service.service
sudo rm /usr/local/bin/odoo_print_service.py
sudo rm -rf /etc/odoo-print-service
sudo rm -rf /var/lib/odoo-print-service
sudo rm -rf /var/log/odoo-print-service

# Remove user
sudo userdel odoo-print

# Reload systemd
sudo systemctl daemon-reload
```

---

## Multi-Station Deployment

Deploy to 2-5 POS stations with independent hardware configurations.

### Understanding Multi-Station Architecture

**Key Concepts:**
- Each station has a unique `station_id` (1, 2, 3, etc.)
- Each station can have different hardware (different printers, different scales)
- Stations share the same Odoo URL and database
- **Cross-Station Prevention:** POS sessions bind to one station to prevent transactions across multiple stations

**Example Topology:**
```
Odoo Server (192.168.1.50:8069)
├── Station 1: 3nStar TSP143 printer + Toledo RS-232 scale
├── Station 2: Epson TM-T20 printer + USB HID scale
├── Station 3: 3nStar TSP143 printer (print-only, no scale)
└── Station 4: Network printer + Toledo scale
```

### Configuration Examples for Each Station

**Station 1** - Print + Serial Scale:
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
    "protocol": "ascii_generic"
  },
  "log_level": "INFO"
}
```

**Station 2** - Print + USB HID Scale:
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
    "product_id": "0xf000"
  },
  "log_level": "INFO"
}
```

**Station 3** - Print Only (No Scale):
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
  "log_level": "INFO"
}
```

**Station 4** - Network Printer + Serial Scale:
```json
{
  "odoo_url": "http://192.168.1.50:8069",
  "database": "pos_production",
  "station_id": 4,
  "poll_interval": 5,
  "printer": {
    "type": "network",
    "host": "192.168.1.200",
    "port": 9100
  },
  "scale": {
    "enabled": true,
    "type": "serial",
    "port": "/dev/ttyUSB0",
    "baudrate": 9600,
    "protocol": "toledo_8217"
  },
  "log_level": "INFO"
}
```

### Cross-Station Transaction Prevention

**Critical Business Rule:** A POS session binds to exactly one station. Users cannot weigh products on a different station's scale mid-transaction.

**How It Works:**
1. POS session starts → binds to station (e.g., Station 1)
2. User selects weight-based product → weight modal shows: "Use scale at Station 1"
3. Weight webhook arrives → Odoo validates: `webhook.station_id == session.station_id`
4. If mismatch → Odoo rejects with error: "Product must be weighed at original station"

**Why This Matters:**
- Prevents confusion when multiple cashiers work simultaneously
- Ensures transactions complete at the correct station
- Maintains audit trail integrity

### Deployment Method 1: USB Drive

1. Copy `install_station_enhanced.sh` and related files to USB drive:
   ```bash
   # Files to copy:
   - install_station_enhanced.sh
   - odoo_print_service.py
   - odoo_hardware_service.py
   - scale_reader.py
   ```

2. Create `station_configs.txt` with one line per station:
   ```
   --odoo-url http://192.168.1.50:8069 --station-id 1 --enable-scale --scale-type serial --scale-port /dev/ttyUSB0
   --odoo-url http://192.168.1.50:8069 --station-id 2 --enable-scale --scale-type usb_hid
   --odoo-url http://192.168.1.50:8069 --station-id 3
   --odoo-url http://192.168.1.50:8069 --station-id 4 --enable-scale --scale-type serial
   ```

3. On each station computer, insert USB and run:
   ```bash
   cd /media/usb  # or wherever USB is mounted
   sudo bash install_station_enhanced.sh <paste corresponding config line>
   ```

### Deployment Method 2: Network Deployment

**Prerequisites:** SSH access to all station computers

```bash
# From a central computer
ODOO_URL="http://192.168.1.50:8069"

# Station 1 - Print + Serial Scale
scp install_station_enhanced.sh scale_reader.py odoo_hardware_service.py station1:/tmp/
ssh station1 "cd /tmp && sudo bash install_station_enhanced.sh \
  --odoo-url $ODOO_URL --station-id 1 \
  --enable-scale --scale-type serial --scale-port /dev/ttyUSB0"

# Station 2 - Print + USB HID Scale
scp install_station_enhanced.sh scale_reader.py odoo_hardware_service.py station2:/tmp/
ssh station2 "cd /tmp && sudo bash install_station_enhanced.sh \
  --odoo-url $ODOO_URL --station-id 2 \
  --enable-scale --scale-type usb_hid"

# Station 3 - Print Only
scp install_station_enhanced.sh odoo_print_service.py station3:/tmp/
ssh station3 "cd /tmp && sudo bash install_station_enhanced.sh \
  --odoo-url $ODOO_URL --station-id 3"

# Station 4 - Network Printer + Scale
scp install_station_enhanced.sh scale_reader.py odoo_hardware_service.py station4:/tmp/
ssh station4 "cd /tmp && sudo bash install_station_enhanced.sh \
  --odoo-url $ODOO_URL --station-id 4 \
  --enable-scale --scale-type serial"
```

### Deployment Method 3: Ansible Playbook

```yaml
# deploy_stations.yml
- hosts: pos_stations
  become: yes
  vars:
    odoo_url: "http://192.168.1.50:8069"
    odoo_database: "pos_production"

  tasks:
    - name: Copy installation script
      copy:
        src: install_station_enhanced.sh
        dest: /tmp/install_station_enhanced.sh
        mode: '0755'

    - name: Copy Python service files
      copy:
        src: "{{ item }}"
        dest: /tmp/
        mode: '0644'
      with_items:
        - odoo_print_service.py
        - odoo_hardware_service.py
        - scale_reader.py

    - name: Install station
      shell: >
        cd /tmp && bash install_station_enhanced.sh
        --odoo-url {{ odoo_url }}
        --station-id {{ station_id }}
        {% if enable_scale %}--enable-scale{% endif %}
        {% if scale_type %}--scale-type {{ scale_type }}{% endif %}
        {% if scale_port %}--scale-port {{ scale_port }}{% endif %}
        --vendor-id {{ printer_vendor_id }}
        --product-id {{ printer_product_id }}
```

**Inventory file** (`inventory.yml`):
```yaml
pos_stations:
  hosts:
    station1:
      ansible_host: 192.168.1.101
      station_id: 1
      printer_vendor_id: "0x1fc9"
      printer_product_id: "0x2014"
      enable_scale: true
      scale_type: serial
      scale_port: /dev/ttyUSB0

    station2:
      ansible_host: 192.168.1.102
      station_id: 2
      printer_vendor_id: "0x04b8"
      printer_product_id: "0x0202"
      enable_scale: true
      scale_type: usb_hid

    station3:
      ansible_host: 192.168.1.103
      station_id: 3
      printer_vendor_id: "0x1fc9"
      printer_product_id: "0x2014"
      enable_scale: false

    station4:
      ansible_host: 192.168.1.104
      station_id: 4
      printer_vendor_id: "0x1fc9"
      printer_product_id: "0x2014"
      enable_scale: true
      scale_type: serial
      scale_port: /dev/ttyUSB0
```

**Run deployment:**
```bash
ansible-playbook -i inventory.yml deploy_stations.yml
```

### Verifying Multi-Station Deployment

**From Odoo UI:**
1. Go to **Point of Sale → Hardware → Stations**
2. Verify all stations appear with correct IDs
3. Check heartbeat status (should be "Online" with green indicator)
4. Test print on each station individually

**From Command Line:**
```bash
# Check all stations from Odoo server
for id in 1 2 3 4; do
  echo "=== Station $id ==="
  curl "http://192.168.1.50:8069/pos/api/queue/$id?limit=1"
done
```

**Monitor All Stations:**
```bash
# SSH to each station and check service status
for host in station1 station2 station3 station4; do
  echo "=== $host ===" ssh $host 'systemctl is-active odoo-*-service && journalctl -u odoo-*-service -n 5'
done
```

---

## Advanced Configuration

### Custom Poll Interval

For high-volume printing, reduce poll interval:

```json
{
  "poll_interval": 2
}
```

### Debug Logging

```json
{
  "log_level": "DEBUG"
}
```

Then restart and view logs:
```bash
sudo systemctl restart odoo-print-service
sudo journalctl -u odoo-print-service -f
```

### Resource Limits

Edit `/etc/systemd/system/odoo-print-service.service`:

```ini
[Service]
MemoryMax=512M
CPUQuota=50%
TasksMax=20
```

Then reload:
```bash
sudo systemctl daemon-reload
sudo systemctl restart odoo-print-service
```

---

## FAQ

**Q: Can I use this without PyWebDriver?**
A: Yes! This replaces PyWebDriver entirely. It's a standalone service that polls Odoo and controls hardware directly.

**Q: Does this work with Windows?**
A: Not currently. Linux only. Windows PowerShell installation script is planned for future release.

**Q: Can one station have multiple printers?**
A: Not in the current version. Each station can have one printer. Use multiple stations for multiple printers.

**Q: Can one station have multiple scales?**
A: No. Each station supports one scale. For multiple scales, deploy multiple stations.

**Q: How do I change the station ID after installation?**
A: Edit the config file (`/etc/odoo-print-service/config.json` or `/etc/odoo-hardware-service/config.json`) and restart the service.

**Q: Does this support scales?**
A: Yes! Scale support is available via `install_station_enhanced.sh` with `--enable-scale` flag. Supports USB HID and RS-232 scales. See [SCALE_SETUP.md](SCALE_SETUP.md) for details.

**Q: Can I upgrade from print-only to hardware mode (add scale)?**
A: Yes! Edit your config to add the scale section, install scale dependencies (`pip3 install --break-system-packages pyserial` or `hidapi`), copy `scale_reader.py` and `odoo_hardware_service.py` to `/usr/local/bin/`, update the systemd service file, and restart.

**Q: What happens if a scale reading comes from the wrong station?**
A: Odoo will reject it with an error message. POS sessions bind to one station to prevent cross-station transactions. The cashier must weigh products at their assigned station.

---

## Support

**Service Logs:**
```bash
# Print-only service
sudo journalctl -u odoo-print-service -n 100

# Hardware service (print + scale)
sudo journalctl -u odoo-hardware-service -n 100
```

**Configuration Files:**
- Print-only: `/etc/odoo-print-service/config.json`
- Hardware mode: `/etc/odoo-hardware-service/config.json`

**Service Status:**
```bash
# Check which service is running
systemctl list-units 'odoo-*-service'

# Check specific service
sudo systemctl status odoo-print-service
sudo systemctl status odoo-hardware-service
```

**Troubleshooting Checklist:**
1. Service logs (`journalctl -u odoo-*-service -n 100`)
2. Odoo connectivity (`curl http://your-odoo:8069/web/health`)
3. Printer connection (`lsusb`)
4. Scale connection (`lsusb` for USB HID, `ls -la /dev/ttyUSB*` for serial)
5. USB permissions (`ls -la /dev/bus/usb/`)
6. Configuration file syntax (`cat /etc/odoo-*/config.json | python3 -m json.tool`)

**For Scale Issues:**
See [SCALE_SETUP.md](SCALE_SETUP.md) for comprehensive scale troubleshooting guide.

**Related Documentation:**
- [SCALE_SETUP.md](SCALE_SETUP.md) - Complete scale setup and troubleshooting
- [SETUP_SUCCESS.md](../SETUP_SUCCESS.md) - Phase 1 completion summary
- [PHASE2_SUMMARY.md](PHASE2_SUMMARY.md) - Phase 2 implementation summary
