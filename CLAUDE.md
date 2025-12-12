# CLAUDE.md

This file provides guidance to Claude Code when working with code in this repository.

## Project Overview

**Odoo 18 Multi-Station POS Hardware Integration** - A custom solution for managing receipt printers and weight scales across 2-5 POS stations. Each station runs a Python hardware service locally with independent hardware, communicating with a centralized Odoo 18 instance via REST APIs and webhooks.

**Current Status:** Phase 2 complete. Printing and scale reading functional. Bus notifications to POS UI under verification.

**Key Technologies:** Odoo 18, Custom Python Hardware Service, ESC/POS printers, Serial scales (RS-232), PostgreSQL, Docker

## Architecture

### System Design

**Hub-and-Spoke Model:**
- Single centralized Odoo 18 instance (Docker container `odoo_app`) managing configuration and state
- 2-5 distributed hardware stations (one per POS terminal)
- Each station runs `odoo_hardware_service.py` as a systemd service
- Each station has dedicated printer + scale hardware
- Communication: REST API (config/queue polling) + webhooks (weight/status events)

### Components

| Component | Location | Purpose |
|-----------|----------|---------|
| Odoo 18 + pos_hardware module | Docker container `odoo_app` | Central management, print queue, webhook receiver |
| odoo_hardware_service.py | `/usr/local/bin/` on station | Polls print queue, reads scale, sends webhooks |
| scale_reader.py | `/usr/local/bin/` on station | Serial/USB scale communication library |
| Config file | `/etc/odoo-hardware-service/config.json` | Station-specific configuration |

### Data Flow

```
[Scale Hardware]
    ↓
[scale_reader.py] reads serial port
    ↓
[odoo_hardware_service.py] detects weight change
    ↓
POST /pos/api/webhook/scale/<station_id>/weight?db=<database>
    ↓
[Odoo webhook controller] validates session binding
    ↓
[bus.bus._sendone()] sends notification to channel
    ↓
[POS JavaScript bus listener] receives weight_reading
    ↓
[UI notification] or [Ctrl+W to apply weight]
```

## Core Data Models

Located in `addons/pos_hardware/models/`:

| Model | File | Purpose |
|-------|------|---------|
| `pos.hardware.station` | hardware_station.py | Physical POS terminal, session binding |
| `pos.hardware.device` | hardware_device.py | Printer/scale device configuration |
| `pos.hardware.print_job` | print_job.py | FIFO print queue |
| `pos.hardware.webhook_log` | webhook_log.py | Audit trail, deduplication |
| `pos.session` (extended) | pos_session.py | Cross-station prevention |

## API Endpoints

