#!/bin/bash
# Deploy the fixed odoo_hardware_service.py to the system
# Run with: sudo bash deploy_fix.sh

if [[ $EUID -ne 0 ]]; then
   echo "This script must be run as root (use sudo)"
   exit 1
fi

echo "=== Deploying Fixed Service File ==="

# Copy fixed file
echo "Copying odoo_hardware_service.py to /usr/local/bin/..."
cp odoo_hardware_service.py /usr/local/bin/
chmod 755 /usr/local/bin/odoo_hardware_service.py
echo "✓ File deployed"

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
echo "=== Verification ==="
if systemctl is-active --quiet odoo-hardware-service; then
    echo "✓ Service is running successfully!"
else
    echo "✗ Service failed to start. Check logs above."
    exit 1
fi
