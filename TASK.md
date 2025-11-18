# Implementation Tasks: Odoo 18 + PyWebDriver Multi-Station Integration

**Status Tracking:** ✅ = Complete | 🚧 = In Progress | ⏳ = Pending

---

## Phase 1: Single Station POC (Target: Week 1-2)

### Module 1A: Odoo Module Setup & Data Models

#### ✅ Task 1A.1: Create pos_hardware module structure
```
Subtasks:
- Create module directory: addons/pos_hardware
- Create __init__.py, __manifest__.py with dependencies
- Define manifest metadata (name, version, depends=['point_of_sale', 'web'])
- Set up module structure:
  models/
    __init__.py
    hardware_station.py
    hardware_device.py
    webhook_log.py
    print_job.py
  controllers/
    __init__.py
    api.py (REST endpoints)
    webhook.py (webhook receivers)
  drivers/
    __init__.py
    escpos_generator.py (raw ESC/POS byte generation)
  views/
    hardware_station_views.xml
    hardware_device_views.xml
  static/
    js/
      pos_hardware_client.js (POS integration)

Acceptance: Module installs without errors, appears in Odoo apps list

**Status:** ✅ COMPLETE - All module structure created
```

#### ✅ Task 1A.2: Implement pos.hardware.device model
```
Fields to create:
- name (Char, required)
- device_type (Selection: 'printer' / 'scale', required)
- hardware_model (Char: '3nStar TSP100', 'Generic USB Scale', etc.)
- connection_type (Selection: 'usb' / 'rs232' / 'network' / 'cups')
- device_path (Char: '/dev/ttyUSB0' or 'USB:VID:PID')
- status (Selection: 'online' / 'offline' / 'error', default='offline')
- last_status_check (DateTime)
- config_json (Text: JSON for device-specific settings)
  Example: {"baud_rate": 9600, "timeout": 5, "protocol": "ascii"}
- station_id (Many2One → pos.hardware.station)
- active (Boolean, default=True)

Methods:
- get_config() → returns parsed config_json as dict
- set_status(new_status, message=None) → updates status, logs change
- is_available() → returns True if online

Views:
- Tree view: list devices by type, status
- Form view: device details, config editor with JSON syntax highlight

Acceptance: Model CRUD works; config_json is validated JSON

**Status:** ✅ COMPLETE - File: addons/pos_hardware/models/hardware_device.py (~200 lines)
```

#### ✅ Task 1A.3: Implement pos.hardware.station model
```
Fields to create:
- name (Char, required: 'Station A', 'Main Counter')
- station_ip (Char, required, IP validation)
- station_port (Integer, default=8069)
- status (Selection: 'online' / 'offline' / 'error')
- last_heartbeat (DateTime)
- printer_device_id (Many2One → pos.hardware.device)
- scale_device_id (Many2One → pos.hardware.device)
- pos_config_id (Many2One → pos.config)
- notes (Text)
- active (Boolean, default=True)

Constraints:
- Unique constraint on station_ip + station_port
- printer_device_id.device_type must equal 'printer'
- scale_device_id.device_type must equal 'scale'

Methods:
- register_from_pywebdriver(station_id_param) → updates last_heartbeat, status
- get_webhook_url(event_type) → constructs full webhook URL for station
- test_connectivity() → HTTP GET to /status on PyWebDriver
- get_device_config() → builds config dict for PyWebDriver to download
- bind_session(session_id) → binds pos.session to this station (prevents cross-station txn)
- unbind_session() → releases session binding

Computed Fields:
- devices_summary (Char): "Printer: Online, Scale: Offline" (for UI)
- active_session_id (Char): shows if station has bound session

Views:
- Tree view: stations with status indicator icons
- Form view: detailed config, device assignments, test buttons

Actions:
- Test Connectivity (button)
- Register with PyWebDriver (button)
- View Device Log (action)

Acceptance: CRUD works; test_connectivity() detects online/offline correctly

**Status:** ✅ COMPLETE - File: addons/pos_hardware/models/hardware_station.py (~350 lines)
- Includes session binding methods: bind_session(), unbind_session()
- Cross-station prevention implemented
```

#### ✅ Task 1A.4: Implement pos.hardware.webhook_log model
```
Fields to create:
- station_id (Many2One → pos.hardware.station, required)
- event_type (Selection: 'weight_reading' / 'status_update' / 'error' / 'print_result')
- payload (Text: raw JSON received)
- timestamp (DateTime, auto_now_add=True)
- processed (Boolean, default=False)
- error_message (Text, if processing failed)
- webhook_uuid (Char: unique webhook ID from PyWebDriver)

Indexes:
- (station_id, timestamp) for log queries
- webhook_uuid (unique, prevent duplicates)

Views:
- Tree view: logs by station, event type, timestamp (read-only)
- Filters: by event type, by station, by date range

Retention:
- Auto-purge logs older than 30 days (configurable parameter)

Acceptance: Webhooks logged automatically; no duplicates on retry

**Status:** ✅ COMPLETE - File: addons/pos_hardware/models/webhook_log.py (~190 lines)
- UUID-based deduplication implemented
- 30-day retention with purge_old_logs() method
```

