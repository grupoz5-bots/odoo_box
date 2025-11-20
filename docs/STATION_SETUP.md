# POS Station Setup Guide

Quick guide to installing and configuring Odoo Print Service on POS stations.

---

## Quick Start (5 Minutes)

### Prerequisites

- Linux computer (Ubuntu 20.04+, Debian 11+, or similar)
- ESC/POS receipt printer (USB, Serial, or Network)
- Network access to Odoo server
- Root/sudo access

### Step 1: Download Installation Script

On the POS station computer:

```bash
# Download from your Odoo server or git repository
wget http://your-odoo-server/path/to/install_station.sh

# Or copy from USB drive, etc.
```

### Step 2: Run Installation

**Interactive installation** (recommended for first-time setup):

```bash
sudo bash install_station.sh
```

The script will:
1. Show current default configuration
2. Ask if you want to customize settings
3. Prompt for Odoo server URL (e.g., http://192.168.1.50:8069 or http://localhost:8069)
4. Prompt for Station ID
5. Optionally prompt for printer USB IDs
6. Show final configuration before installing

**Example interactive session:**
```
Current configuration:
  Odoo URL:    http://localhost:8069
  Station ID:  1
  Printer:     usb (0x1fc9:0x2014)

Would you like to customize these settings? (y/n) y

Enter Odoo server URL (e.g., http://192.168.1.50:8069): http://192.168.1.100:8069
Enter Station ID (default: 1): 2

Printer configuration:
  Current: usb (0x1fc9:0x2014)
Change printer settings? (y/n) n

Final configuration:
  Odoo URL:    http://192.168.1.100:8069
  Station ID:  2
  Printer:     usb (0x1fc9:0x2014)

Continue with installation? (y/n) y
```

**Non-interactive installation** (specify all parameters):

```bash
sudo bash install_station.sh \
  --odoo-url http://192.168.1.50:8069 \
  --station-id 2
```

**Full custom installation:**

```bash
sudo bash install_station.sh \
  --odoo-url http://192.168.1.50:8069 \
  --station-id 3 \
  --printer-type usb \
  --vendor-id 0x04b8 \
  --product-id 0x0202
```

### Step 3: Verify Installation

```bash
# Check service status
sudo systemctl status odoo-print-service

# View live logs
sudo journalctl -u odoo-print-service -f
```

### Step 4: Test Printing

1. Open Odoo web interface
2. Go to **Point of Sale → Hardware → Stations**
3. Click on your station
4. Click **"Test Print"** button
5. Receipt should print within 5 seconds!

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

After installation, configuration is stored in:

**`/etc/odoo-print-service/config.json`**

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
  "log_level": "INFO"
}
```

### Printer Types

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

### Applying Configuration Changes

After editing `/etc/odoo-print-service/config.json`:

```bash
sudo systemctl restart odoo-print-service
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

For deploying to multiple stations:

### Method 1: USB Drive

1. Copy `install_station.sh` to USB drive
2. Create `station_configs.txt` with one line per station:
   ```
   --odoo-url http://192.168.1.50:8069 --station-id 1 --vendor-id 0x1fc9 --product-id 0x2014
   --odoo-url http://192.168.1.50:8069 --station-id 2 --vendor-id 0x04b8 --product-id 0x0202
   ```
3. On each station, run:
   ```bash
   sudo bash install_station.sh <paste config line here>
   ```

### Method 2: Network Deployment

```bash
# From a central computer with SSH access to all stations
for station in station1 station2 station3; do
  scp install_station.sh $station:/tmp/
  ssh $station "sudo bash /tmp/install_station.sh --odoo-url http://192.168.1.50:8069 --station-id \$ID"
done
```

### Method 3: Ansible Playbook

```yaml
# deploy_stations.yml
- hosts: pos_stations
  become: yes
  tasks:
    - name: Copy installation script
      copy:
        src: install_station.sh
        dest: /tmp/install_station.sh
        mode: '0755'

    - name: Run installation
      shell: >
        bash /tmp/install_station.sh
        --odoo-url {{ odoo_url }}
        --station-id {{ station_id }}
        --vendor-id {{ printer_vendor_id }}
        --product-id {{ printer_product_id }}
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
A: Yes! This replaces PyWebDriver entirely. It's a standalone service that polls Odoo and prints directly.

**Q: Does this work with Windows?**
A: Not currently. Linux only. For Windows, you'll need PyWebDriver or a manual setup.

**Q: Can one station have multiple printers?**
A: Not in the current version. Each station can have one printer. Use multiple stations for multiple printers.

**Q: How do I change the station ID after installation?**
A: Edit `/etc/odoo-print-service/config.json` and restart the service.

**Q: Does this support scales?**
A: Not yet. Printer-only for now. Scale support planned for Phase 2.

---

## Support

- **Logs:** `sudo journalctl -u odoo-print-service -n 100`
- **Configuration:** `/etc/odoo-print-service/config.json`
- **Service Status:** `sudo systemctl status odoo-print-service`

For issues, check:
1. Service logs
2. Odoo connectivity (`curl http://your-odoo:8069/web/health`)
3. Printer connection (`lsusb`)
4. USB permissions (`ls -la /dev/bus/usb/`)
