#!/bin/bash
#
# Odoo POS Hardware Station Installation Script (Enhanced with Scale Support)
# Installs and configures Odoo Print Service or Hardware Service (Print + Scale)
#
# Usage:
#   sudo bash install_station_enhanced.sh
#
# Or with parameters:
#   sudo bash install_station_enhanced.sh --odoo-url http://192.168.1.50:8069 --station-id 2 --enable-scale

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default configuration
ODOO_URL="http://localhost:8069"
STATION_ID="1"
PRINTER_TYPE="usb"
PRINTER_VENDOR_ID="0x1fc9"
PRINTER_PRODUCT_ID="0x2014"
POLL_INTERVAL="5"

# Scale configuration
ENABLE_SCALE="false"
SCALE_TYPE="serial"
SCALE_PORT="/dev/ttyUSB0"
SCALE_BAUDRATE="9600"
SCALE_PROTOCOL="ascii_generic"
SCALE_VENDOR_ID="0x0eb8"
SCALE_PRODUCT_ID="0xf000"
SCALE_READ_INTERVAL="0.5"

# Service type (print-only or hardware)
SERVICE_TYPE="print"  # print or hardware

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
        --enable-scale)
            ENABLE_SCALE="true"
            SERVICE_TYPE="hardware"
            shift
            ;;
        --scale-type)
            SCALE_TYPE="$2"
            shift 2
            ;;
        --scale-port)
            SCALE_PORT="$2"
            shift 2
            ;;
        --help)
            echo "Usage: sudo bash install_station_enhanced.sh [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --odoo-url URL          Odoo server URL (default: http://localhost:8069)"
            echo "  --station-id ID         Station ID in Odoo (default: 1)"
            echo "  --printer-type TYPE     Printer type: usb, serial, network (default: usb)"
            echo "  --vendor-id ID          USB vendor ID (default: 0x1fc9)"
            echo "  --product-id ID         USB product ID (default: 0x2014)"
            echo "  --enable-scale          Enable scale support"
            echo "  --scale-type TYPE       Scale type: serial, usb_hid (default: serial)"
            echo "  --scale-port PORT       Serial port for scale (default: /dev/ttyUSB0)"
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
   echo "Please run: sudo bash install_station_enhanced.sh"
   exit 1
fi

echo -e "${GREEN}============================================${NC}"
echo -e "${GREEN} Odoo POS Hardware Station Installer${NC}"
echo -e "${GREEN}  Enhanced with Scale Support${NC}"
echo -e "${GREEN}============================================${NC}"
echo ""

# Helper function to detect USB devices
detect_usb_devices() {
    echo -e "${BLUE}Detecting USB devices...${NC}"
    echo ""
    echo "USB Printers detected:"
    lsusb | grep -i "printer\|pos\|receipt\|star\|epson" | head -5 || echo "  (None found)"
    echo ""
    echo "USB Scales detected:"
    lsusb | grep -i "scale\|balance\|toledo\|mettler" | head -5 || echo "  (None found)"
    echo ""
    echo "All USB devices:"
    lsusb | head -10
    echo ""
}

# Helper function to detect serial ports
detect_serial_ports() {
    echo -e "${BLUE}Detecting serial ports...${NC}"
    echo ""
    local ports=$(ls /dev/ttyUSB* /dev/ttyACM* 2>/dev/null || true)
    if [ -z "$ports" ]; then
        echo "  (No serial ports found)"
    else
        for port in $ports; do
            echo "  Found: $port"
        done
    fi
    echo ""
}

# Interactive configuration
echo "Current configuration:"
echo "  Odoo URL:    $ODOO_URL"
echo "  Station ID:  $STATION_ID"
echo "  Printer:     $PRINTER_TYPE ($PRINTER_VENDOR_ID:$PRINTER_PRODUCT_ID)"
echo "  Scale:       $([ "$ENABLE_SCALE" == "true" ] && echo "Enabled" || echo "Disabled")"
echo ""