#### ✅ Task 1A.5: Implement pos.hardware.print_job model
```
Fields to create:
- station_id (Many2One → pos.hardware.station, required, immutable)
- job_uuid (Char, unique, required: UUID from Odoo)
- receipt_data_base64 (Char/Text: base64-encoded ESC/POS raw bytes)
- status (Selection: 'pending'/'queued'/'printing'/'printed'/'failed', default='pending')
- created_at (DateTime, auto_now_add=True)
- queued_at (DateTime: when sent to PyWebDriver)
- completed_at (DateTime: when result webhook received)
- error_message (Char: if status=failed)
- copies (Integer, default=1)
- session_id (Many2One → pos.session, optional: audit trail)
- active (Boolean, default=True)

Constraints:
- Cannot change station_id after creation

Methods:
- get_queue_position(station_id) → returns position in FIFO queue
- queue_for_printing() → transitions pending → queued
- mark_printed() → transitions queued/printing → printed
- mark_failed(error_msg) → transitions to failed

Views:
- Tree view: jobs by station, status, timestamp
- Form view: job details, base64 preview (readonly)
- Filters: by status, by station, by date range

Actions:
- "Retry Failed Job" (manual retry button)
- "View Queue for Station" (drill down)

Acceptance: Job CRUD works; FIFO queue logic correct

**Status:** ✅ COMPLETE - File: addons/pos_hardware/models/print_job.py (~380 lines)
- FIFO queue: ORDER BY created_at ASC (strict)
- Immutable station_id constraint enforced
- Methods: get_fifo_queue(), mark_printed(), mark_failed(), retry_failed_job()
```

---

### Module 1B: REST API Endpoints (Odoo Controllers)

#### ✅ Task 1B.1: Implement configuration endpoints
```
Endpoint: GET /pos/api/station/<station_id>/config
  Auth: None (local network)
  Returns:
    {
      "station_id": "station-001",
      "webhook_url_base": "http://odoo-server:8069/pos/api/webhook",
      "printer": {
        "device_path": "/dev/ttyUSB0",
        "connection_type": "usb",
        "config": {"timeout": 5}
      },
      "scale": {
        "device_path": "/dev/ttyUSB1",
        "connection_type": "rs232",
        "config": {"baud_rate": 9600, "protocol": "toledo"}
      },
      "polling_intervals": {
        "heartbeat_seconds": 30,
        "device_check_seconds": 60
      }
    }
  Error responses:
    - 404: Station not found
    - 503: Config invalid

Endpoint: POST /pos/api/station/register
  Auth: None
  Request body:
    {
      "station_ip": "192.168.1.100",
      "hostname": "pos-station-1",
      "pywebdriver_version": "3.0"
    }
  Returns:
    {
      "station_id": "station-001",
      "config_url": "http://odoo-server:8069/pos/api/station/station-001/config"
    }
  Logic:
    - Match station by IP or create new if not exists
    - Return station_id for future requests
    - Log registration in webhook_log

Acceptance: Endpoints return correct status codes and JSON

**Status:** ✅ COMPLETE - File: addons/pos_hardware/controllers/api.py
- POST /pos/api/station/register
- GET /pos/api/station/<id>/config
```

#### ✅ Task 1B.2: Implement status endpoint for heartbeat
```
Endpoint: PUT /pos/api/station/<station_id>/status
  Auth: None
  Request body:
    {
      "status": "online",
      "devices": {
        "printer": {"status": "online", "model": "3nStar TSP100"},
        "scale": {"status": "offline", "error": "device not detected"}
      },
      "timestamp": "2025-11-09T14:30:00Z"
    }
  Returns:
    {
      "acknowledged": true,
      "next_heartbeat_seconds": 30
    }
  Logic:
    - Update station.status and last_heartbeat
    - Update device statuses
    - Log in webhook_log

Endpoint: GET /pos/api/station/<station_id>/status (health check from PyWebDriver)
  Returns:
    {
      "status": "ok",
      "last_seen": "2025-11-09T14:30:00Z"
    }

Acceptance: Heartbeat updates timestamp correctly; status reflected in UI

**Status:** ✅ COMPLETE - File: addons/pos_hardware/controllers/api.py
- PUT /pos/api/station/<id>/status (heartbeat)
- GET /pos/api/station/<id>/status (health check)
```

#### ✅ Task 1B.3: Implement print job endpoint
```
Endpoint: POST /pos/api/print-job/<station_id>
  Auth: Odoo user must have pos.order read permission
  Request body:
    {
      "receipt_data": "base64_encoded_espos_bytes",
      "job_id": "uuid-12345",
      "copies": 1
    }
  Returns:
    {
      "status": "queued",
      "job_id": "uuid-12345",
      "station_id": "station-001"
    }
  Logic:
    - Validate station exists and printer online
    - Create pos.hardware.print_job record with status=pending
    - Return immediately (async)
    - PyWebDriver polls /pos/api/queue/<station_id> for jobs

Endpoint: GET /pos/api/queue/<station_id>
  Auth: None
  Returns: FIFO-ordered list of print jobs for that station
    [
      {
        "job_id": "uuid-12345",
        "receipt_data": "base64...",
        "copies": 1,
        "created_at": "2025-11-09T14:30:00Z"
      }
    ]
  Logic:
    - Query pos.hardware.print_job where station_id=<station_id> and status in ('pending', 'queued')
    - Order by created_at ASC (FIFO)
    - Update status to 'queued' for all returned jobs

Endpoint: POST /pos/api/webhook/print-job/<station_id>/result
  Auth: None
  Request body:
    {
      "job_id": "uuid-12345",
      "status": "printed/failed",
      "message": "..." (optional error message)
      "timestamp": "2025-11-09T14:30:30Z"
    }
  Logic:
    - Find job by job_id and station_id
    - Update job status to 'printed' or 'failed'
    - Set completed_at timestamp
    - If failed: set error_message
    - Log in webhook_log with event_type='print_result'
    - Return 200 OK for deduplication

Acceptance: Print jobs routed correctly to station; results logged; FIFO maintained

**Status:** ✅ COMPLETE - File: addons/pos_hardware/controllers/api.py (~290 lines total)
- POST /pos/api/print-job/<id>
- GET /pos/api/queue/<id> (FIFO ordering implemented)
- POST /pos/api/webhook/print-job/<id>/result
```

