# Windows Service Configuration Files

This directory contains configuration files and scripts for setting up the Odoo POS Hardware Service on Windows.

## 📁 Files

| File | Purpose |
|------|---------|
| `config.example.json` | Example station configuration file |
| `start_service.bat` | Batch file to start the hardware service with auto-restart |
| `setup_task_scheduler.ps1` | PowerShell script to configure Windows Task Scheduler |
| `nssm.config` | NSSM service configuration commands (alternative to Task Scheduler) |

---

## ⚠️ IMPORTANT: Enable PowerShell Script Execution

**Windows blocks PowerShell scripts by default.** Before running `setup_task_scheduler.ps1`, you must enable script execution.

### Why Scripts Are Blocked

Windows has an **Execution Policy** that prevents scripts from running to protect against malicious code. You'll see this error:

```
File cannot be loaded because running scripts is disabled on this system.
```

### How to Enable Script Execution

**Choose ONE of these methods:**

#### **Method 1: Bypass for Current Session (Recommended for Testing)**

This temporarily allows scripts for your current PowerShell window only:

```powershell
# Open PowerShell as Administrator
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# Now run the script
cd C:\path\to\odoo_box\config
.\setup_task_scheduler.ps1
```

**Pros:** ✅ Safe - only affects current session
**Cons:** ⏳ Need to run every time you open new PowerShell

---

#### **Method 2: Enable for Current User (Permanent)**

This allows scripts signed by trusted publishers for your user account:

```powershell
# Open PowerShell as Administrator
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned

# Now run the script
cd C:\path\to\odoo_box\config
.\setup_task_scheduler.ps1
```

**Pros:** ✅ Permanent - works in all future sessions
**Cons:** ⚠️ Less restrictive than default

---

#### **Method 3: One-Time Bypass (Single Command)**

Run the script with execution policy bypass in one command:

```powershell
# Open PowerShell as Administrator
cd C:\path\to\odoo_box\config
powershell.exe -ExecutionPolicy Bypass -File .\setup_task_scheduler.ps1
```

**Pros:** ✅ Quick one-liner
**Cons:** ⏳ Need full command each time

---

### Check Current Execution Policy

To see your current settings:

```powershell
Get-ExecutionPolicy -List
```

**Output example:**
```
Scope          ExecutionPolicy
-----          ---------------
MachinePolicy  Undefined
UserPolicy     Undefined
Process        Undefined
CurrentUser    Undefined
LocalMachine   Restricted      ← This blocks scripts
```

### Recommended Approach

For **one-time setup**: Use **Method 1** (Bypass for session)
For **frequent use**: Use **Method 2** (Enable for current user)

---

## 🚀 Quick Setup (Task Scheduler Method)

### **Step 1: Copy Files to Windows Machine**

Copy these files to the Windows station:

```powershell
# Destination directory on Windows:
C:\Program Files\Odoo\Hardware\
```

**Files to copy:**
- `start_service.bat` → `C:\Program Files\Odoo\Hardware\start_service.bat`
- `config.example.json` → `C:\Program Files\Odoo\Hardware\config\config.json` (edit with your settings)

### **Step 2: Run Setup Script**