# Ask if user wants to change settings
read -p "Would you like to customize these settings? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo ""

    # Odoo URL
    read -p "Enter Odoo server URL (default: $ODOO_URL): " custom_url
    if [[ -n "$custom_url" ]]; then
        ODOO_URL="$custom_url"
    fi

    # Station ID
    read -p "Enter Station ID (default: $STATION_ID): " custom_id
    if [[ -n "$custom_id" ]]; then
        STATION_ID="$custom_id"
    fi

    echo ""
    echo "=== Printer Configuration ==="

    # Show available USB devices
    detect_usb_devices

    echo "Current printer: $PRINTER_TYPE ($PRINTER_VENDOR_ID:$PRINTER_PRODUCT_ID)"
    read -p "Change printer settings? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "Example USB IDs from 'lsusb' output:"
        echo "  Bus 001 Device 005: ID 0x1fc9:0x2014 Printer"
        echo "                       ^^^^^ ^^^^^ these are vendor:product IDs"
        echo ""

        read -p "Enter USB Vendor ID (e.g., 0x1fc9): " custom_vendor
        if [[ -n "$custom_vendor" ]]; then
            PRINTER_VENDOR_ID="$custom_vendor"
        fi

        read -p "Enter USB Product ID (e.g., 0x2014): " custom_product
        if [[ -n "$custom_product" ]]; then
            PRINTER_PRODUCT_ID="$custom_product"
        fi
    fi

    echo ""
    echo "=== Scale Configuration ==="
    echo ""
    read -p "Do you want to enable scale support? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        ENABLE_SCALE="true"
        SERVICE_TYPE="hardware"

        echo ""
        echo "Scale Type:"
        echo "  1) Serial (RS-232 via USB adapter)"
        echo "  2) USB HID (Direct USB scale)"
        read -p "Select scale type (1/2, default: 1): " scale_choice

        if [[ "$scale_choice" == "2" ]]; then
            SCALE_TYPE="usb_hid"

            echo ""
            echo "USB HID Scale Configuration:"
            detect_usb_devices

            echo "Enter scale USB IDs (from lsusb output above):"
            read -p "Vendor ID (e.g., 0x0eb8): " scale_vid
            if [[ -n "$scale_vid" ]]; then
                SCALE_VENDOR_ID="$scale_vid"
            fi

            read -p "Product ID (e.g., 0xf000): " scale_pid
            if [[ -n "$scale_pid" ]]; then
                SCALE_PRODUCT_ID="$scale_pid"
            fi
        else
            SCALE_TYPE="serial"

            echo ""
            echo "RS-232 Serial Scale Configuration:"
            detect_serial_ports

            read -p "Serial port (default: $SCALE_PORT): " scale_port
            if [[ -n "$scale_port" ]]; then
                SCALE_PORT="$scale_port"
            fi

            echo ""
            echo "Common baud rates: 9600, 19200, 38400, 115200"
            read -p "Baud rate (default: $SCALE_BAUDRATE): " scale_baud
            if [[ -n "$scale_baud" ]]; then
                SCALE_BAUDRATE="$scale_baud"
            fi

            echo ""
            echo "Scale Protocols:"
            echo "  1) ascii_generic - Most compatible (default)"
            echo "  2) toledo_8217 - Mettler Toledo 8217"
            echo "  3) toledo_generic - Generic Toledo"
            read -p "Select protocol (1/2/3, default: 1): " proto_choice

            case "$proto_choice" in
                2) SCALE_PROTOCOL="toledo_8217" ;;
                3) SCALE_PROTOCOL="toledo_generic" ;;
                *) SCALE_PROTOCOL="ascii_generic" ;;
            esac
        fi
    else
        ENABLE_SCALE="false"
        SERVICE_TYPE="print"
    fi
fi