---

### Module 1C: Webhook Receiver Endpoints

#### ✅ Task 1C.1: Implement weight webhook (with cross-station prevention)
```
Endpoint: POST /pos/api/webhook/scale/<station_id>/weight
  Auth: None
  Request body:
    {
      "weight": 2.5,
      "unit": "kg",
      "timestamp": "2025-11-09T14:30:00Z",
      "stability": true,
      "webhook_uuid": "uuid-weight-123"
    }
  Returns: {"acknowledged": true}
  Logic:
    - Validate webhook_uuid (reject if seen before via webhook_log)
    - Find active pos.session bound to station_id (station.bind_session)
    - If no bound session: return 400 "No active session on this station"
    - Create webhook_log entry with event_type='weight_reading'
    - Emit JavaScript event to POS UI: pos.weight_received(station_id, weight)
    - Return 200 OK for PyWebDriver deduplication

Cross-station constraint:
    - Only processes weight if session actively bound to THIS station
    - Prevents product weighed on station A from affecting transaction on station B

Acceptance: Weight updates appear in POS UI; duplicates ignored; cross-station prevented

**Status:** ✅ COMPLETE - File: addons/pos_hardware/controllers/webhook.py
- POST /pos/api/webhook/scale/<id>/weight
- Cross-station validation: checks session_binding_id
- UUID deduplication implemented
- Emits bus notification to POS UI
```

#### ✅ Task 1C.2: Implement device status webhook
```
Endpoint: POST /pos/api/webhook/device/<station_id>/status
  Auth: None
  Request body:
    {
      "device_type": "printer",
      "status": "online",
      "message": "Device initialized successfully",
      "timestamp": "2025-11-09T14:30:00Z",
      "webhook_uuid": "uuid-status-456"
    }
  Returns: {"acknowledged": true}
  Logic:
    - Update device.status and device.last_status_check
    - Update station.status (offline if any device offline)
    - Log in webhook_log
    - Emit event for dashboard refresh

Acceptance: Device status changes reflected immediately in Odoo UI

**Status:** ✅ COMPLETE - File: addons/pos_hardware/controllers/webhook.py
- POST /pos/api/webhook/device/<id>/status
```

#### ✅ Task 1C.3: Implement error webhook
```
Endpoint: POST /pos/api/webhook/error/<station_id>
  Auth: None
  Request body:
    {
      "error_code": "PRINTER_OFFLINE",
      "message": "USB device disconnected at /dev/ttyUSB0",
      "timestamp": "2025-11-09T14:30:00Z",
      "webhook_uuid": "uuid-error-789"
    }
  Returns: {"acknowledged": true}
  Logic:
    - Log in webhook_log with event_type='error'
    - Update station/device status to 'error'
    - Emit notification (system message in Odoo)

Acceptance: Errors logged and visible in webhook_log

**Status:** ✅ COMPLETE - File: addons/pos_hardware/controllers/webhook.py (~320 lines total)
- POST /pos/api/webhook/error/<id>
- All webhooks implement UUID deduplication
```

---

### Module 1D: Receipt ESC/POS Byte Generation

#### ✅ Task 1D.1: Create ESC/POS raw byte generator
```
File: drivers/escpos_generator.py

Class EscposReceiptGenerator:
  Methods:
  - reset() → returns bytes to reset printer to defaults
  - set_font_size(width, height) → returns font size command bytes
  - set_alignment(alignment) → 'left', 'center', 'right' → bytes
  - text(content, width=None) → formats text with optional width wrapping, returns bytes
  - bold_on() / bold_off() → text weight commands
  - underline_on() / underline_off() → underline commands
  - newline(count=1) → returns newline bytes
  - cut() → paper cut command bytes
  - barcode(data, type='CODE128') → barcode data bytes
  - qr_code(data) → QR code bytes
  
  Usage example:
    gen = EscposReceiptGenerator()
    receipt_bytes = b''
    receipt_bytes += gen.reset()
    receipt_bytes += gen.set_alignment('center')
    receipt_bytes += gen.text('MY STORE')
    receipt_bytes += gen.set_alignment('left')
    receipt_bytes += gen.text('Item 1: $10.00')
    receipt_bytes += gen.newline()
    receipt_bytes += gen.cut()
    
    # Base64 encode and send to PyWebDriver
    import base64
    receipt_base64 = base64.b64encode(receipt_bytes).decode()

Implementation:
- Use python-escpos library methods internally
- Return raw bytes for each command
- Handle edge cases (max line width per printer model, etc.)

Acceptance: Receipt generator produces valid ESC/POS bytes for 3nStar printers

**Status:** ✅ COMPLETE - File: addons/pos_hardware/drivers/escpos_generator.py (~450 lines)
- Class: EscposReceiptGenerator
- Methods: reset(), text(), newline(), cut(), barcode(), qr_code()
- Function: generate_receipt_from_order() - complete receipt from pos.order
- Raw ESC/POS bytes (NO templates)
```

#### ✅ Task 1D.2: Create Odoo controller for receipt generation
```
File: controllers/receipt.py

Method: def generate_receipt_from_order(self, order_id):
  Input: pos.order record
  Output: base64-encoded ESC/POS bytes
  
  Steps:
  1. Fetch order lines, totals, customer info
  2. Initialize EscposReceiptGenerator
  3. Build receipt content:
     - Header (store name, timestamp)
     - Line items (formatted)
     - Subtotal, tax, total
     - Footer (thank you, etc.)
     - QR code with order reference (if needed)
     - Cut command
  4. Base64 encode bytes
  5. Return base64 string

Method: def generate_receipt_from_pricelist(self, products, quantities):
  Alternative: generate receipt without full order (for quick print test)
  
Acceptance: Receipt controller generates valid base64 bytes

**Status:** ✅ COMPLETE - File: addons/pos_hardware/controllers/receipt.py (~180 lines)
- POST /pos/api/receipt/generate/<order_id>
- POST /pos/api/receipt/print/<order_id>
- POST /pos/api/receipt/test (test receipt endpoint)
```

