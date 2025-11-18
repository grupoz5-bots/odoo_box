# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Odoo 18 + PyWebDriver Multi-Station POS Integration** - A POSBox-alternative solution for managing receipt printers and weight scales across 2-5 POS stations. Each station runs PyWebDriver locally with independent hardware, communicating with a centralized Odoo 18 instance via REST APIs and webhooks.

**Current Status:** Planning phase complete, ready for implementation. No code exists yet - comprehensive specifications are in [PLANNING.md](PLANNING.md) and [TASK.md](TASK.md).

**Key Technologies:** Odoo 18, PyWebDriver (Flask), Python 3.10+, ESC/POS printers (3nStar TSP100/150), USB/RS-232 scales, PostgreSQL

## Architecture

### System Design

**Hub-and-Spoke Model:**
- Single centralized Odoo 18 instance managing configuration and state
- 2-5 distributed PyWebDriver stations (one per POS terminal)
- Each station has dedicated printer + scale hardware
- Communication: REST API (config pull) + webhooks (event push)

### Core Data Models

The system is built on 5 Odoo models (to be implemented in `addons/pos_hardware/models/`):

1. **`pos.hardware.station`** - Physical POS terminal descriptor
   - Binds to exactly one printer and one scale device
   - Tracks online/offline status via heartbeat (every 30s)
   - Can bind a single `pos.session` to prevent cross-station transactions

2. **`pos.hardware.device`** - Individual printer or scale device
   - Type: printer or scale (immutable)
   - Connection: USB, RS-232, network, CUPS
   - Device-specific config stored as JSON

3. **`pos.hardware.print_job`** - Print queue management
   - Status: pending → queued → printing → printed/failed
   - Receipt stored as base64-encoded **raw ESC/POS bytes** (not templates)
   - Immutable `station_id` (cannot move jobs between stations)
   - **FIFO ordering:** `ORDER BY created_at ASC` with no priority override

4. **`pos.hardware.webhook_log`** - Audit trail for all events
   - Deduplication via unique `webhook_uuid`
   - 30-day retention (configurable)

5. **`pos.hardware.webhook_queue`** (Phase 2) - Retry queue for failed webhooks
   - Exponential backoff: 60s → 120s → 300s → 600s (max 5 attempts)

### API Endpoints

**Base Path:** `/pos/api/`

**Configuration (PyWebDriver → Odoo):**
- `GET /pos/api/station/<station_id>/config` - Device config download
- `POST /pos/api/station/register` - Station handshake on startup
- `PUT /pos/api/station/<station_id>/status` - Heartbeat with device status

**Print Queue (FIFO):**
- `POST /pos/api/print-job/<station_id>` - Enqueue receipt (base64 ESC/POS bytes)
- `GET /pos/api/queue/<station_id>` - Poll for pending jobs (FIFO order)
- `POST /pos/api/webhook/print-job/<station_id>/result` - Print completion callback

**Webhooks (PyWebDriver → Odoo):**
- `POST /pos/api/webhook/scale/<station_id>/weight` - Weight readings (with cross-station validation)
- `POST /pos/api/webhook/device/<station_id>/status` - Device status changes
- `POST /pos/api/webhook/error/<station_id>` - Error notifications

## Critical Business Logic

### 1. Receipt Generation (Raw ESC/POS Bytes)

**Not template-based.** Odoo generates raw ESC/POS command bytes directly:

```python
# drivers/escpos_generator.py (to be implemented)
gen = EscposReceiptGenerator()
receipt_bytes = gen.reset() + gen.text('MY STORE') + gen.cut()
receipt_base64 = base64.b64encode(receipt_bytes).decode()
# POST to /pos/api/print-job/<station_id> with receipt_base64
```

**Why raw bytes:**
- Full control over printer behavior
- No template engine complexity
- Hardware-native formatting
- Compatible with any ESC/POS printer

### 2. FIFO Print Queue (No Priority Override)

**All print jobs are equal.** No urgency/priority flags:

```sql
-- Queue query (strict FIFO)
SELECT * FROM pos_hardware_print_job
WHERE station_id = ? AND status IN ('pending', 'queued')
ORDER BY created_at ASC
```

Jobs cannot jump the queue. First-come, first-served prevents race conditions.

### 3. Cross-Station Transaction Prevention

**Critical constraint:** A POS session binds to exactly one station. Users cannot weigh products on a different station's scale mid-transaction.

