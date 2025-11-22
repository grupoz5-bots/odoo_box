#!/bin/bash
# Live monitoring of BOTH hardware service and Odoo backend

echo "=== Live Scale Monitoring ==="
echo "Watching for weight readings in real-time..."
echo "Place something on the scale to see it update"
echo "Press Ctrl+C to stop"
echo ""

# Show last 5 lines from hardware service
echo "--- Last 5 hardware service logs ---"
journalctl -u odoo-hardware-service --no-pager -n 5 2>/dev/null || echo "Need sudo for journalctl"
echo ""

# Show last 5 lines from Odoo
echo "--- Last 5 Odoo weight logs ---"
docker logs odoo_app --tail 100 2>&1 | grep -i "weight" | tail -5
echo ""

echo "=== Starting live monitoring (Ctrl+C to stop) ==="
echo ""

# Monitor hardware service in real-time (no sudo needed if already have permission)
journalctl -u odoo-hardware-service -f -n 0 2>/dev/null &
PID1=$!

# Also monitor Odoo
docker logs odoo_app -f 2>&1 | grep --line-buffered -i "weight" &
PID2=$!

# Wait for Ctrl+C
trap "kill $PID1 $PID2 2>/dev/null; echo ''; echo 'Monitoring stopped'; exit" INT
wait