echo ""
echo "=== Final Configuration ===="
echo "  Odoo URL:      $ODOO_URL"
echo "  Station ID:    $STATION_ID"
echo "  Service Type:  $([ "$SERVICE_TYPE" == "hardware" ] && echo "Hardware (Print + Scale)" || echo "Print Only")"
echo ""
echo "Printer:"
echo "  Type:          $PRINTER_TYPE"
echo "  USB IDs:       $PRINTER_VENDOR_ID:$PRINTER_PRODUCT_ID"
echo ""
if [[ "$ENABLE_SCALE" == "true" ]]; then
    echo "Scale:"
    echo "  Enabled:       Yes"
    echo "  Type:          $SCALE_TYPE"
    if [[ "$SCALE_TYPE" == "serial" ]]; then
        echo "  Port:          $SCALE_PORT"
        echo "  Baud Rate:     $SCALE_BAUDRATE"
        echo "  Protocol:      $SCALE_PROTOCOL"
    else
        echo "  USB IDs:       $SCALE_VENDOR_ID:$SCALE_PRODUCT_ID"
    fi
else
    echo "Scale:           Disabled"
fi
echo ""

read -p "Continue with installation? (y/n) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Installation cancelled"
    exit 0
fi

echo ""
echo -e "${YELLOW}Step 1/8: Installing system dependencies...${NC}"
apt-get update
apt-get install -y python3 python3-pip libusb-1.0-0-dev libudev-dev

# Install scale dependencies if needed
if [[ "$ENABLE_SCALE" == "true" ]]; then
    if [[ "$SCALE_TYPE" == "serial" ]]; then
        echo "  Installing serial support..."
        apt-get install -y python3-serial || true
    else
        echo "  Installing USB HID support..."
        apt-get install -y libhidapi-hidraw0 libhidapi-libusb0 || true
    fi
fi

echo ""
echo -e "${YELLOW}Step 2/8: Installing Python packages...${NC}"
pip3 install --break-system-packages python-escpos requests pyusb

# Install scale Python dependencies
if [[ "$ENABLE_SCALE" == "true" ]]; then
    echo "  Installing scale Python packages..."
    if [[ "$SCALE_TYPE" == "serial" ]]; then
        pip3 install --break-system-packages pyserial
    else
        pip3 install --break-system-packages hidapi
    fi
fi

echo ""
echo -e "${YELLOW}Step 3/8: Creating service user...${NC}"

if [[ "$SERVICE_TYPE" == "hardware" ]]; then
    USER_NAME="odoo-hardware"
else
    USER_NAME="odoo-print"
fi

if ! id "$USER_NAME" &>/dev/null; then
    useradd --system --no-create-home --shell /bin/false "$USER_NAME"
    echo "Created user: $USER_NAME"
else
    echo "User $USER_NAME already exists"
fi

# Add user to device access groups
usermod -aG dialout "$USER_NAME" 2>/dev/null || true
usermod -aG plugdev "$USER_NAME" 2>/dev/null || true
echo "Added $USER_NAME to dialout and plugdev groups"

echo ""
echo -e "${YELLOW}Step 4/8: Creating directories...${NC}"

if [[ "$SERVICE_TYPE" == "hardware" ]]; then
    CONFIG_DIR="/etc/odoo-hardware-service"
    DATA_DIR="/var/lib/odoo-hardware"
    LOG_DIR="/var/log/odoo-hardware"
else
    CONFIG_DIR="/etc/odoo-print-service"
    DATA_DIR="/var/lib/odoo-print-service"
    LOG_DIR="/var/log/odoo-print-service"
fi

mkdir -p "$CONFIG_DIR"
mkdir -p "$DATA_DIR"
mkdir -p "$LOG_DIR"
chown "$USER_NAME":"$USER_NAME" "$DATA_DIR"
chown "$USER_NAME":"$USER_NAME" "$LOG_DIR"

echo "Created directories:"
echo "  Config: $CONFIG_DIR"
echo "  Data:   $DATA_DIR"
echo "  Logs:   $LOG_DIR"

echo ""
echo -e "${YELLOW}Step 5/8: Installing service files...${NC}"

# Copy scale reader module if scale is enabled
if [[ "$ENABLE_SCALE" == "true" ]] && [[ -f "scale_reader.py" ]]; then
    echo "Copying scale reader module..."
    cp scale_reader.py /usr/local/bin/
    chmod 755 /usr/local/bin/scale_reader.py
    echo "  ✓ scale_reader.py installed"
fi

