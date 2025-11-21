# Phase 2 Implementation Progress

**Status**: 🚧 In Progress (Day 1 - Scale Support)
**Date Started**: 2025-11-20

---

## Overview

Phase 2 focuses on:
1. ✅ Scale support (USB HID and RS-232)
2. ⏳ Windows installation support
3. ⏳ Multi-station deployment
4. ⏳ POS JavaScript integration
5. ⏳ Status monitoring dashboard

---

## Completed Components ✅

### 1. Scale Reader Module (`scale_reader.py`) ✅

**File**: `scale_reader.py` (~500 lines)

**Features Implemented:**
- ✅ Base `ScaleReader` class with stability detection
- ✅ `SerialScaleReader` for RS-232 scales
  - Toledo 8217 protocol support
  - Generic ASCII protocol support
  - Configurable baud rate and timeout
- ✅ `USBHIDScaleReader` for USB HID scales
  - Standard USB HID scale protocol
  - Auto-detects weight unit and decimal point
  - Supports multiple unit types (g, kg, lb, oz)
- ✅ Factory function `create_scale_reader()` for easy instantiation
- ✅ Weight stability detection algorithm
  - Configurable threshold (default: 10g)
  - Configurable timeout (default: 2 seconds)
- ✅ Comprehensive error handling and logging
- ✅ Optional dependencies (pyserial, hidapi)
  - Gracefully degrades if libraries not installed
  - Clear error messages guide user to install deps

**Weight Reading Data Structure:**
```python
@dataclass
class WeightReading:
    weight: float           # Weight in kg (normalized)
    unit: WeightUnit       # Original unit (g, kg, lb, oz)
    stable: bool           # True if weight is stable
    timestamp: float       # Unix timestamp
    raw_data: bytes        # Raw data from scale
```

**Supported Protocols:**
- `TOLEDO_8217`: Mettler Toledo 8217 protocol
- `TOLEDO_GENERIC`: Generic Toledo ASCII
- `ASCII_GENERIC`: Generic ASCII weight output (most compatible)
- `BINARY_GENERIC`: Binary protocol (future)
- `AUTO_DETECT`: Auto-detection (experimental)

**Example Usage:**
```python
from scale_reader import create_scale_reader

# Serial scale
config = {
    'type': 'serial',
    'port': '/dev/ttyUSB0',
    'baudrate': 9600,
    'protocol': 'ascii_generic'
}

# USB HID scale
config = {
    'type': 'usb_hid',
    'vendor_id': '0x0eb8',
    'product_id': '0xf000'
}

reader = create_scale_reader(config)
reading = reader.read()
print(f"{reading.weight}kg (stable: {reading.stable})")
reader.close()
```

---

### 2. Extended Hardware Service (`odoo_hardware_service.py`) ✅

**File**: `odoo_hardware_service.py` (~450 lines)

**Architecture:**
- **Main Thread**: Print job polling (existing functionality preserved)
- **Background Thread**: Scale reading loop (new)
- **Shared State**: Thread-safe weight tracking with mutex lock
- **Graceful Shutdown**: Handles SIGTERM/SIGINT, stops all threads cleanly

**New Features:**
- ✅ Dual-mode service: printer + scale in one process
- ✅ Backward compatible: scale can be disabled in config
- ✅ Continuous scale reading with configurable interval
- ✅ Weight change detection to reduce webhook spam
- ✅ Automatic reconnection if scale disconnects
- ✅ Sends weight webhooks to Odoo: `POST /pos/api/webhook/scale/<station_id>/weight`
- ✅ Comprehensive logging with separate log channels for print/scale
- ✅ Resource cleanup on shutdown

**Configuration Schema:**
```json
{
  "odoo_url": "http://192.168.1.50:8069",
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
    "port": "/dev/ttyUSB0",
    "baudrate": 9600,
    "protocol": "ascii_generic",
    "read_interval": 0.5,
    "webhook_on_change": true,
    "change_threshold": 0.01
  },
  "log_level": "INFO"
}
```

