#!/bin/bash
#
# Odoo POS Hardware Station Installation Script
# Installs and configures the Odoo Print Service on a POS station
#
# Usage:
#   sudo bash install_station.sh
#
# Or with parameters:
#   sudo bash install_station.sh --odoo-url http://192.168.1.50:8069 --station-id 2

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Default configuration
ODOO_URL="http://localhost:8069"
STATION_ID="1"
PRINTER_TYPE="usb"
PRINTER_VENDOR_ID="0x1fc9"
PRINTER_PRODUCT_ID="0x2014"
POLL_INTERVAL="5"

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --odoo-url)
            ODOO_URL="$2"
            shift 2
            ;;
        --station-id)
            STATION_ID="$2"
            shift 2
            ;;
        --printer-type)
            PRINTER_TYPE="$2"
            shift 2
            ;;
        --vendor-id)
            PRINTER_VENDOR_ID="$2"
            shift 2
            ;;
        --product-id)
            PRINTER_PRODUCT_ID="$2"
            shift 2
            ;;
        --help)
            echo "Usage: sudo bash install_station.sh [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --odoo-url URL          Odoo server URL (default: http://localhost:8069)"
            echo "  --station-id ID         Station ID in Odoo (default: 1)"
            echo "  --printer-type TYPE     Printer type: usb, serial, network (default: usb)"
            echo "  --vendor-id ID          USB vendor ID (default: 0x1fc9)"
            echo "  --product-id ID         USB product ID (default: 0x2014)"
            echo "  --help                  Show this help message"
            exit 0
            ;;
        *)
            echo -e "${RED}Unknown option: $1${NC}"
            exit 1
            ;;
    esac
done

# Check if running as root
if [[ $EUID -ne 0 ]]; then
   echo -e "${RED}This script must be run as root${NC}"
   echo "Please run: sudo bash install_station.sh"
   exit 1
fi

echo -e "${GREEN}======================================${NC}"
echo -e "${GREEN}Odoo POS Hardware Station Installer${NC}"
echo -e "${GREEN}======================================${NC}"
echo ""

# Prompt for configuration if not provided via command line
echo "Current configuration:"
echo "  Odoo URL:    $ODOO_URL"
echo "  Station ID:  $STATION_ID"
echo "  Printer:     $PRINTER_TYPE ($PRINTER_VENDOR_ID:$PRINTER_PRODUCT_ID)"
echo ""

# Ask if user wants to change settings
read -p "Would you like to customize these settings? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo ""
    read -p "Enter Odoo server URL (e.g., http://192.168.1.50:8069): " custom_url
    if [[ -n "$custom_url" ]]; then
        ODOO_URL="$custom_url"
    fi

    read -p "Enter Station ID (default: $STATION_ID): " custom_id
    if [[ -n "$custom_id" ]]; then
        STATION_ID="$custom_id"
    fi

    echo ""
    echo "Printer configuration:"
    echo "  Current: $PRINTER_TYPE ($PRINTER_VENDOR_ID:$PRINTER_PRODUCT_ID)"
    read -p "Change printer settings? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        read -p "Enter USB Vendor ID (e.g., 0x1fc9): " custom_vendor
        if [[ -n "$custom_vendor" ]]; then
            PRINTER_VENDOR_ID="$custom_vendor"
        fi

        read -p "Enter USB Product ID (e.g., 0x2014): " custom_product
        if [[ -n "$custom_product" ]]; then
            PRINTER_PRODUCT_ID="$custom_product"
        fi
    fi
fi

echo ""
echo "Final configuration:"
echo "  Odoo URL:    $ODOO_URL"
echo "  Station ID:  $STATION_ID"
echo "  Printer:     $PRINTER_TYPE ($PRINTER_VENDOR_ID:$PRINTER_PRODUCT_ID)"
echo ""
read -p "Continue with installation? (y/n) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Installation cancelled"
    exit 0
fi

echo ""
echo -e "${YELLOW}Step 1/7: Installing system dependencies...${NC}"
apt-get update
apt-get install -y python3 python3-pip python3-venv libusb-1.0-0-dev libudev-dev

echo ""
echo -e "${YELLOW}Step 2/7: Installing Python packages...${NC}"
pip3 install --break-system-packages python-escpos requests pyusb

echo ""
echo -e "${YELLOW}Step 3/7: Creating service user...${NC}"
if ! id "odoo-print" &>/dev/null; then
    useradd --system --no-create-home --shell /bin/false odoo-print
    echo "Created user: odoo-print"
else
    echo "User odoo-print already exists"
fi

echo ""
echo -e "${YELLOW}Step 4/7: Creating directories...${NC}"
mkdir -p /etc/odoo-print-service
mkdir -p /var/lib/odoo-print-service
mkdir -p /var/log/odoo-print-service
chown odoo-print:odoo-print /var/lib/odoo-print-service
chown odoo-print:odoo-print /var/log/odoo-print-service

echo ""
echo -e "${YELLOW}Step 5/7: Installing service files...${NC}"

# Copy service script
cat > /usr/local/bin/odoo_print_service.py << 'EOFPYTHON'
#!/usr/bin/env python3
"""Odoo Print Service - Production polling service"""
import os, sys, requests, base64, time, json, logging, signal
from datetime import datetime

CONFIG_FILE = os.environ.get('ODOO_PRINT_CONFIG', '/etc/odoo-print-service/config.json')
shutdown_flag = False

