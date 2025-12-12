#!/bin/bash
# Allow Docker service to start without password prompt
# Run this script ONCE inside WSL2

echo "Configuring passwordless Docker service startup..."

# Get current username
USERNAME=$(whoami)

# Create sudoers file for Docker
SUDOERS_FILE="/etc/sudoers.d/docker-service"

# Create the sudoers entry
echo "$USERNAME ALL=(ALL) NOPASSWD: /usr/sbin/service docker start" | sudo tee $SUDOERS_FILE > /dev/null
echo "$USERNAME ALL=(ALL) NOPASSWD: /usr/sbin/service docker stop" | sudo tee -a $SUDOERS_FILE > /dev/null
echo "$USERNAME ALL=(ALL) NOPASSWD: /usr/sbin/service docker restart" | sudo tee -a $SUDOERS_FILE > /dev/null
echo "$USERNAME ALL=(ALL) NOPASSWD: /usr/sbin/service docker status" | sudo tee -a $SUDOERS_FILE > /dev/null

# Set proper permissions
sudo chmod 0440 $SUDOERS_FILE

# Verify the configuration
if sudo visudo -cf $SUDOERS_FILE; then
    echo "✓ Sudoers configuration created successfully!"
    echo "✓ Docker service can now start without password"
else
    echo "✗ ERROR: Sudoers configuration has syntax errors"
    sudo rm -f $SUDOERS_FILE
    exit 1
fi

# Test Docker service
echo ""
echo "Testing Docker service..."
sudo service docker start

if sudo service docker status | grep -q "running"; then
    echo "✓ Docker service is running"
else
    echo "⚠ Docker service may not be running properly"
fi

echo ""
echo "Setup complete! You can now run the Windows startup script."
