# Installation Guide - POS Hardware Integration

Complete installation and deployment guide for the `pos_hardware` Odoo module and PyWebDriver stations.

## Table of Contents

1. [System Requirements](#system-requirements)
2. [Installation Methods](#installation-methods)
   - [Docker Installation (Recommended for Testing)](#docker-installation-recommended-for-testing)
   - [Manual Installation](#manual-installation)
3. [Odoo Module Installation](#odoo-module-installation)
4. [Python Dependencies](#python-dependencies)
5. [PyWebDriver Station Setup](#pywebdriver-station-setup)
6. [Hardware Configuration](#hardware-configuration)
7. [Station Registration](#station-registration)
8. [Verification & Testing](#verification--testing)
9. [Troubleshooting](#troubleshooting)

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

## Installation Methods

You can install and deploy the `pos_hardware` module using either Docker (recommended for both testing and production) or manual installation.

### Docker Installation

Docker provides an isolated, reproducible environment for both production deployment and testing of the pos_hardware module.

#### A. Production Docker Deployment

For production deployments using Docker with persistent data, HTTPS, and proper configuration.

##### Prerequisites

```bash
# Docker Engine 20.10+ and Docker Compose v2
docker --version    # Should be 20.10+
docker compose version  # Should be v2.x

# If not installed, follow: https://docs.docker.com/engine/install/
```

##### Step 1: Create Production Dockerfile

Create `Dockerfile.production` in your project root:

```dockerfile
FROM odoo:18.0

USER root

# Install uv (fast Python package installer)
ADD --chmod=755 https://astral.sh/uv/install.sh /install.sh
RUN /install.sh && rm /install.sh

# Install python-escpos for ESC/POS receipt generation
RUN /root/.local/bin/uv pip install --python /usr/bin/python3 \
    --break-system-packages python-escpos>=3.0

# Switch back to odoo user
USER odoo

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=40s --retries=3 \
  CMD curl -f http://localhost:8069/web/health || exit 1
```

##### Step 2: Create Production Docker Compose File

Create `docker-compose.prod.yml`:

```yaml
services:
  postgres:
    image: postgres:15
    container_name: odoo_postgres
    restart: unless-stopped
    environment:
      POSTGRES_DB: postgres
      POSTGRES_USER: odoo
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-change_me_in_production}
    volumes:
      - postgres-data:/var/lib/postgresql/data
    networks:
      - odoo-network
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U odoo"]
      interval: 10s
      timeout: 5s
      retries: 5

  odoo:
    build:
      context: .
      dockerfile: Dockerfile.production
    container_name: odoo_app
    restart: unless-stopped
    depends_on:
      postgres:
        condition: service_healthy
    environment:
      HOST: postgres
      USER: odoo
      PASSWORD: ${POSTGRES_PASSWORD:-change_me_in_production}
      # Production settings
      LIMIT_MEMORY_HARD: 2684354560
      LIMIT_MEMORY_SOFT: 2147483648
      LIMIT_TIME_CPU: 60
      LIMIT_TIME_REAL: 120
      LIST_DB: "False"  # Disable database manager in production
      WORKERS: 4  # Adjust based on CPU cores (2 * cores + 1)
    volumes:
      # Mount pos_hardware module
      - ./addons/pos_hardware:/mnt/extra-addons/pos_hardware:ro
      # Persistent data
      - odoo-data:/var/lib/odoo
      # Optional: custom config
      - ./odoo.conf:/etc/odoo/odoo.conf:ro
    ports:
      - "8069:8069"  # HTTP (use nginx for HTTPS)
      - "8072:8072"  # Longpolling
    networks:
      - odoo-network

networks:
  odoo-network:
    driver: bridge

volumes:
  postgres-data:
  odoo-data:
```

##### Step 3: Create Environment File

Create `.env` for production secrets:

```bash
# Database Configuration
POSTGRES_PASSWORD=your_secure_password_here

# Odoo Configuration (optional)
ODOO_ADMIN_PASSWORD=your_admin_password_here
```

**Important:** Add `.env` to `.gitignore`!

##### Step 4: Deploy to Production

```bash
# Build custom Odoo image
docker compose -f docker-compose.prod.yml build

# Start services in background
docker compose -f docker-compose.prod.yml up -d

# Check logs
docker compose -f docker-compose.prod.yml logs -f odoo

# Wait for initialization (first run takes 1-2 minutes)
```

##### Step 5: Install pos_hardware Module

Via web interface:
1. Navigate to `http://your-server:8069`
2. Create/select database: `production`
3. Set admin password
4. Go to **Apps** → **Update Apps List**
5. Search "POS Hardware Integration"
6. Click **Install**

Or via command line:
```bash
# Install module via Odoo CLI
docker compose -f docker-compose.prod.yml exec odoo \
  odoo -d production -i pos_hardware --stop-after-init

# Restart Odoo
docker compose -f docker-compose.prod.yml restart odoo
```

##### Step 6: Configure HTTPS with Nginx (Recommended)

Add Nginx reverse proxy to `docker-compose.prod.yml`:

```yaml
  nginx:
    image: nginx:alpine
    container_name: odoo_nginx
    restart: unless-stopped
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./nginx/certs:/etc/nginx/certs:ro
    depends_on:
      - odoo
    networks:
      - odoo-network
```

Create `nginx/nginx.conf`:

```nginx
upstream odoo {
    server odoo:8069;
}

upstream odoochat {
    server odoo:8072;
}

# HTTP - redirect to HTTPS
server {
    listen 80;
    server_name pos.yourdomain.com;
    return 301 https://$server_name$request_uri;
}

# HTTPS
server {
    listen 443 ssl http2;
    server_name pos.yourdomain.com;

    ssl_certificate /etc/nginx/certs/fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/privkey.pem;

    # Security headers
    add_header Strict-Transport-Security "max-age=31536000" always;
    add_header X-Content-Type-Options nosniff;
    add_header X-Frame-Options "SAMEORIGIN";

    # Proxy settings
    proxy_read_timeout 720s;
    proxy_connect_timeout 720s;
    proxy_send_timeout 720s;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Real-IP $remote_addr;

    # Longpolling
    location /longpolling {
        proxy_pass http://odoochat;
    }

    # Normal requests
    location / {
        proxy_pass http://odoo;
        proxy_redirect off;
    }

    # Static files with caching
    location ~* /web/static/ {
        proxy_cache_valid 200 90m;
        proxy_buffering on;
        expires 864000;
        proxy_pass http://odoo;
    }
}
```

Get SSL certificates with Let's Encrypt:
```bash
# Install certbot
sudo apt-get install certbot

# Generate certificate
sudo certbot certonly --standalone -d pos.yourdomain.com

# Copy certificates
sudo cp /etc/letsencrypt/live/pos.yourdomain.com/fullchain.pem nginx/certs/
sudo cp /etc/letsencrypt/live/pos.yourdomain.com/privkey.pem nginx/certs/

# Restart nginx
docker compose -f docker-compose.prod.yml restart nginx
```

##### Step 7: Automated Backups

Create `backup.sh`:

```bash
#!/bin/bash
BACKUP_DIR="/backup/odoo"
DATE=$(date +%Y%m%d_%H%M%S)
mkdir -p "$BACKUP_DIR"

# Backup database
docker compose -f docker-compose.prod.yml exec -T postgres \
  pg_dump -U odoo postgres | gzip > "$BACKUP_DIR/db_${DATE}.sql.gz"

# Backup filestore
docker cp odoo_app:/var/lib/odoo "$BACKUP_DIR/filestore_${DATE}"
tar -czf "$BACKUP_DIR/filestore_${DATE}.tar.gz" \
  -C "$BACKUP_DIR" "filestore_${DATE}"
rm -rf "$BACKUP_DIR/filestore_${DATE}"

# Keep last 30 days
find "$BACKUP_DIR" -mtime +30 -delete
echo "Backup completed: $DATE"
```

Schedule with crontab:
```bash
chmod +x backup.sh
crontab -e
# Add: 0 2 * * * /path/to/backup.sh
```

##### Production Maintenance

**Update module:**
```bash
# Update code in ./addons/pos_hardware/
git pull  # or copy new files

# Update in Odoo
docker compose -f docker-compose.prod.yml exec odoo \
  odoo -d production -u pos_hardware --stop-after-init

# Restart
docker compose -f docker-compose.prod.yml restart odoo
```

**View logs:**
```bash
docker compose -f docker-compose.prod.yml logs -f odoo
```

**Scale workers:**
Edit `docker-compose.prod.yml`, change `WORKERS: 6`, then:
```bash
docker compose -f docker-compose.prod.yml up -d --force-recreate odoo
```

---

#### B. Docker for Testing and Development

For testing the module without affecting production.

##### Quick Start

**1. Build and Run Tests:**

```bash
# Navigate to project root
cd /path/to/odoo_box

# Run automated tests (builds image, starts containers, runs tests)
./test.sh
```

This will:
- Build a custom Odoo 18 Docker image with `python-escpos` installed
- Start PostgreSQL 15 database
- Create test database `test_pos_hardware`
- Install and test the pos_hardware module
- Run all 60 tests
- Clean up containers when done

**2. Manual Docker Setup:**

If you want more control over the Docker environment:

```bash
# Build the test image
docker build -f Dockerfile.test -t odoo-pos-hardware:test .

# Start services
docker compose -f docker-compose.test.yml up -d

# Wait for database to be ready
docker compose -f docker-compose.test.yml exec postgres pg_isready -U odoo

# Create test database
docker compose -f docker-compose.test.yml exec postgres createdb -U odoo test_pos_hardware

# Run tests
docker compose -f docker-compose.test.yml run --rm odoo \
  odoo --test-enable \
       --stop-after-init \
       --log-level=test \
       -i pos_hardware \
       -d test_pos_hardware

# Clean up
docker compose -f docker-compose.test.yml down -v
```

**3. Run Specific Tests:**

```bash
# Run only pos_hardware module tests (faster)
docker compose -f docker-compose.test.yml run --rm odoo \
  odoo --test-enable \
       --test-tags=pos_hardware \
       --stop-after-init \
       --log-level=test \
       -i pos_hardware \
       -d test_pos_hardware

# Run specific test class
docker compose -f docker-compose.test.yml run --rm odoo \
  odoo --test-enable \
       --test-tags=pos_hardware.test_models \
       --stop-after-init \
       --log-level=test \
       -i pos_hardware \
       -d test_pos_hardware
```

**4. Development Workflow:**

```bash
# Start services for development
docker compose -f docker-compose.test.yml up -d

# Access Odoo container shell
docker compose -f docker-compose.test.yml exec odoo bash

# Inside container, run Odoo interactively
odoo --dev=all -d test_pos_hardware -i pos_hardware

# Access Odoo at http://localhost:8070
# Database: postgres, User: admin, Password: admin

# Stop services
docker compose -f docker-compose.test.yml down

# Stop and remove volumes (clean slate)
docker compose -f docker-compose.test.yml down -v
```

#### Docker Files Overview

**Dockerfile.test** - Custom Odoo 18 image with dependencies:
```dockerfile
FROM odoo:18.0

# Install uv (fast Python package installer)
ADD --chmod=755 https://astral.sh/uv/install.sh /install.sh
RUN /install.sh && rm /install.sh

# Install python-escpos using uv
RUN /root/.local/bin/uv pip install --python /usr/bin/python3 \
    --break-system-packages python-escpos

USER odoo
```

**docker-compose.test.yml** - Service orchestration:
- PostgreSQL 15 database on port 5433
- Odoo 18 with pos_hardware module mounted
- Health checks for reliable startup
- Volume mounts for persistence

**test.sh** - Automated test runner:
- Colored output for readability
- Automatic database setup
- Clean environment for each run
- Exit codes for CI/CD integration

#### Advantages of Docker Installation

✅ **Isolated Environment** - No system-wide Python package conflicts
✅ **Reproducible** - Same environment on all machines
✅ **Fast Setup** - No manual dependency installation
✅ **Clean Testing** - Fresh database for each test run
✅ **CI/CD Ready** - Easy integration with GitHub Actions, GitLab CI
✅ **Odoo 18 Compatible** - All compatibility issues pre-fixed

#### Troubleshooting Docker Installation

**Issue: Permission denied on volume mounts**
```bash
# Make pos_hardware directory readable
chmod -R a+rX addons/pos_hardware/
```

**Issue: Port conflicts (8070 or 5433 already in use)**
```bash
# Check what's using the port
sudo lsof -i :8070
sudo lsof -i :5433

# Stop conflicting service or edit docker-compose.test.yml to use different ports
```

**Issue: Docker Compose v1 vs v2**
```bash
# This project requires Docker Compose v2
docker compose version  # Should show v2.x

# If you have v1, upgrade:
# https://docs.docker.com/compose/install/
```

**Issue: Image build fails**
```bash
# Clean Docker cache and rebuild
docker builder prune -a
docker build -f Dockerfile.test -t odoo-pos-hardware:test --no-cache .
```

See [TESTING.md](TESTING.md) for complete Docker testing guide.

---

### Manual Installation

For production deployments, manual installation gives you full control over the environment.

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

## POS Station Setup

This system uses a **custom polling service** instead of traditional PyWebDriver. The service polls Odoo's print queue API and prints directly to ESC/POS printers.

### Quick Start

For detailed step-by-step instructions, see **[STATION_SETUP.md](STATION_SETUP.md)**.

### Installation Overview

Each POS station needs:
1. Linux computer (Ubuntu 20.04+, Debian 11+)
2. Python 3 with `python-escpos` library
3. Odoo Print Service (systemd service that polls Odoo)
4. ESC/POS receipt printer (USB, Serial, or Network)

### One-Command Installation

Download and run the installation script on each station:

```bash
# Download installation script from your Odoo server
wget http://your-odoo-server/path/to/install_station.sh

# Run with auto-detection
sudo bash install_station.sh

# Or specify configuration
sudo bash install_station.sh \
  --odoo-url http://192.168.1.50:8069 \
  --station-id 2 \
  --vendor-id 0x04b8 \
  --product-id 0x0202
```

The script will:
- Install system dependencies (Python, libusb, etc.)
- Install python-escpos library
- Create odoo-print service user
- Install and configure systemd service
- Configure USB permissions
- Start the service automatically

### What Gets Installed

**Service:** `/usr/local/bin/odoo_print_service.py`
- Polls Odoo queue API every 5 seconds
- Prints directly to ESC/POS printer
- Sends completion webhooks back to Odoo

**Configuration:** `/etc/odoo-print-service/config.json`
```json
{
  "odoo_url": "http://192.168.1.50:8069",
  "station_id": 1,
  "poll_interval": 5,
  "printer": {
    "type": "usb",
    "vendor_id": "0x1fc9",
    "product_id": "0x2014"
  }
}
```

**Systemd Service:** `/etc/systemd/system/odoo-print-service.service`
- Auto-starts on boot
- Restarts automatically on failure
- Logs to journald

### Service Management

```bash
# Check status
sudo systemctl status odoo-print-service

# View logs
sudo journalctl -u odoo-print-service -f

# Restart after config changes
sudo systemctl restart odoo-print-service

# Stop service
sudo systemctl stop odoo-print-service
```

### Finding Printer USB IDs

```bash
# List USB devices
lsusb

# Example output:
# Bus 002 Device 005: ID 04b8:0202 Seiko Epson Corp. TM-T20
#                         ^^^^:^^^^
#                      Vendor  Product
```

Use these IDs in the installation command or config file.

### Multi-Station Deployment

Deploy to multiple stations using:

**Method 1: USB Drive**
- Copy script to USB
- Run on each station with station-specific parameters

**Method 2: SSH**
```bash
for station in station1 station2 station3; do
  scp install_station.sh $station:/tmp/
  ssh $station "sudo bash /tmp/install_station.sh --odoo-url http://192.168.1.50:8069 --station-id \$ID"
done
```

**Method 3: Ansible**
See [STATION_SETUP.md](STATION_SETUP.md) for complete Ansible playbook.

### Complete Documentation

For comprehensive setup instructions, troubleshooting, and advanced configuration, see:

**[STATION_SETUP.md](STATION_SETUP.md)** - Complete station setup guide including:
- Step-by-step installation
- Configuration examples (USB/Serial/Network printers)
- Troubleshooting guide
- Multi-station deployment strategies
- Advanced configuration options
- FAQ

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

### Step 1: Test Station Connectivity

1. In Odoo, go to **Hardware Stations**
2. Open your station
3. Click **Test Connectivity** button
4. Expected: Green notification "Connection Successful" (if PyWebDriver has `/status` endpoint)
5. Or: Yellow warning about 404 (if endpoint not implemented yet)

### Step 2: Test Printer (via API)

**Note:** There is no "Test Print" button in the UI yet. Test printing requires authentication.

**Using Odoo JSON-RPC (recommended):**

```bash
# Replace with your Odoo credentials and station_id
curl -X POST http://localhost:8069/pos/api/receipt/test \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "method": "call",
    "params": {
      "station_id": 1
    }
  }' \
  -u admin:admin
```

**Or use Python to test:**

```python
import requests

response = requests.post(
    'http://localhost:8069/pos/api/receipt/test',
    json={
        'jsonrpc': '2.0',
        'method': 'call',
        'params': {'station_id': 1}
    },
    auth=('admin', 'admin')
)
print(response.json())
```

Expected response:
```json
{
  "success": true,
  "job_id": "uuid-12345",
  "station_id": 1,
  "station_name": "Station A",
  "message": "Test receipt queued successfully"
}
```

Then PyWebDriver will poll the queue and print the test receipt.

### Step 3: Test Scale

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

### Step 4: Test Session Binding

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

### Step 5: Test Print Queue (FIFO)

Create multiple print jobs and verify FIFO order:

```bash
# Poll queue
curl http://192.168.1.50:8069/pos/api/queue/1?limit=10
```

Expected: Jobs in chronological order (oldest first)

### Step 6: Run Automated Tests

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

### Station Service Issues

For comprehensive station troubleshooting, see **[STATION_SETUP.md](STATION_SETUP.md)** which covers:
- Service won't start
- Print jobs not processing
- Printer prints garbage
- Connection issues
- USB permission problems

**Quick checks:**

```bash
# Check service status
sudo systemctl status odoo-print-service

# View logs
sudo journalctl -u odoo-print-service -n 50

# Test Odoo connectivity
curl http://your-odoo:8069/web/health

# Check printer connection
lsusb | grep -i printer

# View configuration
cat /etc/odoo-print-service/config.json
```

---

### Printer Connection Issues

#### Printer Not Detected by Linux

**Error:** Printer not found or permission denied

**Solution:**
```bash
# Check USB connection
lsusb | grep -i printer

# Check permissions
ls -la /dev/bus/usb/003/007  # Use your bus/device from lsusb

# Should show: crw-rw-rw- or crw-rw-r--

# If permissions wrong, check udev rules
sudo nano /etc/udev/rules.d/99-odoo-printer.rules

# Add (replace with your vendor/product ID):
SUBSYSTEM=="usb", ATTR{idVendor}=="1fc9", ATTR{idProduct}=="2014", MODE="0666", GROUP="odoo-print"

# Reload udev rules
sudo udevadm control --reload-rules
sudo udevadm trigger
```

---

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
# Check service is running
sudo systemctl status odoo-print-service

# Check service logs
sudo journalctl -u odoo-print-service -f

# Test connectivity from station to Odoo
curl http://192.168.1.50:8069/pos/api/station/1/config

# Verify firewall allows ports
sudo ufw status
sudo ufw allow 8069/tcp  # Odoo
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
# Check service is polling
sudo journalctl -u odoo-print-service -f | grep "Found"

# Check FIFO queue order
curl http://192.168.1.50:8069/pos/api/queue/1

# Verify printer is online
# In Odoo: Hardware Devices > Check printer status

# Check print job status in Odoo
# In Odoo: Point of Sale > Hardware > Print Jobs

# Manual test: Run service in foreground to see detailed output
sudo systemctl stop odoo-print-service
sudo /usr/bin/python3 /usr/local/bin/odoo_print_service.py
# Press Ctrl+C to stop, then restart service:
# sudo systemctl start odoo-print-service
```

---

### Quick Diagnostic Commands

**Check service status:**
```bash
# Is it running?
sudo systemctl status odoo-print-service

# Check logs
sudo journalctl -u odoo-print-service -n 50

# Follow logs in real-time
sudo journalctl -u odoo-print-service -f
```

**Check hardware detection:**
```bash
# USB devices
lsusb

# Serial ports
ls -la /dev/ttyUSB*

# Test printer with python-escpos
python3 << EOF
from escpos.printer import Usb
printer = Usb(0x1fc9, 0x2014)  # Replace with your IDs
printer.text("Test\n")
printer.cut()
print("Print sent!")
EOF
```

For more troubleshooting, see [STATION_SETUP.md](STATION_SETUP.md).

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