def signal_handler(signum, frame):
    global shutdown_flag
    logging.info(f"Received signal {signum}, shutting down...")
    shutdown_flag = True

def load_config():
    with open(CONFIG_FILE, 'r') as f:
        return json.load(f)

def get_printer(config):
    try:
        from escpos.printer import Usb, Serial, Network
        pc = config['printer']
        if pc['type'] == 'usb':
            return Usb(int(pc['vendor_id'], 16), int(pc['product_id'], 16))
        elif pc['type'] == 'serial':
            return Serial(devfile=pc['device'], baudrate=pc.get('baudrate', 9600))
        elif pc['type'] == 'network':
            return Network(pc['host'], pc.get('port', 9100))
    except Exception as e:
        logging.error(f"Printer init failed: {e}")
        return None

def poll_queue(config):
    try:
        r = requests.get(f"{config['odoo_url']}/pos/api/queue/{config['station_id']}", params={'limit': 10}, timeout=5)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        logging.error(f"Poll failed: {e}")
        return []

def print_job(job, printer):
    try:
        data = base64.b64decode(job['receipt_data'])
        logging.info(f"Printing job {job['job_id']} ({len(data)} bytes)")
        if printer:
            printer._raw(data)
        return True, "OK"
    except Exception as e:
        return False, str(e)

def send_webhook(job_id, success, msg, config):
    try:
        payload = {'jsonrpc': '2.0', 'method': 'call', 'params': {
            'job_id': job_id, 'status': 'printed' if success else 'failed',
            'message': msg, 'timestamp': datetime.utcnow().isoformat() + 'Z',
            'webhook_uuid': f'srv-{job_id}-{int(time.time())}'
        }}
        requests.post(f"{config['odoo_url']}/pos/api/webhook/print-job/{config['station_id']}/result",
                     json=payload, timeout=5)
    except Exception as e:
        logging.error(f"Webhook failed: {e}")

def main():
    global shutdown_flag
    config = load_config()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)

    printer = get_printer(config)
    logging.info(f"Service started: {config['odoo_url']} Station#{config['station_id']}")

    while not shutdown_flag:
        try:
            for job in poll_queue(config):
                if shutdown_flag: break
                success, msg = print_job(job, printer)
                send_webhook(job['job_id'], success, msg, config)
            time.sleep(config.get('poll_interval', 5))
        except Exception as e:
            logging.error(f"Loop error: {e}")
            time.sleep(5)

    logging.info("Service stopped")

if __name__ == '__main__':
    main()
EOFPYTHON

chmod +x /usr/local/bin/odoo_print_service.py

# Create configuration file
cat > /etc/odoo-print-service/config.json << EOFJSON
{
  "odoo_url": "$ODOO_URL",
  "station_id": $STATION_ID,
  "poll_interval": $POLL_INTERVAL,
  "printer": {
    "type": "$PRINTER_TYPE",
    "vendor_id": "$PRINTER_VENDOR_ID",
    "product_id": "$PRINTER_PRODUCT_ID"
  },
  "log_level": "INFO"
}
EOFJSON

echo "Created configuration: /etc/odoo-print-service/config.json"

# Create systemd service
cat > /etc/systemd/system/odoo-print-service.service << 'EOFSERVICE'
[Unit]
Description=Odoo Print Service
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=odoo-print
Group=odoo-print
ExecStart=/usr/bin/python3 /usr/local/bin/odoo_print_service.py
Environment="ODOO_PRINT_CONFIG=/etc/odoo-print-service/config.json"
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal
SyslogIdentifier=odoo-print

[Install]
WantedBy=multi-user.target
EOFSERVICE

echo ""
echo -e "${YELLOW}Step 6/7: Configuring USB permissions...${NC}"

# Find connected USB printer
echo "Searching for USB printers..."
lsusb | grep -i "printer\|pos\|receipt" || echo "  (No printers auto-detected)"

# Create udev rules
cat > /etc/udev/rules.d/99-odoo-printer.rules << EOFUDEV
# USB Printers for Odoo POS
SUBSYSTEM=="usb", ATTR{idVendor}=="1fc9", ATTR{idProduct}=="2014", MODE="0666", GROUP="odoo-print"
# Add your printer's vendor/product ID here if different
EOFUDEV

udevadm control --reload-rules
udevadm trigger

echo ""
echo -e "${YELLOW}Step 7/7: Starting service...${NC}"
systemctl daemon-reload
systemctl enable odoo-print-service
systemctl start odoo-print-service

echo ""
echo -e "${GREEN}======================================${NC}"
echo -e "${GREEN}Installation Complete!${NC}"
echo -e "${GREEN}======================================${NC}"
echo ""
echo "Service Status:"
systemctl status odoo-print-service --no-pager || true

echo ""
echo "Useful Commands:"
echo "  sudo systemctl status odoo-print-service    # Check status"
echo "  sudo systemctl restart odoo-print-service   # Restart service"
echo "  sudo journalctl -u odoo-print-service -f    # View logs"
echo "  sudo nano /etc/odoo-print-service/config.json  # Edit config"
echo ""
echo "Configuration file: /etc/odoo-print-service/config.json"
echo "Service logs: sudo journalctl -u odoo-print-service"
echo ""
echo -e "${YELLOW}Next Steps:${NC}"
echo "1. Verify printer connection: lsusb"
echo "2. Test printing from Odoo UI (Hardware Stations → Test Print)"
echo "3. Check logs: sudo journalctl -u odoo-print-service -f"
echo ""
