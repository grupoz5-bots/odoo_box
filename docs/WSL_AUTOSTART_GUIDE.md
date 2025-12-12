# WSL2 Automatic Startup Guide for Odoo

This guide explains how to configure Windows to automatically start WSL2, Docker, and Odoo when Windows boots, all running silently in the background.

## What Gets Started Automatically

1. **WSL2** - Starts silently (no window)
2. **Docker service** - Starts inside WSL2
3. **Odoo containers** - Starts via docker-compose
4. **Port forwarding** - Makes Odoo accessible from network (192.168.1.x)

## Prerequisites

- Windows 10/11 with WSL2 installed
- Docker Desktop **NOT** required (we use Docker inside WSL2)
- Administrator access on Windows
- Odoo already set up in WSL2

## Setup Instructions

### Step 1: Configure Passwordless Docker Startup (WSL2)

Open WSL2 terminal and run:

```bash
cd /home/gor/Documents/devs/odoo_box/scripts
chmod +x setup_docker_nopasswd.sh
./setup_docker_nopasswd.sh
```

This allows Docker to start without password prompts.

### Step 2: Configure Auto-Start Docker Compose (WSL2)

Edit your `.bashrc` or create a startup script:

```bash
# Option A: Add to .bashrc (simple)
echo '
# Auto-start Odoo Docker containers
if [ "$(docker ps -q -f name=odoo_app)" = "" ]; then
    cd /home/gor/Documents/devs/odoo_box
    docker-compose -f docker-compose.prod.yml up -d
fi
' >> ~/.bashrc

# Option B: Create dedicated startup script (recommended)
cat > ~/start-odoo.sh << 'EOF'
#!/bin/bash
cd /home/gor/Documents/devs/odoo_box
docker-compose -f docker-compose.prod.yml up -d
EOF

chmod +x ~/start-odoo.sh
```

### Step 3: Update Windows Startup Script

Edit `start_wsl_docker.ps1` to include docker-compose startup:

```powershell
# Add after Docker service starts
wsl --distribution Ubuntu --exec bash -c "cd /home/gor/Documents/devs/odoo_box && docker-compose -f docker-compose.prod.yml up -d"
```

### Step 4: Set Up Windows Scheduled Task

Open **PowerShell as Administrator**:

```powershell
cd C:\path\to\odoo_box\scripts
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\setup_wsl_autostart.ps1
```

This creates a Windows scheduled task that runs at startup.

### Step 5: Test the Setup

**Option A: Test manually**

```powershell
.\start_wsl_docker.ps1
```

**Option B: Restart Windows**

Reboot your PC and verify:

1. No visible windows pop up (silent mode ✓)
2. WSL2 is running: `wsl --list --running`
3. Docker is running: `wsl docker ps`
4. Odoo is accessible: Open browser to `http://localhost:8069`
5. Network access works: From another PC, visit `http://192.168.1.2:8069`

## Verification Commands

### Windows (PowerShell)

```powershell
# Check if WSL is running
wsl --list --running

# Check if Docker is running inside WSL
wsl docker ps

# Check port forwarding
netsh interface portproxy show all

# Check firewall rules
Get-NetFirewallRule -DisplayName "WSL2 Odoo*" | Format-Table DisplayName,Enabled

# View scheduled task
Get-ScheduledTask -TaskName "WSL2 Odoo Startup" | Format-List
```

### WSL2 (Linux)

```bash
# Check Docker service
sudo service docker status

# Check Odoo containers
docker ps

# Check if Odoo is responding
curl http://localhost:8069/web/database/selector
```

## Troubleshooting

### Problem: WSL doesn't start at boot

**Solution**: Check scheduled task is enabled:

```powershell
Get-ScheduledTask -TaskName "WSL2 Odoo Startup" | Select Status
# Should show "Ready"

# If not, enable it:
Enable-ScheduledTask -TaskName "WSL2 Odoo Startup"
```

### Problem: Docker asks for password

**Solution**: Re-run the passwordless setup:

```bash
cd /home/gor/Documents/devs/odoo_box/scripts
./setup_docker_nopasswd.sh
```

### Problem: Odoo containers don't start

**Solution**: Check logs:

```bash
cd /home/gor/Documents/devs/odoo_box
docker-compose -f docker-compose.prod.yml logs
```

### Problem: Port forwarding doesn't work

**Solution**: Run the script manually to see errors:

```powershell
.\start_wsl_docker.ps1
```

Check if ports are actually forwarded:

```powershell
netsh interface portproxy show all
```

### Problem: Can't access from other PCs

**Solution**: Check Windows Firewall:

```powershell
# Check rules exist
Get-NetFirewallRule -DisplayName "WSL2 Odoo*"

# Manually add if missing
New-NetFirewallRule -DisplayName "WSL2 Odoo HTTP" -Direction Inbound -LocalPort 8069 -Protocol TCP -Action Allow
New-NetFirewallRule -DisplayName "WSL2 Odoo Longpolling" -Direction Inbound -LocalPort 8072 -Protocol TCP -Action Allow
```

## Advanced: Delayed Startup

If you want to delay the startup (e.g., wait for network):

```powershell
# Edit the scheduled task
$task = Get-ScheduledTask -TaskName "WSL2 Odoo Startup"
$task.Triggers[0].Delay = "PT2M"  # 2 minute delay
$task | Set-ScheduledTask
```

## Advanced: Startup Log

To troubleshoot startup issues, enable logging:

Edit `start_wsl_docker.ps1` and add at the top:

```powershell
Start-Transcript -Path "C:\odoo_startup.log" -Append
# ... rest of script ...
Stop-Transcript
```

## Disable Auto-Start

If you need to disable auto-start:

```powershell
# Disable scheduled task
Disable-ScheduledTask -TaskName "WSL2 Odoo Startup"

# Or remove it completely
Unregister-ScheduledTask -TaskName "WSL2 Odoo Startup" -Confirm:$false
```

## Summary

After setup, every time Windows starts:

1. ✅ WSL2 starts silently
2. ✅ Docker service starts automatically
3. ✅ Odoo containers start automatically
4. ✅ Port forwarding configured
5. ✅ Accessible from any PC on network at `http://192.168.1.2:8069`

No manual intervention needed!