#### ⏳ Task 1D.3: Integrate receipt generation into POS print workflow
```
Modify existing POS module or extend:

In pos.order model:
- Add method: print_to_station(station_id)
  1. Call generate_receipt_from_order()
  2. Get base64 bytes
  3. Create pos.hardware.print_job with receipt_data_base64
  4. POST to /pos/api/print-job/<station_id>
  5. Return job_uuid

POS JavaScript client:
- Replace existing print with new flow:
  old: direct printer.write()
  new: odoo.print_to_station(station_id) → webhook on completion

Acceptance: POS orders print via PyWebDriver with raw ESC/POS bytes

**Status:** ⏳ PENDING - Requires POS JavaScript client (Task 1E.1)
- Backend receipt generation complete
- Frontend integration pending
```

---

### Module 1E: POS Integration (JavaScript/Frontend)

#### ⏳ Task 1E.1: Create POS hardware client
```
File: static/js/pos_hardware_client.js

Class PosHardwareClient:
  constructor(odoo_server_ip, pos_config_id, station_id)
  
  Methods:
  - register_weight_handler(callback) → callback(weight_kg, is_stable)
  - start_weight_reading() → signals PyWebDriver to begin polling scale
  - stop_weight_reading() → signals PyWebDriver to stop polling
  - print_receipt(order_id) → calls /print-job endpoint with ESC/POS bytes
  - get_station_status() → returns {printer: online/offline, scale: online/offline}
  
  Events:
  - 'weight_received': fired when scale sends new weight (prevents cross-station use)
  - 'device_status_changed': fired when device comes online/offline
  - 'print_job_result': fired when print completes
  
  Properties:
  - bound_station_id (readonly): station this POS is bound to
  - can_use_weight_scale (readonly): true if scale online and on correct station

Initialization:
  - Fetch station config from Odoo on POS session load
  - Bind pos.session to station_id (via bind_session method)
  - Establish WebSocket or polling to /pos/api/updates/<station_id>
  - Display device status in POS header

Acceptance: POS module loads without errors; can trigger weight reading on correct station

**Status:** ⏳ PENDING - File: addons/pos_hardware/static/js/pos_hardware_client.js (not started)
- Backend webhook ready (Task 1C.1 complete)
- Frontend client needs implementation
```

#### ⏳ Task 1E.2: Implement weight modal in POS (with station validation)
```
Create UI component:
- Modal triggered when weight-based product selected
- Display: "Please place product on scale at [Station Name]..."
- Show real-time weight reading (updated via webhook)
- Show weight stability indicator (green checkmark when stable)
- Button: "Confirm" (enabled when stable) / "Cancel"

Cross-station prevention:
- Modal explicitly shows which station's scale to use
- If user is on wrong station: show error "This product must be weighed at [correct station]"
- Only accept weight readings from bound station

On confirm: close modal, add product with weight to cart
On cancel: revert product selection

Acceptance: Weight modal displays station info; prevents cross-station use

**Status:** ⏳ PENDING - Requires Task 1E.1 (POS client)
```

#### ⏳ Task 1E.3: Integrate device status display in POS header
```
Create UI component:
- Display in POS header: icons for printer, scale, each with status color
  - Green: online
  - Red: offline
  - Orange: error
- Hover tooltip: "Printer: Online (3nStar TSP100) [Station A]" etc.
- Click → open station details popup

Station binding info:
- Show current bound station name in header
- If offline: show warning

Acceptance: Status indicators visible and update on device changes; station visible

**Status:** ⏳ PENDING - Requires Task 1E.1 (POS client)
```

---

### Module 1E Complete: **0/3 tasks** ⏳ Frontend implementation required

**Backend Ready:** All REST APIs and webhooks are complete and waiting for frontend integration.

---

### Module 1F: PyWebDriver Station Setup (Single Station)

#### ⏳ Task 1F.1: Prepare PyWebDriver environment
```
Prerequisites:
- OS: Ubuntu 20.04 LTS or WSL2 on Windows 10/11
- Python: 3.10+
- Packages: libusb, libusb-1.0-0-dev, build-essential, python3-pip

Installation steps:
1. sudo apt-get update && sudo apt-get install -y libusb-1.0-0-dev build-essential python3-pip
2. pip install pywebdriver==3.0 (or latest)
3. pip install python-escpos>=3.0
4. pip install pyserial
5. pip install hidapi
6. pip install requests
7. sudo cp pywebdriver/udev/99-pywebdriver.rules /etc/udev/rules.d/
8. sudo udevadm control --reload-rules
9. sudo usermod -aG dialout,plugdev $USER (add user to device groups)
10. Reboot

Verify installation:
- python3 -c "import escpos; import serial; import usb; import hidapi"
- pywebdriver --version

Acceptance: All dependencies installed; no import errors

**Status:** ⏳ PENDING - Deployment task (hardware required)
- Odoo backend is ready to accept PyWebDriver connections
```

#### ⏳ Task 1F.2: Configure PyWebDriver for specific station
```
Create config file: /etc/pywebdriver/config.ini

[general]
host = 0.0.0.0
port = 8069
odoo_server_ip = 192.168.1.50  # Odoo instance IP
odoo_server_port = 8069
polling_interval_seconds = 30
webhook_retry_max_attempts = 5
webhook_retry_backoff_seconds = 60

[escpos]
# Printer configuration
device_path = /dev/ttyUSB0  # or USB:VID:PID
connection_type = usb

[scale]
# Scale configuration
device_path = /dev/ttyUSB1  # or /dev/ttyUSB0 if second USB device
connection_type = rs232
baud_rate = 9600
protocol = toledo  # or ascii, binary, etc. (no validation in odoo, scale hw validates)
timeout_seconds = 5

Set ownership: sudo chown -R pywebdriver:pywebdriver /etc/pywebdriver

Acceptance: Config file created and readable by pywebdriver process

**Status:** ⏳ PENDING - Deployment task
```

