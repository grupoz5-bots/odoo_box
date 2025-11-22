#!/bin/bash
# Diagnostic script for odoo-hardware-service permission issues

echo "=== File Permissions Check ==="
echo "Main service file:"
ls -l /usr/local/bin/odoo_hardware_service.py
echo ""
echo "Scale reader file:"
ls -l /usr/local/bin/scale_reader.py
echo ""
echo "Config file:"
ls -l /etc/odoo-hardware-service/config.json
echo ""

echo "=== Parent Directory Permissions ==="
ls -ld /usr/local/bin
echo ""

echo "=== User Information ==="
echo "odoo-hardware user info:"
id odoo-hardware
echo ""

echo "=== Testing File Access as odoo-hardware User ==="
echo "Testing read access to service file:"
sudo -u odoo-hardware test -r /usr/local/bin/odoo_hardware_service.py && echo "✓ Can read service file" || echo "✗ Cannot read service file"

echo "Testing execute access to service file:"
sudo -u odoo-hardware test -x /usr/local/bin/odoo_hardware_service.py && echo "✓ Can execute service file" || echo "✗ Cannot execute service file"

echo "Testing read access to scale reader:"
sudo -u odoo-hardware test -r /usr/local/bin/scale_reader.py && echo "✓ Can read scale reader" || echo "✗ Cannot read scale reader"

echo "Testing read access to config:"
sudo -u odoo-hardware test -r /etc/odoo-hardware-service/config.json && echo "✓ Can read config" || echo "✗ Cannot read config"
echo ""

echo "=== Testing Python Execution ==="
echo "Testing Python as odoo-hardware user:"
sudo -u odoo-hardware /usr/bin/python3 --version

echo ""
echo "Testing script execution as odoo-hardware user:"
sudo -u odoo-hardware /usr/bin/python3 /usr/local/bin/odoo_hardware_service.py --help 2>&1 | head -5

echo ""
echo "=== SystemD Service Configuration ==="
echo "Service User and Group:"
systemctl show odoo-hardware-service -p User -p Group

echo ""
echo "Service Exec line:"
systemctl cat odoo-hardware-service | grep ExecStart

echo ""
echo "=== Extended Attributes Check ==="
echo "Checking for ACLs:"
getfacl /usr/local/bin/odoo_hardware_service.py 2>/dev/null || echo "No ACLs"

echo ""
echo "Checking for extended attributes:"
lsattr /usr/local/bin/odoo_hardware_service.py 2>/dev/null || echo "No extended attributes"

echo ""
echo "=== Recent Service Logs ==="
echo "Last 10 log entries:"
sudo journalctl -u odoo-hardware-service -n 10 --no-pager

echo ""
echo "AppArmor status:"
aa-status 2>/dev/null | head -5 || echo "AppArmor not active or installed"