**Weight Webhook Payload:**
```json
{
  "weight": 0.235,
  "unit": "kg",
  "stable": true,
  "timestamp": "2025-11-20T14:30:00Z",
  "webhook_uuid": "weight-1-1700491800000"
}
```

**Service Behavior:**
- **Enabled Scale**: Runs both print polling and scale reading threads
- **Disabled Scale**: Runs print polling only (backward compatible)
- **Print Failures**: Continue scale reading even if print fails
- **Scale Failures**: Continue print polling even if scale fails
- **Independent Operation**: Each subsystem operates independently

---

### 3. Systemd Service File (`odoo-hardware-service.service`) ✅

**File**: `odoo-hardware-service.service`

**Features:**
- ✅ Dedicated service user (`odoo-hardware`)
- ✅ Automatic restart on failure (RestartSec=10)
- ✅ Start limit burst protection (5 attempts in 200s)
- ✅ Journal logging integration
- ✅ Security hardening (NoNewPrivileges, PrivateTmp)
- ✅ Resource limits (NOFILE=65536)
- ✅ Wants network-online.target
- ✅ Working directory for state files

**Service Management:**
```bash
# Enable and start
sudo systemctl enable --now odoo-hardware-service

# Check status
sudo systemctl status odoo-hardware-service

# View logs
sudo journalctl -u odoo-hardware-service -f

# Restart after config change
sudo systemctl restart odoo-hardware-service
```

---

### 4. Comprehensive Scale Documentation (`docs/SCALE_SETUP.md`) ✅

**File**: `docs/SCALE_SETUP.md` (~600 lines)

**Sections:**
- ✅ Overview of scale support
- ✅ Supported scales table
- ✅ Hardware connection guides
  - USB HID scales (with `lsusb` examples)
  - RS-232 serial scales (with USB adapter setup)
- ✅ Configuration examples for all protocols
- ✅ Step-by-step installation guide
- ✅ Comprehensive testing procedures (5 test levels)
- ✅ Troubleshooting guide (7 common issues with solutions)
  - USB HID device not detected
  - Serial port permission denied
  - Invalid/garbage readings
  - Weight not appearing in POS
  - Service crashes
  - Unstable readings
  - Missing dependencies
- ✅ Advanced configuration (multiple scales, auto-detection)
- ✅ FAQ section
- ✅ Resources and references

**Testing Guide Includes:**
1. Service log checking
2. Live weight reading monitoring
3. Direct scale testing (serial and USB HID)
4. Python module testing
5. Odoo webhook verification

---

## Pending Components ⏳

### 5. Enhanced Installation Script ⏳

**File**: `install_station.sh` (update needed)

**Planned Enhancements:**
- ⏳ Add scale configuration prompts
  - Ask: Enable scale? (y/n)
  - Ask: Scale type? (usb_hid / serial)
  - Ask: USB IDs or serial port
  - Ask: Baud rate and protocol (if serial)
- ⏳ Install scale dependencies (pyserial, hidapi)
- ⏳ Detect available USB scales automatically
- ⏳ Detect available serial ports automatically
- ⏳ Test scale connection during installation
- ⏳ Option to install print-only or hardware (print+scale) service
- ⏳ Create appropriate config file based on user selection

---

### 6. Windows Installation Script ⏳

**File**: `install_station.ps1` (not started)

**Planned Features:**
- ⏳ PowerShell script for Windows installation
- ⏳ Install Python dependencies via pip
- ⏳ Create Windows Service (using NSSM or native)
- ⏳ Configure COM port for serial scales
- ⏳ USB driver setup guide (Zadig for HID)
- ⏳ Firewall configuration
- ⏳ Service auto-start configuration

---

## Testing Status

### Unit Tests ⏳ Not Started
- ⏳ Test scale_reader.py (serial and USB HID)
- ⏳ Test stability detection algorithm
- ⏳ Test protocol parsers
- ⏳ Test error handling

### Integration Tests ⏳ Not Started
- ⏳ Test hardware service with real scale
- ⏳ Test webhook delivery to Odoo
- ⏳ Test thread safety (concurrent print + scale)
- ⏳ Test graceful shutdown