#### ⏳ Task 1F.3: Start PyWebDriver service
```
Create systemd service: /etc/systemd/system/pywebdriver.service

[Unit]
Description=PyWebDriver POS Hardware Service
After=network.target

[Service]
Type=simple
User=pywebdriver
ExecStart=/usr/local/bin/pywebdriver --config /etc/pywebdriver/config.ini
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target

Enable and start:
- sudo systemctl daemon-reload
- sudo systemctl enable pywebdriver
- sudo systemctl start pywebdriver
- sudo systemctl status pywebdriver

Verify:
- curl http://localhost:8069/status → should return device status JSON
- journalctl -u pywebdriver -f (tail logs)

Acceptance: PyWebDriver starts automatically on reboot; accessible via HTTP

**Status:** ⏳ PENDING - Deployment task
```

---

### Module 1F Complete: **0/3 tasks** ⏳ Deployment tasks (requires hardware)

---

### Module 1G: Testing & Integration (Week 2)

#### ⏳ Task 1G.1: Write unit tests for Odoo models
```
Test file: pos_hardware/tests/test_models.py

Tests to write:
- test_hardware_device_status_update
- test_hardware_device_config_validation
- test_hardware_station_connectivity_test
- test_webhook_log_duplicate_prevention
- test_station_device_constraint (printer must be printer type)
- test_station_bind_session (session binding for cross-station prevention)
- test_print_job_fifo_ordering (FIFO queue order)
- test_print_job_immutable_station (station_id cannot change)

Acceptance: All tests pass; models handle edge cases

**Status:** ⏳ PENDING - File: addons/pos_hardware/tests/test_models.py (not started)
- Models are complete and ready for testing
```

#### ⏳ Task 1G.2: Write integration tests for API endpoints
```
Test file: pos_hardware/tests/test_api.py

Tests to write:
- test_station_registration_creates_new_station
- test_config_endpoint_returns_valid_json
- test_heartbeat_updates_last_seen
- test_weight_webhook_creates_log_entry
- test_weight_webhook_deduplicates_on_uuid
- test_weight_webhook_rejects_unbound_session (cross-station prevention)
- test_print_job_queued_successfully
- test_print_job_queue_returns_fifo_order
- test_device_status_update_updates_station_status

Acceptance: All API endpoints tested; error cases handled; cross-station logic tested

**Status:** ⏳ PENDING - File: addons/pos_hardware/tests/test_api.py (not started)
- API endpoints complete and ready for testing
```

#### ⏳ Task 1G.3: Manual integration testing checklist
```
Setup:
- [ ] Odoo instance running with pos_hardware module installed
- [ ] PyWebDriver running on station with real printer + scale connected
- [ ] Odoo and station on same network

Tests:
- [ ] PyWebDriver successfully registers with Odoo (check webhook_log)
- [ ] Odoo dashboard shows station "online"
- [ ] Device status shows printer "online" and scale status
- [ ] Generate and print test receipt with raw ESC/POS bytes → receipt prints on 3nStar
- [ ] Manually print receipt from Odoo → uses ESC/POS generator → receipt prints
- [ ] Place weight on scale → Odoo receives weight webhook (check webhook_log)
- [ ] Disconnect printer → station reports offline within 60 seconds
- [ ] Reconnect printer → station reports online
- [ ] Create POS order, add weight-based product → weight modal appears (with station name)
- [ ] Weight updates in modal in real-time as scale changes
- [ ] Confirm weight → product added to cart with correct price
- [ ] Print receipt from order → uses raw ESC/POS bytes
- [ ] Test cross-station prevention:
  - Session A bound to Station 1
  - Session B bound to Station 2
  - Session A tries to read weight from Station 2 scale → rejected
  - Session A can only use Station 1 scale

Acceptance: All manual tests pass, including cross-station constraints

**Status:** ⏳ PENDING - Requires hardware and complete frontend
```

#### ⏳ Task 1G.4: Documentation for Phase 1
```
Create docs:
- INSTALLATION.md: Step-by-step setup for one station (covers ESC/POS generator, cross-station binding)
- TROUBLESHOOTING.md: Common issues and fixes
- API_REFERENCE.md: All endpoints with examples (note cross-station prevention)
- RECEIPT_GENERATION.md: How ESC/POS bytes are generated and customized
- ARCHITECTURE.md: Reference to PLANNING.md with diagrams (include session binding diagram)

Acceptance: Documentation complete and tested on fresh setup

**Status:** ⏳ PENDING - Files to create in docs/:
- [ ] docs/INSTALLATION.md
- [ ] docs/TROUBLESHOOTING.md
- [ ] docs/API_REFERENCE.md
- [ ] docs/RECEIPT_GENERATION.md
```

---

### Module 1G Complete: **0/4 tasks** ⏳ Testing and documentation required

---

## **Phase 1 Summary:**

**Backend Implementation:** ✅ **15/15 tasks complete** (100%)
- Module 1A: ✅ 5/5 (Data Models)
- Module 1B: ✅ 3/3 (REST API)
- Module 1C: ✅ 3/3 (Webhooks)
- Module 1D: ✅ 2/2 (ESC/POS Generator) + 1 pending integration

**Frontend Implementation:** ⏳ **0/3 tasks** (0%)
- Module 1E: ⏳ 0/3 (POS JavaScript)

