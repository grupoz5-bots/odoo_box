# Odoo 18 + PyWebDriver Multi-Station POS Integration

## Executive Summary

Build a **POSBox-alternative solution** using PyWebDriver instances distributed across POS stations (2-5 stations), integrated with a centralized Odoo 18 instance. Each station runs locally on Linux/WSL2 with independent receipt printers and weight scales, communicating back to Odoo via webhooks for real-time device status and weight readings.

**Timeline:** POC in weeks | **Maintenance:** Remote technical team | **Deployment:** Local network (future VPS migration path)

---

## Architecture Overview

### System Components

```
┌─────────────────────────────────────────────────────────────┐
│                    Odoo 18 Instance                         │
│              (Single Network Server)                         │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  pos_hardware Module (Custom)                         │  │
│  │  - Station registry & configuration                   │  │
│  │  - Webhook receiver endpoints                         │  │
│  │  - Device status tracking                             │  │
│  │  - Receipt ESC/POS generation                         │  │
│  │  - Weight/printer state management                    │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
         ▲                              ▲
         │ Webhooks                     │ REST API calls
         │ (weight, status updates)     │ (config polling)
         │                              │
    ┌────┴────────────────────────────┴─────────────────────┐
    │         Local Network (HTTP, no SSL required)         │
    └────┬─────────────────────┬──────────────────┬─────────┘
         │                     │                  │
    ┌────▼──────┐       ┌────▼──────┐      ┌────▼──────┐
    │ Station 1  │       │ Station 2  │      │ Station N  │
    │ PyWebDriver│       │ PyWebDriver│      │ PyWebDriver│
    │ (Port 8069)│       │ (Port 8069)│      │ (Port 8069)│
    │            │       │            │      │            │
    │ ┌────────┐ │       │ ┌────────┐ │      │ ┌────────┐ │
    │ │Printer │ │       │ │Printer │ │      │ │Printer │ │
    │ │(USB)   │ │       │ │(USB)   │ │      │ │(USB)   │ │
    │ └────────┘ │       │ └────────┘ │      │ └────────┘ │
    │            │       │            │      │            │
    │ ┌────────┐ │       │ ┌────────┐ │      │ ┌────────┐ │
    │ │Scale   │ │       │ │Scale   │ │      │ │Scale   │ │
    │ │USB/RS-2│ │       │ │USB/RS-2│ │      │ │USB/RS-2│ │
    │ └────────┘ │       │ └────────┘ │      │ └────────┘ │
    └────────────┘       └────────────┘      └────────────┘
```

### Integration Flow

1. **Configuration Phase:**
   - Register each station in Odoo UI (station name, IP, devices)
   - Station pulls config from Odoo on startup
   - PyWebDriver validates device connectivity

2. **Runtime (Receipt Printing):**
   - POS session initiates print request to Odoo
   - Odoo generates raw ESC/POS byte commands for receipt content
   - Routes print job to specific station's PyWebDriver
   - PyWebDriver sends ESC/POS commands directly to 3nStar printer

3. **Runtime (Weight Reading):**
   - Customer selects product with `price_per_weight` set in POS
   - POS triggers weight modal specific to that station
   - PyWebDriver continuously reads scale data (USB HID or RS-232)
   - PyWebDriver webhooks weight updates to Odoo in real-time
   - Odoo updates POS UI
   - Weight confirmed → product added to cart with calculated price
   - **Cross-station constraint:** Product must be weighed on same station where selected (prevents multi-station transactions)

4. **Status Monitoring:**
   - Each station reports device status (online/offline) periodically
   - Odoo dashboard displays station health
   - Alerts if printer/scale disconnected

---

## Technical Stack

### Server-Side (Odoo Instance)
- **Odoo Version:** 18.0
- **Module:** `pos_hardware` (custom)
- **Language:** Python
- **ORM:** Odoo ORM (models, controllers)
- **API:** REST endpoints for config, webhook receivers
- **Receipt Generation:** Raw ESC/POS byte stream generation (no templates, direct bytes)

### Station-Side (Each POS Terminal)
- **PyWebDriver:** Python Flask-based service
- **Drivers:**
  - **Printers:** ESC/POS driver (python-escpos library) - receives raw bytes from Odoo
  - **Scales (USB HID):** `hidapi` or `pyusb` + scale protocol handlers (no validation, hardware handles min/max)
  - **Scales (RS-232):** `pyserial` + device-specific parsers (no validation, hardware handles min/max)
  - **CUPS (optional):** For CUPS-capable printers
- **Communication:** HTTP webhooks to Odoo
- **OS:** Linux (Ubuntu 20.04+) or WSL2 (Windows)