**⚠️ IMPORTANT:** Before running the script, you must enable PowerShell script execution. See the **[Enable PowerShell Script Execution](#️-important-enable-powershell-script-execution)** section above.

```powershell
# Open PowerShell as Administrator

# Enable script execution (choose one method from section above):
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# Navigate to config directory
cd C:\path\to\odoo_box\config

# Run the setup script
.\setup_task_scheduler.ps1
```

This will:
- ✅ Verify all files are in place
- ✅ Create a Windows Task Scheduler task
- ✅ Start the service automatically
- ✅ Configure auto-restart on failure

### **Step 3: Verify Service is Running**

```powershell
# Check task status
Get-ScheduledTask -TaskName "OdooHardwareService"

# View logs in real-time
Get-Content "C:\Program Files\Odoo\Hardware\logs\service.log" -Wait -Tail 20

# Check if Python process is running
Get-Process python
```

---

## 📝 Manual Setup Instructions

If you prefer to set up manually:

### **1. Copy Batch File**

```powershell
# Create directory structure
New-Item -ItemType Directory -Path "C:\Program Files\Odoo\Hardware" -Force
New-Item -ItemType Directory -Path "C:\Program Files\Odoo\Hardware\config" -Force
New-Item -ItemType Directory -Path "C:\Program Files\Odoo\Hardware\logs" -Force

# Copy batch file
Copy-Item "start_service.bat" -Destination "C:\Program Files\Odoo\Hardware\start_service.bat"
```

### **2. Create Configuration File**

```powershell
# Copy and edit config
Copy-Item "config.example.json" -Destination "C:\Program Files\Odoo\Hardware\config\config.json"
notepad "C:\Program Files\Odoo\Hardware\config\config.json"
```

Update these values:
- `odoo_url` - Your Odoo server URL (e.g., `http://192.168.1.50:8069`)
- `database` - Your Odoo database name
- `station_id` - Station ID from Odoo
- `printer` settings - USB vendor/product IDs
- `scale` settings (if using a scale)

### **3. Install Python Service Files**

```powershell
# Copy service files from odoo_box/src/
Copy-Item "..\src\odoo_hardware_service.py" -Destination "C:\Program Files\Odoo\Hardware\"
Copy-Item "..\src\scale_reader.py" -Destination "C:\Program Files\Odoo\Hardware\"
```

### **4. Create Task Scheduler Task**

```powershell
# Open PowerShell as Administrator

$TaskName = "OdooHardwareService"
$BatPath = "C:\Program Files\Odoo\Hardware\start_service.bat"
$WorkDir = "C:\Program Files\Odoo\Hardware"

# Create task
$Action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$BatPath`"" -WorkingDirectory $WorkDir
$Trigger = New-ScheduledTaskTrigger -AtStartup
$Principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Days 365)

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Principal $Principal -Settings $Settings -Description "Odoo POS Hardware Service"

# Start task
Start-ScheduledTask -TaskName $TaskName
```

---

## 🔧 Service Management

### **Start Service**

```powershell
Start-ScheduledTask -TaskName "OdooHardwareService"
```

### **Stop Service**

```powershell
Stop-ScheduledTask -TaskName "OdooHardwareService"
```

### **Restart Service**

```powershell
Stop-ScheduledTask -TaskName "OdooHardwareService"
Start-Sleep -Seconds 2
Start-ScheduledTask -TaskName "OdooHardwareService"
```

### **Check Status**

```powershell
Get-ScheduledTask -TaskName "OdooHardwareService" | Select-Object TaskName, State, LastRunTime
```

### **View Logs**

```powershell
# View recent logs
Get-Content "C:\Program Files\Odoo\Hardware\logs\service.log" -Tail 50

# Monitor logs in real-time
Get-Content "C:\Program Files\Odoo\Hardware\logs\service.log" -Wait -Tail 20

# View only errors
Get-Content "C:\Program Files\Odoo\Hardware\logs\service.log" | Select-String "ERROR"
```

### **Remove Task**

```powershell
Stop-ScheduledTask -TaskName "OdooHardwareService"
Unregister-ScheduledTask -TaskName "OdooHardwareService" -Confirm:$false
```

---

## 🛠️ Troubleshooting

### **Issue: "Script execution is disabled" Error**

**Error message:**
```
File .\setup_task_scheduler.ps1 cannot be loaded because running scripts is disabled on this system.
For more information, see about_Execution_Policies at https://go.microsoft.com/fwlink/?LinkID=135170.
```

**Cause:** Windows PowerShell execution policy is set to Restricted (default).

**Fix:** Enable script execution using one of these methods:

```powershell
# Method 1: Bypass for current session (recommended)
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\setup_task_scheduler.ps1

# Method 2: Enable for current user (permanent)
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
.\setup_task_scheduler.ps1