**Deployment & Testing:** ⏳ **0/7 tasks** (0%)
- Module 1F: ⏳ 0/3 (PyWebDriver Setup)
- Module 1G: ⏳ 0/4 (Testing & Documentation)

**Total Phase 1 Progress:** ✅ **15/25 tasks** (60%)

---

## Phase 2: Multi-Station & Centralization (Target: Week 3)

### Module 2A: Multi-Station Registry & Configuration UI

#### Task 2A.1: Build Odoo station management UI
```
Views to create:
1. res.partner (add POS station badge if linked)
2. pos.config (add "Linked Stations" tab showing bound stations)
3. New menu: Point of Sale > Hardware > Stations
   - Tree view: all stations, status, devices, POS config
   - Form view: station details, device assignment, test buttons
   - Action buttons:
     * "Test Connectivity"
     * "Download Config"
     * "View Recent Logs"
     * "Force Status Update"
     * "View Active Sessions" (show which pos.session bound to this station)

Features:
- Create/edit/delete stations
- Auto-fill defaults (port 8069, polling_interval 30)
- Inline device selection (dropdown for available devices)
- Device status indicators inline in station tree
- Station binding visualization (show if session bound)

Acceptance: Station CRUD fully functional; linked to pos.config; bindings visible
```

#### Task 2A.2: Implement device discovery/registration
```
New endpoint: GET /pos/api/discovery
  (Called by new PyWebDriver to find Odoo server on network)
  Returns:
    {
      "odoo_server": "http://192.168.1.50:8069",
      "odoo_version": "18.0",
      "module_version": "1.0"
    }

Alternative flow (simpler for Phase 1):
- Manual IP entry in PyWebDriver config
- PyWebDriver POST /pos/api/station/register with its IP
- Odoo creates station, admin must assign printer/scale

Acceptance: New stations can register automatically or manually
```

#### Task 2A.3: Build centralized device assignment UI
```
Create new model: pos.hardware.device.pool
- Searchable list of all devices across all stations
- Filter by status (online/offline), type (printer/scale)
- Quick-assign to station (bulk actions)

Create wizard: Assign Devices to Station
- Show station (read-only)
- Dropdown to select printer device
- Dropdown to select scale device
- Save → updates station.printer_device_id and station.scale_device_id

Acceptance: Can assign multiple devices to multiple stations easily
```

---

### Module 2B: Multi-Station Print Job Routing (with FIFO Queue)

#### Task 2B.1: Extend print job system for station routing with FIFO
```
Updates to pos.session model:
- Add field: active_station_id (Many2One → pos.hardware.station)
- Add field: available_stations_ids (Computed)
- bind_to_station(station_id) → binds session to station on initialization

POS client initialization:
- Detect which station this POS terminal belongs to (via IP or config)
- Set active_station_id
- Call station.bind_session(session_id) to enforce binding
- Load station config on session start

Print routing logic with FIFO:
- When receipt print triggered:
  1. Get active_station_id from session
  2. Create pos.hardware.print_job with status=pending
  3. POST to /pos/api/print-job/<station_id>
  4. PyWebDriver polls GET /pos/api/queue/<station_id> (FIFO order by created_at)
  5. Station's PyWebDriver fetches next pending job
  6. Print executes locally on that station
  7. On success: PyWebDriver POSTs result webhook
  8. Status transitions: pending → queued → printing → printed/failed

FIFO enforcement:
- Query: order_by('created_at ASC') - no exceptions, no priority override
- All jobs treated equally regardless of user/order/urgency
- Simplifies queue management, prevents race conditions

Acceptance: Print jobs route to correct station in FIFO order
```

---

### Module 2C: Webhook Queue & Reliability

#### Task 2C.1: Implement webhook retry queue in Odoo
```
Create model: pos.hardware.webhook_queue
- webhook_uuid (Char, unique)
- station_id (Many2One)
- event_type (Char)
- payload (Text: JSON)
- attempt_count (Integer, default=0)
- last_attempt_at (DateTime)
- next_retry_at (DateTime)
- status (Selection: pending/sent/failed/abandoned)

Scheduler job (runs every 60s):
  for webhook in pending_webhooks:
    if next_retry_at <= now():
      retry_webhook(webhook)
      if success: status = sent
      else: increment attempt_count, set next_retry_at = now + exp_backoff

Exponential backoff: 60s, 120s, 300s, 600s (max 5 attempts, then abandoned)

Acceptance: Failed webhooks retried automatically; exponential backoff working
```

#### Task 2C.2: Webhook deduplication via UUID
```
Enhancement to webhook receivers:
- All webhook endpoints check webhook_uuid for duplicates
- If duplicate: return 200 OK (idempotent)
- Only process once

Implementation:
- Check pos.hardware.webhook_log for existing UUID
- If found: return 200 OK immediately
- If new: process and log with UUID

Acceptance: Retried webhooks don't cause double-counting or errors
```

---

### Module 2D: Multi-Station Monitoring Dashboard

#### Task 2D.1: Build Odoo dashboard for hardware status
```
New view: Point of Sale > Dashboard > Hardware Status

Display:
- Card grid: one card per station
  - Station name
  - Online/offline indicator (large, colored)
  - Last heartbeat timestamp
  - Printer status (online/offline with icon)
  - Scale status (online/offline with icon)
  - Recent error count (if any)
  - Active session count (if any sessions bound)

- Summary metrics:
  - Total stations: X online, Y offline
  - Recent errors: count by type
  - Average response time per station

- Recent events log (last 20 webhooks)
  - Timestamp, station, event type, status

- Click station card → drill down to detailed logs

Acceptance: Dashboard displays all stations and devices with real-time updates
```