# Copy appropriate service script
if [[ "$SERVICE_TYPE" == "hardware" ]] && [[ -f "odoo_hardware_service.py" ]]; then
    echo "Installing hardware service (print + scale)..."
    cp odoo_hardware_service.py /usr/local/bin/
    chmod 755 /usr/local/bin/odoo_hardware_service.py
    SERVICE_EXEC="/usr/local/bin/odoo_hardware_service.py"
    echo "  ✓ odoo_hardware_service.py installed"
elif [[ -f "odoo_print_service.py" ]]; then
    echo "Installing print service..."
    cp odoo_print_service.py /usr/local/bin/
    chmod 755 /usr/local/bin/odoo_print_service.py
    SERVICE_EXEC="/usr/local/bin/odoo_print_service.py"
    echo "  ✓ odoo_print_service.py installed"
else
    echo -e "${RED}Error: Service file not found${NC}"
    exit 1
fi

echo ""
echo -e "${YELLOW}Step 6/8: Creating configuration file...${NC}"

# Build configuration JSON
if [[ "$ENABLE_SCALE" == "true" ]]; then
    # Hardware service config with scale
    if [[ "$SCALE_TYPE" == "serial" ]]; then
        SCALE_CONFIG=$(cat <<EOF
  "scale": {
    "enabled": true,
    "type": "serial",
    "port": "$SCALE_PORT",
    "baudrate": $SCALE_BAUDRATE,
    "protocol": "$SCALE_PROTOCOL",
    "timeout": 1.0,
    "read_interval": $SCALE_READ_INTERVAL,
    "webhook_on_change": true,
    "change_threshold": 0.01
  }
EOF
)
    else
        SCALE_CONFIG=$(cat <<EOF
  "scale": {
    "enabled": true,
    "type": "usb_hid",
    "vendor_id": "$SCALE_VENDOR_ID",
    "product_id": "$SCALE_PRODUCT_ID",
    "read_interval": $SCALE_READ_INTERVAL,
    "webhook_on_change": true,
    "change_threshold": 0.01
  }
EOF
)
    fi

    cat > "$CONFIG_DIR/config.json" <<EOF
{
  "odoo_url": "$ODOO_URL",
  "station_id": $STATION_ID,
  "poll_interval": $POLL_INTERVAL,
  "printer": {
    "type": "$PRINTER_TYPE",
    "vendor_id": "$PRINTER_VENDOR_ID",
    "product_id": "$PRINTER_PRODUCT_ID"
  },
$SCALE_CONFIG,
  "log_level": "INFO"
}
EOF
else
    # Print-only service config
    cat > "$CONFIG_DIR/config.json" <<EOF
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
EOF
fi

echo "Created configuration: $CONFIG_DIR/config.json"

echo ""
echo -e "${YELLOW}Step 7/8: Creating systemd service...${NC}"

# Create systemd service file
if [[ "$SERVICE_TYPE" == "hardware" ]]; then
    SERVICE_NAME="odoo-hardware-service"
    SERVICE_DESC="Odoo POS Hardware Service (Printer + Scale)"
    ENV_VAR="ODOO_HARDWARE_CONFIG"
else
    SERVICE_NAME="odoo-print-service"
    SERVICE_DESC="Odoo Print Service"
    ENV_VAR="ODOO_PRINT_CONFIG"
fi

cat > "/etc/systemd/system/$SERVICE_NAME.service" <<EOF
[Unit]
Description=$SERVICE_DESC
Documentation=https://github.com/your-repo/odoo-pos-hardware
After=network.target
Wants=network-online.target

[Service]
Type=simple
User=$USER_NAME
Group=$USER_NAME
ExecStart=/usr/bin/python3 $SERVICE_EXEC
Environment="$ENV_VAR=$CONFIG_DIR/config.json"
WorkingDirectory=$DATA_DIR
Restart=always
RestartSec=10
StartLimitInterval=200
StartLimitBurst=5
StandardOutput=journal
StandardError=journal
SyslogIdentifier=${SERVICE_NAME%-service}
NoNewPrivileges=true
PrivateTmp=true
LimitNOFILE=65536

[Install]
WantedBy=multi-user.target
EOF