**Workflow:**
1. POS session starts → `station.bind_session(session_id)`
2. User selects weight-based product → weight modal shows: "Use scale at [Station A]"
3. Weight webhook arrives → Odoo validates: `webhook.station_id == session.station_id`
4. If mismatch → reject with error: "Product must be weighed at original station"

**Implementation:** Session binding in `pos.hardware.station.bind_session()` and validation in weight webhook receiver.

### 4. Webhook Deduplication

All webhooks include unique `webhook_uuid`. Odoo checks `pos.hardware.webhook_log` for duplicates before processing. Returns `200 OK` for retries (idempotent).

### 5. Scale Handling (No Odoo Validation)

Odoo **does not** validate weight min/max. Scale hardware handles validation. Odoo just relays weight readings to POS UI.

## Implementation Phases

### Phase 1: Single Station POC (Week 1-2)
- Create `pos_hardware` Odoo module with 5 models
- Implement REST API + webhook receivers
- Create `EscposReceiptGenerator` for raw byte generation
- POS JavaScript integration (weight modal, device status)
- Deploy PyWebDriver to one station
- Test with actual 3nStar printer + USB/RS-232 scale

**Acceptance:** Single station prints receipts via raw ESC/POS bytes; weight reading works; status visible in Odoo.

### Phase 2: Multi-Station (Week 3)
- Deploy to 2-5 stations
- Centralized station registry UI
- FIFO print job routing across stations
- Webhook retry queue (exponential backoff)
- Multi-station monitoring dashboard
- **Cross-station prevention enforcement**

**Acceptance:** Multi-station FIFO queue works; cross-station constraints enforced; session binding working.

### Phase 3: Production Ready (Week 4+)
- Offline queue persistence (FIFO maintained during outages)
- Scale protocol auto-detection
- Monitoring alerts (Slack/Email)
- Frappe/ERPNext migration path (adapter pattern)

## Planned File Structure

```
addons/pos_hardware/              # Main Odoo module (to be created)
├── __manifest__.py               # Module metadata, dependencies
├── models/
│   ├── hardware_station.py       # Station model with session binding
│   ├── hardware_device.py        # Printer/scale devices
│   ├── webhook_log.py            # Audit trail with deduplication
│   ├── print_job.py              # FIFO queue with immutable station_id
│   └── webhook_queue.py          # Retry queue (Phase 2)
├── controllers/
│   ├── api.py                    # REST endpoints (config, status)
│   ├── webhook.py                # Webhook receivers (weight, status, error)
│   └── receipt.py                # Receipt generation endpoint
├── drivers/
│   ├── escpos_generator.py       # Raw ESC/POS byte generator (no templates)
│   └── scale_drivers/            # Scale protocol library (Phase 3)
├── views/
│   ├── hardware_station_views.xml
│   └── hardware_device_views.xml
├── static/js/
│   └── pos_hardware_client.js    # POS integration, weight modal
└── tests/
    ├── test_models.py
    ├── test_api.py
    ├── test_webhooks.py
    └── test_cross_station_prevention.py
```

## Key Development Commands

### Odoo Development
```bash
# Install pos_hardware module (when created)
./odoo-bin -c odoo.conf -d <database> -i pos_hardware

# Update module after changes
./odoo-bin -c odoo.conf -d <database> -u pos_hardware

# Run unit tests
./odoo-bin -c odoo.conf -d <test_db> --test-enable --stop-after-init -i pos_hardware

# Run specific test
./odoo-bin -c odoo.conf -d <test_db> --test-tags pos_hardware.test_cross_station_prevention
```

### PyWebDriver Management
```bash
# Start PyWebDriver service
sudo systemctl start pywebdriver

# View logs
journalctl -u pywebdriver -f

# Test station connectivity from Odoo server
curl http://192.168.1.100:8069/status

# Reload udev rules (for USB device permissions)
sudo udevadm control --reload-rules && sudo udevadm trigger
```

### Device Debugging
```bash
# List USB devices
lsusb

# List serial ports
ls -la /dev/ttyUSB*

# Test printer directly (if escpos-tools installed)
escpos-print -d /dev/ttyUSB0 < test_receipt.txt

# Test scale serial connection
cat /dev/ttyUSB1  # Monitor weight readings

# Check FIFO queue order (from Odoo database)
psql -d <database> -c "SELECT job_uuid, created_at, status FROM pos_hardware_print_job WHERE station_id=1 ORDER BY created_at ASC;"
```

### Testing Base64 Receipt Data
```bash
# Encode raw bytes for testing
echo -n "test data" | base64

# Decode to verify
echo "dGVzdCBkYXRh" | base64 -d
```