# Method 3: One-time bypass
powershell.exe -ExecutionPolicy Bypass -File .\setup_task_scheduler.ps1
```

**See full details:** [Enable PowerShell Script Execution](#️-important-enable-powershell-script-execution) section above.

---

### **Issue: Task shows "Ready" but doesn't run**

**Check:**
```powershell
# View task details
Get-ScheduledTask -TaskName "OdooHardwareService" | Format-List *

# Check Windows Event Viewer
Get-WinEvent -LogName "Microsoft-Windows-TaskScheduler/Operational" -MaxEvents 20 |
  Where-Object { $_.Message -like "*OdooHardwareService*" }
```

**Fix:** Manually start the task:
```powershell
Start-ScheduledTask -TaskName "OdooHardwareService"
```

### **Issue: Python not found**

**Check:**
```powershell
where.exe python
```

**Fix:** Add Python to system PATH or edit `start_service.bat` to use full Python path:
```batch
REM Instead of:
python.exe odoo_hardware_service.py

REM Use:
"C:\Program Files\Python314\python.exe" odoo_hardware_service.py
```

### **Issue: Config file not found**

**Check:**
```powershell
Test-Path "C:\Program Files\Odoo\Hardware\config\config.json"
```

**Fix:** Create config file from example:
```powershell
Copy-Item "config.example.json" -Destination "C:\Program Files\Odoo\Hardware\config\config.json"
notepad "C:\Program Files\Odoo\Hardware\config\config.json"
```

### **Issue: Service crashes immediately**

**Check logs:**
```powershell
Get-Content "C:\Program Files\Odoo\Hardware\logs\service.log" -Tail 30
```

**Common causes:**
- Invalid JSON in config file
- Wrong Odoo URL
- Missing Python packages
- USB device permission issues

---

## 📊 Service Files Location

| Item | Windows Path |
|------|--------------|
| Service Directory | `C:\Program Files\Odoo\Hardware\` |
| Batch File | `C:\Program Files\Odoo\Hardware\start_service.bat` |
| Config File | `C:\Program Files\Odoo\Hardware\config\config.json` |
| Service Script | `C:\Program Files\Odoo\Hardware\odoo_hardware_service.py` |
| Scale Reader | `C:\Program Files\Odoo\Hardware\scale_reader.py` |
| Service Logs | `C:\Program Files\Odoo\Hardware\logs\service.log` |
| Task Scheduler | Task Name: `OdooHardwareService` |

---

## 🔄 Alternative: NSSM (More Advanced)

If Task Scheduler doesn't work, you can use NSSM (Non-Sucking Service Manager):

See [nssm.config](nssm.config) for NSSM installation commands.

**Download NSSM:** https://nssm.cc/download

**Quick setup:**
```powershell
# Download and extract NSSM to C:\Program Files\Odoo\Hardware\
cd "C:\Program Files\Odoo\Hardware"

# Run NSSM commands from nssm.config file
.\nssm.exe install OdooHardwareService "C:\Program Files\Python314\python.exe" "C:\Program Files\Odoo\Hardware\odoo_hardware_service.py"
# ... (see nssm.config for complete commands)
```

---

## 📖 Additional Documentation

- **Windows Scale Setup:** [../docs/SCALE_SETUP_WINDOWS.md](../docs/SCALE_SETUP_WINDOWS.md)
- **Installation Scripts:** [../scripts/README.md](../scripts/README.md)
- **Main Documentation:** [../CLAUDE.md](../CLAUDE.md)

---

## 🎯 Quick Reference

**Most common commands:**

```powershell
# Start service
Start-ScheduledTask -TaskName "OdooHardwareService"

# Check status
Get-ScheduledTask -TaskName "OdooHardwareService"

# View logs
Get-Content "C:\Program Files\Odoo\Hardware\logs\service.log" -Wait -Tail 20

# Edit config
notepad "C:\Program Files\Odoo\Hardware\config\config.json"

# Restart service
Stop-ScheduledTask -TaskName "OdooHardwareService"
Start-ScheduledTask -TaskName "OdooHardwareService"
```

---

**Last Updated:** December 2025
**Platform:** Windows 10/11
**Version:** 1.0.0