echo "Created service: /etc/systemd/system/$SERVICE_NAME.service"

echo ""
echo -e "${YELLOW}Step 8/8: Configuring USB permissions and starting service...${NC}"

# Create udev rules for printer
cat > /etc/udev/rules.d/99-odoo-hardware.rules <<EOF
# USB Printers for Odoo POS
SUBSYSTEM=="usb", ATTR{idVendor}=="${PRINTER_VENDOR_ID#0x}", ATTR{idProduct}=="${PRINTER_PRODUCT_ID#0x}", MODE="0666", GROUP="$USER_NAME"
EOF

# Add scale udev rule if USB HID
if [[ "$ENABLE_SCALE" == "true" ]] && [[ "$SCALE_TYPE" == "usb_hid" ]]; then
    cat >> /etc/udev/rules.d/99-odoo-hardware.rules <<EOF
# USB Scales for Odoo POS
SUBSYSTEM=="usb", ATTR{idVendor}=="${SCALE_VENDOR_ID#0x}", ATTR{idProduct}=="${SCALE_PRODUCT_ID#0x}", MODE="0666", GROUP="$USER_NAME"
EOF
fi

udevadm control --reload-rules
udevadm trigger

# Start service
systemctl daemon-reload
systemctl enable "$SERVICE_NAME"
systemctl start "$SERVICE_NAME"

echo ""
echo -e "${GREEN}============================================${NC}"
echo -e "${GREEN}     Installation Complete!${NC}"
echo -e "${GREEN}============================================${NC}"
echo ""

# Show service status
echo "Service Status:"
systemctl status "$SERVICE_NAME" --no-pager || true

echo ""
echo -e "${GREEN}Configuration Summary:${NC}"
echo "  Service Type:  $([ "$SERVICE_TYPE" == "hardware" ] && echo "Hardware (Print + Scale)" || echo "Print Only")"
echo "  Config File:   $CONFIG_DIR/config.json"
echo "  Service Name:  $SERVICE_NAME"
echo "  User:          $USER_NAME"
echo ""

echo -e "${YELLOW}Useful Commands:${NC}"
echo "  sudo systemctl status $SERVICE_NAME          # Check status"
echo "  sudo systemctl restart $SERVICE_NAME         # Restart service"
echo "  sudo journalctl -u $SERVICE_NAME -f          # View logs"
echo "  sudo nano $CONFIG_DIR/config.json            # Edit config"
echo ""

if [[ "$ENABLE_SCALE" == "true" ]]; then
    echo -e "${YELLOW}Testing Scale Connection:${NC}"
    if [[ "$SCALE_TYPE" == "serial" ]]; then
        echo "  cat $SCALE_PORT        # View raw scale output"
        echo "  ls -la $SCALE_PORT     # Check permissions"
    else
        echo "  lsusb | grep -i scale  # Verify USB scale detected"
    fi
    echo ""
fi

echo -e "${YELLOW}Next Steps:${NC}"
echo "1. Verify hardware connections:"
if [[ "$ENABLE_SCALE" == "false" ]]; then
    echo "   - Printer: lsusb | grep -i printer"
else
    echo "   - Printer: lsusb | grep -i printer"
    echo "   - Scale:   $([ "$SCALE_TYPE" == "serial" ] && echo "cat $SCALE_PORT" || echo "lsusb | grep -i scale")"
fi
echo ""
echo "2. Test from Odoo UI:"
echo "   - Go to Point of Sale > Hardware > Stations"
echo "   - Open your station (ID: $STATION_ID)"
echo "   - Click 'Test Print' button"
if [[ "$ENABLE_SCALE" == "true" ]]; then
    echo "   - Check webhook logs for scale readings"
fi
echo ""
echo "3. Monitor service logs:"
echo "   sudo journalctl -u $SERVICE_NAME -f"
echo ""

if [[ "$ENABLE_SCALE" == "true" ]]; then
    echo -e "${BLUE}For detailed scale setup and troubleshooting, see:${NC}"
    echo "  docs/SCALE_SETUP.md"
    echo ""
fi

echo -e "${GREEN}Installation complete! Service is running.${NC}"
echo ""