### Manual Testing ⏳ Pending Hardware
- ⏳ Test with physical USB HID scale
- ⏳ Test with physical RS-232 scale
- ⏳ Test weight appearing in POS UI (requires frontend)
- ⏳ Test cross-station prevention

---

## Dependencies

### New Python Dependencies

**Required for scale support:**
```bash
pip install pyserial  # For RS-232 scales
pip install hidapi    # For USB HID scales
```

**Installation Status:**
- ⏳ Add to requirements.txt
- ⏳ Add to install_station.sh
- ⏳ Add to install_station.ps1 (Windows)

### System Dependencies

**Linux:**
- `libusb-1.0-0-dev`: Already required for USB printers
- `python3-serial`: Optional (can use pip)
- `libhidapi-hidraw0`: Optional (can use pip hidapi)

**Permissions:**
- `dialout` group: For serial port access ✅
- `plugdev` group: For USB device access ✅
- udev rules: For USB HID scales (may need custom rule)

---

## Architecture Notes

### Thread Model

```
Main Process (odoo_hardware_service.py)
│
├─ Main Thread: Print Polling Loop
│  ├─ Poll Odoo queue every 5s
│  ├─ Print jobs via python-escpos
│  └─ Send print completion webhooks
│
└─ Background Thread: Scale Reading Loop (daemon)
   ├─ Read scale every 500ms
   ├─ Detect weight stability
   └─ Send weight webhooks on change
```

**Synchronization:**
- Shared state: `last_weight` (protected by `weight_lock`)
- Shutdown signal: `shutdown_flag` (atomic boolean)
- No shared resources between print and scale (independent operations)

### Configuration Compatibility

**Backward Compatibility:**
- Existing `/etc/odoo-print-service/config.json` works as-is
- New `/etc/odoo-hardware-service/config.json` adds scale support
- If `scale.enabled = false`, behaves like print-only service

**Migration Path:**
```bash
# Option 1: Keep print-only service (no changes)
# Existing setup continues to work

# Option 2: Upgrade to hardware service
sudo systemctl stop odoo-print-service
sudo cp odoo_hardware_service.py /usr/local/bin/
sudo cp odoo-hardware-service.service /etc/systemd/system/
# Edit config to add scale section
sudo systemctl enable --now odoo-hardware-service
```

---

## Next Steps

### Immediate (This Session)
1. ⏳ Update `install_station.sh` with scale prompts
2. ⏳ Create `install_station.ps1` for Windows
3. ⏳ Update PLANNING.md and TASK.md with Phase 2 progress

### Short-term (Next Session)
4. ⏳ Test with physical scale hardware
5. ⏳ Implement POS JavaScript weight modal (Module 1E.2)
6. ⏳ Test cross-station validation
7. ⏳ Deploy to multiple stations

### Medium-term (Week 3)
8. ⏳ Status monitoring dashboard
9. ⏳ Webhook retry queue
10. ⏳ Multi-station deployment guide
11. ⏳ Automated testing suite

---

## File Summary

### Created Files ✅
- `scale_reader.py` - Scale reading module (~500 lines)
- `odoo_hardware_service.py` - Enhanced service (~450 lines)
- `odoo-hardware-service.service` - Systemd unit file
- `docs/SCALE_SETUP.md` - Comprehensive scale documentation (~600 lines)
- `PHASE2_PROGRESS.md` - This file

### Files to Modify ⏳
- `install_station.sh` - Add scale configuration
- `PLANNING.md` - Update Phase 2 status
- `TASK.md` - Mark Phase 2 tasks complete

### Files to Create ⏳
- `install_station.ps1` - Windows installation script
- `docs/WINDOWS_SETUP.md` - Windows-specific guide

---

## Metrics

**Lines of Code Added**: ~1,550 lines
- scale_reader.py: ~500 lines
- odoo_hardware_service.py: ~450 lines
- SCALE_SETUP.md: ~600 lines

**Documentation**: ~600 lines (SCALE_SETUP.md)

**Total Time**: 1 session (documentation updates + scale implementation)

---

**Last Updated**: 2025-11-20
**Next Update**: After install script updates complete