**Base Path:** `/pos/api/` - **All endpoints require `?db=<database>` parameter.**

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/pos/api/queue/<station_id>?db=<db>` | GET | Poll pending print jobs |
| `/pos/api/webhook/scale/<station_id>/weight?db=<db>` | POST | Weight reading webhook |
| `/pos/api/webhook/device/<station_id>/status?db=<db>` | POST | Device status update |
| `/pos/api/webhook/print-job/<station_id>/result?db=<db>` | POST | Print completion |

## File Structure

```
odoo_box/
├── src/                              # Hardware service source files
│   ├── odoo_hardware_service.py      # Main service (→ /usr/local/bin/)
│   └── scale_reader.py               # Scale library (→ /usr/local/bin/)
├── addons/pos_hardware/              # Odoo module
│   ├── __manifest__.py               # Version 18.0.1.0.5
│   ├── models/
│   │   ├── hardware_station.py       # Station with session binding
│   │   ├── hardware_device.py        # Printer/scale devices
│   │   ├── webhook_log.py            # Audit trail with deduplication
│   │   ├── print_job.py              # FIFO queue
│   │   └── pos_session.py            # Session binding extension
│   ├── controllers/
│   │   ├── api.py                    # REST endpoints
│   │   ├── webhook.py                # Webhook receivers
│   │   └── receipt.py                # Receipt generation
│   ├── drivers/
│   │   └── escpos_generator.py       # Raw ESC/POS byte generator
│   ├── static/src/
│   │   ├── js/pos_hardware_client.js # POS UI bus listener
│   │   ├── css/pos_hardware.css
│   │   └── xml/pos_hardware.xml
│   ├── views/
│   ├── security/
│   └── tests/
├── config/
│   └── config.example.json           # Example station config
├── systemd/
│   └── odoo-hardware-service.service # Systemd unit file
├── scripts/                          # Installation & utility scripts
│   ├── install_station_enhanced.sh   # Linux/WSL2 installer with scale support
│   ├── install_station.ps1           # Windows installer (PowerShell)
│   └── test_scale.py                 # Scale testing utility
├── docker-compose.yml
├── PLANNING.md
├── TASK.md
└── CLAUDE.md
```

## Hardware Service Configuration

**Location:** `/etc/odoo-hardware-service/config.json`

```json
{
  "odoo_url": "http://<odoo-server>:8069",
  "database": "<database_name>",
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
    "port": "/dev/ttyUSB1",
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

**Key Settings:**
- `webhook_on_change: true` - Only send webhook when weight changes by `change_threshold` kg
- `webhook_on_change: false` - Send continuous webhooks every `read_interval` seconds
- `log_level: DEBUG` - Show detailed scale readings in journalctl

---

## Deployment Guide

### Prerequisites

**Linux/WSL2:**
- Ubuntu 20.04+ or Debian 11+
- Docker and Docker Compose
- Python 3.10+
- USB ESC/POS printer
- Serial scale on `/dev/ttyUSB*`

**Windows:**
- Windows 10/11
- Python 3.10+ (with pip)
- USB ESC/POS printer
- Serial scale on COM ports
- Administrator privileges

### Step 1: Deploy Odoo Server

```bash
# Start containers
cd odoo_box
docker-compose up -d

# Wait for startup
sleep 30

# Install module
docker exec odoo_app odoo -d <database> -i pos_hardware --stop-after-init

# Restart Odoo
docker restart odoo_app
```

### Step 2: Create Station in Odoo

1. Login to Odoo web interface
2. Go to **Point of Sale > Configuration > Hardware Stations**
3. Create station:
   - Name: `Caja1`
   - Note the ID (usually 1)

### Step 3: Prepare Station Machine

**For Linux/WSL2 - Automated Installation:**
```bash
# Run the enhanced installation script with interactive prompts
cd odoo_box/scripts
sudo bash install_station_enhanced.sh

# Or with parameters:
sudo bash install_station_enhanced.sh \
  --odoo-url http://192.168.1.50:8069 \
  --station-id 2 \
  --enable-scale \
  --scale-type serial \
  --scale-port /dev/ttyUSB1
```

**For Windows - Automated Installation:**
```powershell
# IMPORTANT: Enable script execution first (choose one):
# Option 1 (Bypass for this session):
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# Option 2 (One-time bypass):
powershell.exe -ExecutionPolicy Bypass -File .\install_station.ps1

# Then run the installer:
# Open PowerShell as Administrator
cd odoo_box\scripts
.\install_station.ps1

# Or with parameters:
.\install_station.ps1 `
  -OdooUrl "http://192.168.1.50:8069" `
  -StationId 2 `
  -EnableScale `
  -ScaleType serial `
  -ScalePort COM3
```

**Note:** If you get "script execution is disabled" error, see [scripts/README.md](scripts/README.md) for detailed solutions.

**For Linux - Manual Installation:**
```bash
# Create service user
sudo useradd -r -s /bin/false -G dialout,plugdev odoo-hardware

# Set device permissions
sudo chmod 666 /dev/ttyUSB*

# Install dependencies
pip3 install pyserial python-escpos requests

# Create directories
sudo mkdir -p /etc/odoo-hardware-service /var/lib/odoo-hardware
sudo chown odoo-hardware:odoo-hardware /etc/odoo-hardware-service /var/lib/odoo-hardware
```

### Step 4: Install Hardware Service

```bash
# Copy files
sudo cp src/odoo_hardware_service.py /usr/local/bin/
sudo cp src/scale_reader.py /usr/local/bin/
sudo chmod +x /usr/local/bin/odoo_hardware_service.py /usr/local/bin/scale_reader.py

# Create config (edit values!)
sudo tee /etc/odoo-hardware-service/config.json << 'EOF'
{
  "odoo_url": "http://localhost:8069",
  "database": "YOUR_DATABASE",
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
    "port": "/dev/ttyUSB1",
    "baudrate": 9600,
    "protocol": "ascii_generic",
    "timeout": 1.0,
    "read_interval": 0.5,
    "webhook_on_change": true,
    "change_threshold": 0.01
  },
  "log_level": "INFO"
}
EOF
```

### Step 5: Install Systemd Service

```bash
# Create service file
sudo tee /etc/systemd/system/odoo-hardware-service.service << 'EOF'
[Unit]
Description=Odoo POS Hardware Service
After=network.target