### Infrastructure
- **Network:** Local LAN (future: VPN/tunnel to VPS)
- **Port Allocation:** PyWebDriver (8069/station), Odoo (8069 main)
- **DNS/Discovery:** Manual registration (no mDNS for now)
- **Queue Model:** FIFO (First-In-First-Out) for all print jobs, no priority override

---

## Device Support Matrix

### Printers
| Model | Type | Status |
|-------|------|--------|
| 3nStar TSP100 | ESC/POS USB | ✅ Full Support |
| 3nStar TSP150 | ESC/POS USB | ✅ Full Support |
| Epson TM-T20II | ESC/POS USB | ✅ Full Support |
| Generic ESC/POS | USB/Network | ✅ Supported |
| CUPS Printer | Via CUPS | ⚠️ Phase 2 |

### Scales
| Type | Protocol | Connection | Status |
|------|----------|-----------|--------|
| Generic USB HID | HID | USB | ✅ Full Support |
| Mettler Toledo | RS-232 | USB-Serial | ✅ Full Support |
| Generic RS-232 | ASCII/Binary | USB-Serial | ✅ Full Support |
| Network Scale | TCP | Ethernet | ⚠️ Phase 2 |

---

## Data Models (Odoo)

### `pos.hardware.station`
```
- name: Station identifier (e.g., "Station A - Main Counter")
- station_ip: IP address of PyWebDriver instance
- station_port: Port (default 8069)
- status: online/offline/error
- last_heartbeat: DateTime
- printer_device_id: M2O → pos.hardware.device
- scale_device_id: M2O → pos.hardware.device
- pos_config_id: M2O → pos.config (which POS uses this station)
- notes: Deployment details
- session_binding_id: M2O → pos.session (current active session on this station, for cross-station prevention)
```

### `pos.hardware.device`
```
- name: Device identifier
- device_type: printer/scale
- hardware_model: 3nStar TSP100, etc.
- connection_type: usb/rs232/network/cups
- device_path: /dev/ttyUSB0, USB VID:PID, etc.
- status: online/offline/error
- last_status_check: DateTime
- config_json: Device-specific config (baud rate, timeout, etc.)
- station_id: M2O → pos.hardware.station
```

### `pos.hardware.webhook_log`
```
- station_id: M2O → pos.hardware.station
- event_type: weight_reading/status_update/error/print_result
- payload: JSON of webhook data
- timestamp: DateTime
- processed: Boolean
- error_message: If processing failed
```

### `pos.hardware.print_job`
```
- station_id: M2O → pos.hardware.station (required, immutable)
- job_uuid: UUID (unique identifier)
- receipt_data_base64: Char (base64-encoded ESC/POS raw bytes from Odoo)
- status: Selection: pending/queued/printing/printed/failed (default=pending)
- created_at: DateTime (auto_now_add=True)
- queued_at: DateTime (when sent to PyWebDriver)
- completed_at: DateTime (when result webhook received)
- error_message: Char (if failed)
- copies: Integer (default=1)
- session_id: M2O → pos.session (audit trail)
```

---

## Receipt Generation (Odoo → ESC/POS)

### Raw ESC/POS Byte Generation

**Responsibility:** Odoo generates **raw ESC/POS bytes** without any templating engine.

**Implementation:**
1. POS triggers receipt print request
2. Odoo controller receives print request with receipt data (line items, totals, etc.)
3. Odoo generates raw ESC/POS command bytes:
   - Header initialization (reset, font, codepage)
   - Line items (text formatting, alignment)
   - Totals and subtotals (bold, underline)
   - QR code or barcode (if needed)
   - Cut command
4. Base64 encode the bytes
5. POST to `/pos/api/print-job/<station_id>` with base64 data
6. PyWebDriver receives base64, decodes to bytes, sends directly to printer

**Why raw bytes:**
- No dependency on template engine
- Precise control over printer behavior
- Hardware handles formatting directly
- Compatible with any 3nStar or ESC/POS compatible printer

**Library:** Use `python-escpos` library for byte generation (see TASK.md for integration)

---

## API Endpoints (Odoo)

### Configuration Endpoints
```
GET /pos/api/station/<station_id>/config
  → Returns device config, polling intervals, webhook URLs
  
POST /pos/api/station/<station_id>/register
  → Station handshake on startup (verify connectivity)
  
PUT /pos/api/station/<station_id>/status
  → Station sends heartbeat with device status
```

### Webhook Endpoints
```
POST /pos/api/webhook/scale/<station_id>/weight
  Request: {"weight": 2.5, "unit": "kg", "timestamp": "ISO-8601", "stability": true}
  
POST /pos/api/webhook/device/<station_id>/status
  Request: {"device_type": "printer", "status": "online/offline", "timestamp": "ISO-8601"}
  
POST /pos/api/webhook/error/<station_id>
  Request: {"error_code": "PRINTER_OFFLINE", "message": "...", "timestamp": "ISO-8601"}
```