## Important Conventions

### Code Organization
- **Models:** One model per file, clear separation of concerns
- **Controllers:** Separate files for API vs webhooks
- **Drivers:** Hardware-specific logic isolated in `drivers/`
- **Tests:** Mirror source structure; test cross-station constraints explicitly

### Naming Patterns
- Models: `pos.hardware.<entity>` (e.g., `pos.hardware.station`)
- API endpoints: `/pos/api/<resource>/<station_id>/<action>`
- Webhooks: `/pos/api/webhook/<event>/<station_id>`
- Methods: `snake_case`, descriptive (e.g., `bind_session()`, `mark_printed()`)

### Security & Reliability
- **Phase 1 Auth:** None (local network trust only)
- **Deduplication:** Always check `webhook_uuid` before processing
- **Retries:** Exponential backoff for all webhooks (60s → 120s → 300s → 600s)
- **FIFO Integrity:** Database-level ordering, no in-memory queue
- **Session Binding:** Enforce at both API validation and UI level

### Error Handling
- Return `200 OK` for duplicate webhooks (idempotent)
- Return `400` for validation errors (e.g., cross-station mismatch)
- Return `404` for unknown stations/devices
- Return `503` for device offline/unreachable
- Log all errors to `pos.hardware.webhook_log`

## Testing Strategy

### Unit Tests (to be written)
- Model constraints (station-device type validation, FIFO ordering)
- Config validation (JSON parsing, device path format)
- Session binding logic (cross-station prevention)
- Receipt byte generation (ESC/POS command correctness)

### Integration Tests (to be written)
- REST API endpoints (config, status, print jobs)
- Webhook receivers (weight, status, errors)
- FIFO queue ordering under concurrent load
- **Cross-station prevention scenarios** (reject weight from wrong station)
- Webhook deduplication (UUID-based)

### Manual Testing Checklist
See [TASK.md](TASK.md) Module 1G.3 for comprehensive checklist including:
- Raw ESC/POS receipt printing on actual 3nStar hardware
- Weight reading from USB/RS-232 scales
- Multi-station concurrent operations
- Session binding and cross-station constraint enforcement
- FIFO queue ordering with 5+ jobs

## Known Limitations

| Limitation | Reason | Phase |
|------------|--------|-------|
| No API authentication | Simplifies POC; local network only | Phase 1 |
| FIFO queue only (no priority) | Simplifies implementation | All phases |
| Single session per station | Prevents cross-station transactions | All phases |
| No scale validation in Odoo | Hardware handles min/max | All phases |
| Manual station registration | No auto-discovery | Phase 1-2 |
| Receipt format is raw bytes | No template customization UI | All phases |

## Documentation References

Read these files before starting implementation:

1. **[PLANNING.md](PLANNING.md)** (~500 lines)
   - Complete system architecture with diagrams
   - All data models and relationships
   - API specifications with request/response examples
   - Deployment model and timeline
   - Security model and monitoring strategy

2. **[TASK.md](TASK.md)** (~1,250 lines)
   - Step-by-step implementation tasks for all 3 phases
   - Code snippets for each major component
   - Acceptance criteria for every task
   - Testing checklist (unit, integration, manual)
   - Risk mitigation matrix

3. **[README.md](README.md)**
   - Quick reference of confirmed requirements
   - File structure overview
   - Implementation timeline

## External Dependencies

### Odoo Instance
- Python 3.10+
- PostgreSQL 12+
- Odoo 18.0 with `point_of_sale` module
- `python-escpos>=3.0` (for raw byte generation)
- `requests` (for webhook client)

### Each Station (PyWebDriver)
- Python 3.10+
- PyWebDriver 3.0+
- `python-escpos`, `pyserial`, `hidapi`, `pyusb`
- libusb-1.0-0-dev
- udev rules for USB device permissions
- Linux (Ubuntu 20.04+) or WSL2

### Hardware
- **Printers:** 3nStar TSP100/150, Epson TM-T20II, or any ESC/POS-compatible printer
- **Scales:** USB HID or RS-232 scales (Toledo, generic ASCII/binary protocols)

## Migration Path to Frappe/ERPNext

Phase 3 includes an adapter pattern to decouple Odoo-specific code:

- `hardware_platform.py` - Abstract interface for ERP operations
- `odoo_adapter.py` - Odoo implementation
- `frappe_adapter.py` - Template for future Frappe port

Core hardware logic (drivers, webhooks, FIFO queue) will be platform-agnostic.
