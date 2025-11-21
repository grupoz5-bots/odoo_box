# Multi-Database Setup for Odoo Print Service

## Overview

The Odoo Print Service now works with **multiple databases** by establishing a session with a specific database before polling for print jobs.

## How It Works

1. **Session Establishment**: The service creates a persistent HTTP session and accesses `/web?db=<database_name>` to establish database context
2. **Database-Aware Polling**: All subsequent API calls (queue polling, webhooks) use this session with the correct database context
3. **Works Without Authentication**: No user login required - uses public API endpoints with session cookies

## Configuration

### For Single Station (Single Database)

Use the default configuration or create `/etc/odoo-print-service/config.json`:

```json
{
    "odoo_url": "http://localhost:8069",
    "database": "pos_test",
    "station_id": 1,
    "poll_interval": 2,
    "printer": {
        "type": "usb",
        "vendor_id": "0x1fc9",
        "product_id": "0x2014"
    },
    "log_level": "INFO"
}
```

### For Multiple Databases (Multiple Stations)

Run separate service instances, each with their own config:

#### Station 1 on `pos_test` database:
```bash
sudo ODOO_PRINT_CONFIG=/etc/odoo-print-service/station1.json odoo_print_service.py
```

**`/etc/odoo-print-service/station1.json`:**
```json
{
    "odoo_url": "http://localhost:8069",
    "database": "pos_test",
    "station_id": 1,
    "poll_interval": 2,
    "printer": {
        "type": "usb",
        "vendor_id": "0x1fc9",
        "product_id": "0x2014"
    }
}
```

#### Station 2 on `pos_test2` database:
```bash
sudo ODOO_PRINT_CONFIG=/etc/odoo-print-service/station2.json odoo_print_service.py
```

**`/etc/odoo-print-service/station2.json`:**
```json
{
    "odoo_url": "http://localhost:8069",
    "database": "pos_test2",
    "station_id": 2,
    "poll_interval": 2,
    "printer": {
        "type": "usb",
        "vendor_id": "0x04b8",
        "product_id": "0x0202"
    }
}
```

## Systemd Service Setup

Create multiple systemd services for multiple stations:

### `/etc/systemd/system/odoo-print-station1.service`
```ini
[Unit]
Description=Odoo Print Service - Station 1 (pos_test)
After=network.target

[Service]
Type=simple
User=root
Environment="ODOO_PRINT_CONFIG=/etc/odoo-print-service/station1.json"
ExecStart=/usr/local/bin/odoo_print_service.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### `/etc/systemd/system/odoo-print-station2.service`
```ini
[Unit]
Description=Odoo Print Service - Station 2 (pos_test2)
After=network.target

[Service]
Type=simple
User=root
Environment="ODOO_PRINT_CONFIG=/etc/odoo-print-service/station2.json"
ExecStart=/usr/local/bin/odoo_print_service.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### Enable and start services:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now odoo-print-station1
sudo systemctl enable --now odoo-print-station2

# Check status
sudo systemctl status odoo-print-station1
sudo systemctl status odoo-print-station2

# View logs
journalctl -u odoo-print-station1 -f
journalctl -u odoo-print-station2 -f
```

## Testing

Test each database configuration:

```bash
# Test pos_test database
ODOO_PRINT_CONFIG=config.pos_test.json python3 odoo_print_service.py

# Test pos_test2 database
ODOO_PRINT_CONFIG=config.pos_test2.json python3 odoo_print_service.py
```

You should see:
```
============================================================
Odoo Print Service Starting
============================================================
Odoo URL: http://localhost:8069
Station ID: 1
Poll Interval: 2s
...
Establishing session with database: pos_test
Session established successfully
```

## API Endpoints

All endpoints work with session cookies established by the service:

- **Config**: `GET /pos/api/station/<station_id>/config`
- **Queue Polling**: `GET /pos/api/queue/<station_id>?limit=10`
- **Health Check**: `GET /pos/api/station/<station_id>/status`
- **Print Completion**: `POST /pos/api/webhook/print-job/<station_id>/result`

## Benefits

✅ **Works with unlimited databases** - Each service instance specifies its database
✅ **No authentication required** - Uses public endpoints with session cookies
✅ **Station isolation** - Each station connects to its own database
✅ **Simple configuration** - Just specify `"database": "your_db"` in config
✅ **Backward compatible** - Existing single-database setups work unchanged

## Troubleshooting

### Service can't connect to Odoo
Check that Odoo is running and accessible:
```bash
curl "http://localhost:8069/web/health"
```

### Wrong database
Check the service logs:
```bash
journalctl -u odoo-print-station1 | grep "Establishing session"
```

Should show: `Establishing session with database: pos_test`

### Station not found
Verify the station exists in the specified database:
```bash
docker exec odoo_postgres psql -U odoo -d pos_test -c "SELECT id, name FROM pos_hardware_station;"
```

### Module not installed
Check if `pos_hardware` is installed in the database:
```bash
docker exec odoo_postgres psql -U odoo -d pos_test -c "SELECT name, state FROM ir_module_module WHERE name='pos_hardware';"
```

Should show `state = 'installed'`.