### Print Job Endpoints
```
POST /pos/api/print-job/<station_id>
  Request: {"receipt_data": "base64_encoded_espos_bytes", "job_id": "uuid", "copies": 1}
  Response: {"status": "queued", "job_id": "uuid"}

GET /pos/api/queue/<station_id>
  Response: [{"job_id": "uuid", "receipt_data": "base64...", "copies": 1}]
  (PyWebDriver polls for pending jobs, FIFO order guaranteed)

POST /pos/api/webhook/print-job/<station_id>/result
  Request: {"job_id": "uuid", "status": "printed/failed", "message": "..."}
  Response: {"acknowledged": true}
```

---

## Weight Reading Workflow (with Cross-Station Prevention)

### Trigger: Product with `price_per_weight` Selected

```
Sequence:
1. POS user in active_station_1 selects product with price_per_weight=True
2. POS detects weight-based product, triggers weight modal
3. Modal shows: "Place product on scale at [Station 1]..."
4. Odoo sends signal to PyWebDriver at station_1 to start scale polling
5. PyWebDriver queries scale continuously
6. Each weight update: POST /pos/api/webhook/scale/<station_1>/weight
7. Odoo validates:
   - Weight came from station_1
   - Current POS session belongs to station_1
   - If mismatch: reject and show error "Product must be weighed at original station"
8. POS UI updates with live weight
9. User confirms weight → product added with price = quantity * price_per_weight
10. Scale polling stops

Cross-station prevention:
- Odoo binds each POS session to a station_id on startup
- Weight webhooks rejected if station_id doesn't match session.station_id
- Prevents customer moving product to different scale mid-transaction
```

---

## Deployment Model

### Phase 1: Single Station POC (Week 1-2)
- Setup PyWebDriver on one station (Linux/WSL2)
- Create Odoo pos_hardware module skeleton
- Implement printer driver (USB HID ESC/POS with raw byte generation)
- Implement scale driver (USB HID, single protocol)
- Test receipt printing (raw ESC/POS bytes) and weight reading
- **Deliverable:** POC with 1 station, 1 printer, 1 scale

### Phase 2: Multi-Station & Centralization (Week 3)
- Deploy PyWebDriver to remaining 1-4 stations
- Build Odoo UI for station registry
- Implement webhook infrastructure with FIFO queue
- Implement cross-station prevention logic
- Add status monitoring dashboard
- **Deliverable:** 2-5 stations with centralized config + monitoring + constraints

### Phase 3: Optimization & Resilience (Week 4+)
- Offline queue for print jobs (FIFO maintained)
- Retry logic for failed webhooks
- Scale protocol auto-detection
- Documentation + runbooks
- **Deliverable:** Production-ready system

---

## Configuration Management

### Station Registration Flow
1. Admin adds station in Odoo → form enters IP, printer model, scale type
2. Odoo validates connectivity to PyWebDriver at that IP
3. PyWebDriver discovery endpoint returns device info
4. Admin assigns devices to station
5. Station downloads config JSON from Odoo
6. PyWebDriver validates config and loads drivers

### Configuration Persistence
- **Odoo:** JSONB field stores device-specific settings (baud rate, timeout, etc.)
- **PyWebDriver:** Caches config locally; polls Odoo for updates every 5 min (configurable)
- **Fallback:** If Odoo unreachable, PyWebDriver continues with cached config

---

## Communication Protocol (PyWebDriver ↔ Odoo)

### Station Startup Sequence
```
1. PyWebDriver boots → POST /pos/api/station/register (with IP, hostname)
2. Odoo matches IP → returns station_id + config JSON
3. PyWebDriver loads drivers, tests devices
4. PyWebDriver → PUT /pos/api/station/status (online, devices ready)
5. PyWebDriver starts webhook scheduler (heartbeat every 30s)
```

### Weight Reading Sequence (Station-Bound)
```
1. POS user selects weight-based product on Station 1
2. Odoo validates: current_session.station_id == station_1
3. Odoo → GET /pos/api/print-job/<station_1>/init-scale-reading
4. PyWebDriver(station_1) starts continuous scale polling
5. Every weight change → POST /pos/api/webhook/scale/<station_1>/weight
6. Odoo verifies: webhook.station_id == session.station_id (prevents cross-station)
7. Odoo updates POS UI via WebSocket/polling
8. User confirms → POS requests print receipt (same station_1)
```

### Print Job Sequence (FIFO Queue)
```
1. POS session(station_1) → POST /pos/api/print-job/<station_1>
   Body: {"receipt_data": "base64_espos_bytes", "job_id": "uuid", "copies": 1}
2. Odoo queues job FIFO, returns immediately
3. PyWebDriver polls: GET /pos/api/queue/<station_1>
4. PyWebDriver receives job, decodes base64 to bytes
5. PyWebDriver sends bytes directly to ESC/POS printer
6. Upon success/failure → POST /pos/api/webhook/print-job/<station_1>/result
7. Odoo updates job status, marks completed
```