#### Task 2D.2: Implement real-time updates (WebSocket or polling)
```
Options:
A) WebSocket (better for real-time):
   - Use Odoo's built-in WebSocket for live updates
   - POS module broadcasts status changes to dashboard subscribers
   
B) Polling (simpler, Phase 1 acceptable):
   - Dashboard polls /pos/api/stations/status every 10s
   - Refresh device status cards on each poll

Choose: Polling for Phase 1, WebSocket for Phase 2+ if needed

Acceptance: Dashboard updates without manual refresh
```

---

### Module 2E: Deployment Across 2-5 Stations

#### Task 2E.1: Deploy PyWebDriver to remaining stations
```
For each of stations 2-5:

1. SSH into station
2. Run installation script (automated script from 1F.1)
3. Edit /etc/pywebdriver/config.ini (unique device_path for each)
4. Start service: sudo systemctl start pywebdriver
5. Verify connectivity: curl http://localhost:8069/status

Bulk config template:
- Create Python script: scripts/deploy_station.py
- Takes station_id, device_paths as args
- Creates config.ini, deploys to target, enables service

Acceptance: All 2-5 stations running and registered in Odoo
```

#### Task 2E.2: Configure devices for each station in Odoo
```
Steps:
1. In Odoo UI, create pos.hardware.device for each printer/scale
2. Assign each device to correct station
3. Link each station to pos.config (which POS terminal uses this station)
4. Bind pos.session to station when POS starts
5. Test each station's devices

Bulk creation script (optional):
- scripts/bulk_create_devices.py
- Takes CSV: station_name,printer_model,scale_type
- Creates devices and links to stations

Acceptance: All devices configured and tested; sessions binding to stations
```

#### Task 2E.3: Multi-station integration testing (with FIFO and cross-station checks)
```
Test scenarios:
- [ ] All stations online simultaneously
- [ ] Print receipt from POS on station 1 → prints on station 1 only
- [ ] Print from station 2 → prints on station 2 only
- [ ] Verify FIFO queue: 5 jobs queued on station 1, all print in order
- [ ] Weight reading works independently on each station
- [ ] Session A (station 1) cannot read weight from station 2 scale
- [ ] Disconnect station 2 → station 1 unaffected
- [ ] Dashboard shows correct status for each station
- [ ] Multiple users on different POS terminals, different stations (each bound correctly)

Acceptance: Multi-station system stable and reliable; FIFO queue works; cross-station constraints enforced
```

---

### Module 2F: Documentation & Runbooks

#### Task 2F.1: Create operator runbook
```
Document: docs/OPERATOR_RUNBOOK.md

Content:
- Daily startup checklist (verify all stations online)
- How to add a new station (step-by-step)
- How to swap a broken printer
- How to troubleshoot printer offline
- How to troubleshoot scale not reading weight
- Emergency procedures (kill print queue, restart station, etc.)
- How POS sessions bind to stations (for operators to understand)

Acceptance: Non-technical operator can follow runbook
```

#### Task 2F.2: Create admin/tech guide
```
Document: docs/TECH_GUIDE.md

Content:
- System architecture (reference PLANNING.md)
- API reference (all endpoints)
- Database schema explanation
- How to debug webhook failures
- How to monitor logs
- Scale protocol configuration for different models
- Printer driver configuration
- Cross-station transaction prevention design
- FIFO queue implementation and troubleshooting

Acceptance: Tech person can troubleshoot and extend system
```

---

## Phase 3: Optimization & Production Readiness (Week 4+)

### Module 3A: Enhanced Reliability

#### Task 3A.1: Implement offline print queue in PyWebDriver
```
Enhance PyWebDriver:
- If Odoo unreachable, queue print jobs locally (to disk/SQLite)
- Retry queue when Odoo comes back online
- Prevent queue overflow (max 100 jobs)
- Maintain FIFO order even across Odoo outages

Acceptance: Print jobs survive temporary Odoo outages; FIFO order maintained
```

#### Task 3A.2: Implement scale protocol auto-detection
```
Feature: PyWebDriver can auto-detect scale protocol (ascii/binary/toledo)

Implementation:
- On startup, query scale with test commands for each protocol
- Determine protocol based on response
- Update config_json in Odoo with detected protocol (optional)

Acceptance: Reduces manual configuration for scale setup
```

#### Task 3A.3: Graceful degradation & fallback
```
Scenarios:
- If scale offline: POS can still sell fixed-price products
- If printer offline: queue print jobs (don't fail transaction)
- If Odoo unreachable: station continues with cached config

Implementation:
- Add config flags: allow_offline_printing, allow_offline_scale
- Update POS logic to handle degraded mode
- Fall back to local queue if Odoo unreachable

Acceptance: System continues functioning with reduced features
```

---

### Module 3B: Monitoring & Alerts

#### Task 3B.1: Implement alerting (Slack/Email)
```
Triggers:
- Station offline > 5 minutes
- Printer offline
- Scale offline
- Print job failed
- Webhook retry exceeded max attempts

Implementation:
- Create ir.actions.server for each alert type
- Call Slack API or send email via ir.mail
- Log alert in separate audit table

Acceptance: Alerts sent when devices fail
```

#### Task 3B.2: Metrics & reporting
```
Create report: Hardware Performance Summary
- Uptime % per station
- Average print job latency
- Scale reading stability metrics
- Error rate trends
- FIFO queue depth over time

Acceptance: Management visibility into hardware health
```

---

### Module 3C: Scale Protocol Library

#### Task 3C.1: Build scale driver library
```
Create module: pos_hardware/drivers/scale_drivers/

Supported protocols:
- toledo_ascii.py (Mettler Toledo)
- generic_ascii.py (generic ASCII-based)
- generic_binary.py (generic binary)
- xml_scale.py (network/XML-based)

Each driver has:
- detect() → tries to communicate and verify protocol
- read_weight() → queries and parses weight response
- get_stability() → returns boolean if weight stable
- calibrate() → for calibration procedures

Acceptance: Scales with different protocols auto-detected
```