[Service]
Type=simple
User=odoo-hardware
Group=odoo-hardware
ExecStart=/usr/bin/python3 /usr/local/bin/odoo_hardware_service.py
Environment="ODOO_HARDWARE_CONFIG=/etc/odoo-hardware-service/config.json"
WorkingDirectory=/var/lib/odoo-hardware
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal
SyslogIdentifier=odoo-hardware

[Install]
WantedBy=multi-user.target
EOF

# Enable and start
sudo systemctl daemon-reload
sudo systemctl enable odoo-hardware-service
sudo systemctl start odoo-hardware-service
```

### Step 6: Bind Session to Station

```bash
# Find open session ID
docker exec odoo_postgres psql -U odoo -d <database> -c \
  "SELECT id, name FROM pos_session WHERE state = 'opened';"

# Bind station to session
docker exec odoo_postgres psql -U odoo -d <database> -c \
  "UPDATE pos_hardware_station SET session_binding_id = <session_id> WHERE id = 1;"
```

### Step 7: Verify Installation

```bash
# Check service status
sudo systemctl status odoo-hardware-service

# Watch service logs (should show scale readings with DEBUG level)
sudo journalctl -u odoo-hardware-service -f

# Check Odoo receives webhooks
docker logs odoo_app -f | grep -i "weight reading"

# In POS browser console, look for:
# [POS Hardware] Weight reading notification received
```

---

## Common Commands

### Module Management
```bash
# Update module
docker exec odoo_app odoo -d <database> -u pos_hardware --stop-after-init
docker restart odoo_app
```

### Hardware Service
```bash
# Logs
sudo journalctl -u odoo-hardware-service -f

# Restart
sudo systemctl restart odoo-hardware-service

# Reinstall after code changes
sudo cp src/odoo_hardware_service.py /usr/local/bin/
sudo cp src/scale_reader.py /usr/local/bin/
sudo systemctl restart odoo-hardware-service
```

### Database
```bash
# Check sessions
docker exec odoo_postgres psql -U odoo -d <database> -c \
  "SELECT id, name, state FROM pos_session WHERE state = 'opened';"

# Check station binding
docker exec odoo_postgres psql -U odoo -d <database> -c \
  "SELECT id, name, session_binding_id FROM pos_hardware_station;"

# Update binding
docker exec odoo_postgres psql -U odoo -d <database> -c \
  "UPDATE pos_hardware_station SET session_binding_id = <id> WHERE id = 1;"
```

### Testing
```bash
# Test scale hardware
python3 scripts/test_scale.py
# Or run directly with src module
python3 -c "from src.scale_reader import create_scale_reader; print(create_scale_reader({'type':'serial','port':'/dev/ttyUSB1','baudrate':9600,'protocol':'ascii_generic'}).read())"

# Test webhook manually
curl -X POST "http://localhost:8069/pos/api/webhook/scale/1/weight?db=<database>" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"call","params":{"weight":1.5,"unit":"kg","stable":true,"webhook_uuid":"test-'$(date +%s)'"}}'
```

---

## Troubleshooting

### Scale readings not appearing in service logs

1. Set `log_level` to `DEBUG` in config.json
2. Restart service: `sudo systemctl restart odoo-hardware-service`
3. Watch logs: `sudo journalctl -u odoo-hardware-service -f`

### Webhooks not reaching Odoo

1. Check service is running: `sudo systemctl status odoo-hardware-service`
2. Check Odoo logs: `docker logs odoo_app -f | grep -i weight`
3. Verify database name in config matches Odoo database

### POS UI not receiving weight

1. Check session binding is correct (session ID must match open POS session)
2. Check browser console for `[POS Hardware]` messages
3. Verify bus channel subscription: `pos.session.<session_id>`

### Printer not working

1. Check USB device: `lsusb`
2. Verify vendor/product IDs in config
3. Check permissions: `ls -la /dev/usb/lp*`

---

## Technical Notes

- All API URLs require `?db=<database>` for multi-database support
- Webhook controller uses `type='http'` (not `type='json'`) for db parameter access
- Hardware service sends `stable` field; Odoo maps to `stability` for POS UI
- POS JavaScript subscribes to `weight_reading` notification type
- Session binding is required for weight webhooks to be processed

## Security

- No API authentication (local network trust only)
- CSRF disabled on webhook endpoints
- Session binding enforced server-side