---

## Error Handling & Resilience

### Device Offline Detection
- PyWebDriver tests all devices on startup
- If offline → retry every 10s for 5 min, then mark offline
- Admin alerted in Odoo dashboard
- Print jobs queue; attempted on device reconnect

### Network Failure (Odoo ↔ Station)
- PyWebDriver retries config fetch with exponential backoff (1s → 30s)
- Continues using cached config
- Webhook failures queued locally; retry every 60s
- Failed webhooks logged for audit

### Webhook Reliability
- Station assigns UUID to each webhook attempt
- Odoo deduplicates by UUID (prevent double-counting weights)
- Odoo ACKs webhook with HTTP 200; station marks sent
- Unsent webhooks persist in PyWebDriver queue

### Print Queue Resilience (Phase 2+)
- Failed print jobs remain in queue for retry
- Max retries: 5 attempts, then marked failed
- Queue persists to disk on station (survives reboot)
- FIFO order maintained across retries

---

## Security Model (Phase 1)

**Current:** Local network trust (no auth)
- All endpoints accessible from any IP on LAN
- Future: API key validation or mTLS for cloud deployments

**Data Protection:**
- No sensitive data in webhooks (no customer info)
- Weight readings are transient (not stored permanently)
- Printer status is read-only

---

## Monitoring & Observability

### Odoo Dashboard
- Station status cards (online/offline, device health)
- Last heartbeat timestamp per station
- Print job queue and recent history
- Weight reading log (optional, per station)
- Error rate trends

### PyWebDriver Logging
- Structured logs: device state changes, webhook sends, errors
- Log level configurable via config
- Logs rotated daily

### Alerts (Phase 2)
- Slack/Email notification if station offline > 5 min
- Print job failure notifications

---

## Future Extensibility

### Cloud VPS Migration Path
1. Each station can tunnel to VPS via SSH port forwarding or WireGuard VPN
2. Odoo moves to VPS; stations connect via VPN
3. No code changes needed (HTTP remains same)

### Frappe/ERPNext Migration Path
1. Odoo module is decoupled from Frappe-specific APIs
2. Create equivalent Frappe app with same data models
3. Webhooks and device logic remain identical
4. Path clear for ERPNext POS adoption

### Enhanced Scale Support
- Phase 2: Network scales (TCP-based)
- Phase 2: Scale protocol auto-detection (generic ASCII/binary parsers)
- Phase 3: Scale calibration UI in Odoo

### Multi-Printer per Station (Phase 2+)
- Extend data model: `printer_ids` (One2Many) instead of single printer
- Route jobs by printer type (label vs. receipt)

---

## Dependencies & Prerequisites

### Odoo Instance
- Python 3.10+
- PostgreSQL 12+
- `requests` library (for webhook client)
- `python-escpos` library (for ESC/POS byte generation)

### Each Station
- Python 3.10+
- PyWebDriver + dependencies (see installation guide)
- libusb (for USB device access)
- CUPS (optional, for CUPS printers)
- udev rules for USB device permissions

### Network
- Ethernet or WiFi connectivity to Odoo server
- UDP 5353 optional (mDNS discovery, Phase 2)

---

## Success Criteria (POC)

✅ Single station can print receipt via Odoo (raw ESC/POS bytes)  
✅ Single station can read weight and send to Odoo  
✅ Odoo can register and list stations  
✅ Printer/scale status visible in Odoo UI  
✅ Cross-station constraints enforced (weight modal only on correct station)  
✅ All tested on Linux/WSL2  

---

## Known Limitations & Tradeoffs

| Item | Limitation | Reason | Resolution |
|------|-----------|--------|-----------|
| No printer auth | Local network trust only | Simplifies POC | Add API keys in Phase 2 |
| Single Odoo instance | No failover | POC scope | Use Odoo HA in production |
| Manual registration | No auto-discovery | Reduces complexity | Add mDNS in Phase 2 |
| No scale validation | Hardware handles min/max | Reduces complexity | Keep in station, not Odoo |
| FIFO queue only | No job priority override | Simplifies implementation | Add priority tiers in Phase 3 |
| Single session per station | Prevents multi-station txn | Enforces business logic | Allow multi-station in Phase 3 if needed |

---

## References

- PyWebDriver GitHub: https://github.com/akretion/pywebdriver
- Odoo IoT Documentation: https://www.odoo.com/documentation/18.0/applications/general/iot
- ESC/POS: https://github.com/receipt-print-hq/escpos-python
- PySerial: https://github.com/pyserial/pyserial
- PyUSB: https://github.com/pyusb/pyusb