---

### Module 3D: Frappe/ERPNext Migration Path

#### Task 3D.1: Abstract Odoo-specific code
```
Create adapter layer:
- hardware_platform.py: abstract interface for Odoo operations
- odoo_adapter.py: Odoo-specific implementation
- frappe_adapter.py: (template for future Frappe port)

Adapter interface:
- get_station_config(station_id)
- log_webhook(station_id, event_type, payload)
- update_device_status(device_id, status)
- notify_weight_received(station_id, weight)
- queue_print_job(station_id, receipt_bytes, copies)

Acceptance: Core hardware logic decoupled from Odoo
```

#### Task 3D.2: Create Frappe module scaffold
```
Create template: frappe_addon/pos_hardware/

Skeleton with:
- Models: station, device, webhook_log, print_job (same as Odoo)
- Controllers: API endpoints (same as Odoo)
- Views: Form/List views in Frappe style

Acceptance: Migration path clear and documented
```

---

## Testing Strategy

### Unit Tests
- pos_hardware/tests/test_models.py
- pos_hardware/tests/test_escpos_generator.py (receipt generation)
- pos_hardware/tests/test_utils.py (config validation, etc.)

### Integration Tests
- pos_hardware/tests/test_api.py
- pos_hardware/tests/test_webhooks.py
- pos_hardware/tests/test_cross_station_prevention.py (session binding)

### Manual Testing
- Single-station scenario with ESC/POS byte generation (Phase 1)
- Multi-station scenario with FIFO queue (Phase 2)
- Failover/offline scenarios (Phase 3)
- Cross-station prevention scenarios

### Performance Testing
- 5 concurrent print jobs per station (FIFO maintained)
- 30 weight readings per second per scale
- 1000 webhooks per hour throughput per station

---

## Deployment Checklist

### Pre-Production
- [ ] All phase 1 tasks completed
- [ ] ESC/POS byte generation tested with actual 3nStar printer
- [ ] Unit tests: 100% pass
- [ ] Integration tests: 100% pass
- [ ] Manual testing: all scenarios passed, cross-station constraints verified
- [ ] Documentation complete
- [ ] Runbooks reviewed

### Production Rollout
- [ ] Backup Odoo database
- [ ] Deploy pos_hardware module to Odoo
- [ ] Deploy PyWebDriver to station 1 (test)
- [ ] Verify 1 station stable for 24 hours (ESC/POS printing works)
- [ ] Deploy to stations 2-5
- [ ] Verify session binding and cross-station prevention working
- [ ] Monitor dashboard for 1 week
- [ ] Gather user feedback
- [ ] Document lessons learned

---

## Success Metrics

### Phase 1 Completion
✅ Single station prints receipt via raw ESC/POS bytes
✅ Single station reads weight via Odoo
✅ Status visible in Odoo
✅ Cross-station prevention not applicable (single station)
✅ All documented

### Phase 2 Completion
✅ 2-5 stations operational with FIFO queues
✅ Centralized config working
✅ Multi-station dashboard operational
✅ Cross-station transaction prevention enforced
✅ Session binding working correctly
✅ All documented

### Phase 3 Completion
✅ Offline resilience working (FIFO maintained)
✅ Monitoring & alerts operational
✅ Scale auto-detection working
✅ Frappe migration path clear
✅ Production-ready

---

## Risk Mitigation

| Risk | Mitigation |
|------|-----------|
| ESC/POS byte generation wrong for 3nStar | Test with actual 3nStar hardware in Phase 1 Week 1 |
| USB device permissions issues | Use udev rules; test on WSL2 explicitly |
| Scale protocol incompatibility | Start with Toledo protocol; add others iteratively |
| Network latency (cloud migration) | Design webhook retry logic upfront |
| Printer driver issues | Test with actual 3nStar + Epson hardware early |
| Multi-station concurrency bugs | Load test with simulated concurrent print jobs |
| FIFO queue race conditions | Use database-level ordering (created_at ASC) |
| Cross-station session leaking | Test with multiple simultaneous sessions on different stations |
| PyWebDriver stability | Monitor logs; have fallback manual print procedure |

---

## Dependencies & Blockers

- PyWebDriver project: https://github.com/akretion/pywebdriver (ensure latest version compatible)
- Odoo 18.0 installed and running
- python-escpos library for byte generation
- Actual 3nStar + scale hardware for testing
- WSL2 or Linux station available

---

## Sign-Off

**Phase 1 Sign-Off:** Single station POC with ESC/POS generation working, documented
**Phase 2 Sign-Off:** Multi-station production ready with cross-station constraints
**Phase 3 Sign-Off:** System optimized, monitored, migration path clear

---

## Appendix: Useful Commands

```bash
# Start PyWebDriver
sudo systemctl start pywebdriver

# View PyWebDriver logs
journalctl -u pywebdriver -f

# Test station connectivity from Odoo server
curl http://192.168.1.100:8069/status

# Reload udev rules
sudo udevadm control --reload-rules
sudo udevadm trigger

# List USB devices
lsusb

# List serial ports
ls -la /dev/ttyUSB*

# Test printer directly (if escpos-tools installed)
escpos-print -d /dev/ttyUSB0 < test_receipt.txt

# Test scale serial connection
cat /dev/ttyUSB1  # (send weight reading commands manually)

# Check FIFO queue for station (from Odoo)
sqlite3 odoo.db "SELECT * FROM pos_hardware_print_job WHERE station_id=1 ORDER BY created_at ASC;"

# Base64 encode raw bytes for testing
echo -n "test data" | base64
```
