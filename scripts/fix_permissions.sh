#!/bin/bash
# Fix script for odoo-hardware-service permission issues
# Run with: sudo bash fix_permissions.sh

if [[ $EUID -ne 0 ]]; then
   echo "This script must be run as root (use sudo)"
   exit 1
fi

echo "=== Fixing File Permissions ==="

echo "Setting permissions on service files..."
chmod 755 /usr/local/bin/odoo_hardware_service.py
chmod 755 /usr/local/bin/scale_reader.py
echo "✓ Service file permissions set to 755"

echo ""
echo "Setting permissions on config file..."
chmod 644 /etc/odoo-hardware-service/config.json
echo "✓ Config file permissions set to 644"

echo ""
echo "Verifying permissions..."
ls -l /usr/local/bin/odoo_hardware_service.py
ls -l /usr/local/bin/scale_reader.py
ls -l /etc/odoo-hardware-service/config.json

echo ""
echo "=== Restarting Service ==="
systemctl restart odoo-hardware-service

echo ""
echo "Waiting 3 seconds for service to start..."
sleep 3

echo ""
echo "=== Service Status ==="
systemctl status odoo-hardware-service --no-pager

echo ""
echo "=== Recent Logs ==="
journalctl -u odoo-hardware-service -n 20 --no-pager

echo ""
echo "If you still see permission denied errors, run the diagnostic script:"
echo "  bash diagnose_permissions.sh"
