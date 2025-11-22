#!/bin/bash
# Quick script to monitor scale data flow

echo "=== Monitoring Scale Data Flow ==="
echo ""
echo "Checking hardware service logs (last 5 weight readings)..."
sudo journalctl -u odoo-hardware-service --no-pager -n 100 | grep -i "weight" | tail -5
echo ""
echo "Checking Odoo backend logs (last 5 weight webhooks)..."
docker logs odoo_app --tail 100 2>&1 | grep -i "weight" | tail -5
echo ""
echo "=== Live Monitoring ==="
echo "Press Ctrl+C to stop"
echo ""

# Monitor both logs simultaneously
sudo journalctl -u odoo-hardware-service -f | grep --line-buffered -i "weight" &
PID1=$!

docker logs odoo_app -f 2>&1 | grep --line-buffered -i "weight" &
PID2=$!

# Wait for Ctrl+C
trap "kill $PID1 $PID2 2>/dev/null; exit" INT
wait
