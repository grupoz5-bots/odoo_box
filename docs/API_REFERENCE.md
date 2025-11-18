# API Reference - POS Hardware Integration

Complete REST API and Webhook specification for the `pos_hardware` module.

## Table of Contents

1. [API Overview](#api-overview)
2. [Authentication](#authentication)
3. [Configuration Endpoints](#configuration-endpoints)
4. [Print Queue Endpoints](#print-queue-endpoints)
5. [Receipt Generation Endpoints](#receipt-generation-endpoints)
6. [Webhook Endpoints](#webhook-endpoints)
7. [Data Models](#data-models)
8. [Error Codes](#error-codes)

---

## API Overview

**Base URL:** `http://<odoo-server>:8069/pos/api/`

**Content-Type:** `application/json` (for JSON endpoints) or `application/x-www-form-urlencoded` (for HTTP endpoints)

**Protocol:** REST over HTTP/HTTPS

**Response Format:** JSON for all endpoints

### Endpoint Types

| Type | Auth | Purpose |
|------|------|---------|
| Configuration | `auth='public'` | Station registration, config download, heartbeat |
| Print Queue | `auth='public'` | FIFO queue polling (PyWebDriver) |
| Print Jobs | `auth='user'` | Create print jobs (POS) |
| Receipts | `auth='user'` | Generate/print receipts (POS) |
| Webhooks | `auth='public'` | Event callbacks (PyWebDriver → Odoo) |

---

## Authentication

### Phase 1: No Authentication

All `auth='public'` endpoints require no authentication (local network trust).

**Usage:**
```bash
curl http://odoo:8069/pos/api/station/1/config
# No auth header needed
```

### Authenticated Endpoints (`auth='user'`)

Require Odoo session authentication:

**Via Browser Session:**
```javascript
// Automatically authenticated when called from Odoo POS UI
await this.orm.call('pos.hardware.receipt', 'print_receipt', ...)
```

**Via Basic Auth (for testing):**
```bash
curl -u admin:admin \
  http://odoo:8069/pos/api/receipt/print/123 \
  -H "Content-Type: application/json" \
  -d '{"station_id": 1}'
```

### Future: API Key Authentication (Phase 2)

```bash
curl -H "X-API-Key: your-station-api-key" \
  http://odoo:8069/pos/api/queue/1
```

---

## Configuration Endpoints

### POST /pos/api/station/register

Register or identify a PyWebDriver station on startup.

**Authentication:** None (`auth='public'`)

**Request:**
```json
{
  "station_ip": "192.168.1.100",
  "hostname": "pos-station-1",
  "pywebdriver_version": "3.0"
}
```

**Response (Success):**
```json
{
  "success": true,
  "station_id": 1,
  "station_name": "Station A",
  "config_url": "http://odoo:8069/pos/api/station/1/config",
  "message": "Station registered successfully (PyWebDriver 3.0)"
}
```

**Response (Error):**
```json
{
  "success": false,
  "message": "Missing station_ip parameter"
}
```

**Behavior:**
- If station with `station_ip` exists: Updates `last_heartbeat`, sets status to `online`
- If station doesn't exist: Auto-creates new station record

**cURL Example:**
```bash
curl -X POST http://odoo:8069/pos/api/station/register \
  -H "Content-Type: application/json" \
  -d '{
    "station_ip": "192.168.1.100",
    "hostname": "pos-station-1",
    "pywebdriver_version": "3.0"
  }'
```

---

### GET /pos/api/station/<station_id>/config

Download device configuration for a station.

**Authentication:** None (`auth='public'`)

**Parameters:**
- `station_id` (int, path): Station ID

**Response (Success):**
```json
{
  "station_id": 1,
  "station_name": "Station A",
  "webhook_url_base": "http://odoo:8069/pos/api/webhook",
  "printer": {
    "device_id": 5,
    "device_type": "printer",
    "connection_type": "usb",
    "device_path": "/dev/usb/lp0",
    "config": {
      "interface": "usb",
      "vendor_id": "0x0519",
      "product_id": "0x0001",
      "timeout": 5000
    }
  },
  "scale": {
    "device_id": 6,
    "device_type": "scale",
    "connection_type": "serial",
    "device_path": "/dev/ttyUSB0",
    "config": {
      "baudrate": 9600,
      "bytesize": 8,
      "parity": "N",
      "stopbits": 1,
      "protocol": "toledo"
    }
  },
  "polling_intervals": {
    "heartbeat_seconds": 30,
    "queue_poll_seconds": 5,
    "scale_poll_seconds": 0.5
  }
}
```

**Response (404):**
```json
{
  "error": true,
  "message": "Station 99 not found"
}
```

**cURL Example:**
```bash
curl http://odoo:8069/pos/api/station/1/config
```

---

### PUT /pos/api/station/<station_id>/status

Update station status (heartbeat). Called by PyWebDriver periodically.

**Authentication:** None (`auth='public'`)

**Parameters:**
- `station_id` (int, path): Station ID

**Request:**
```json
{
  "status": "online",
  "devices": {
    "printer": {
      "status": "online",
      "model": "3nStar TSP100"
    },
    "scale": {
      "status": "offline",
      "error": "device not detected"
    }
  },
  "timestamp": "2025-11-18T14:30:00Z"
}
```

**Response (Success):**
```json
{
  "acknowledged": true,
  "next_heartbeat_seconds": 30,
  "message": "Status updated successfully"
}
```

**Response (404):**
```json
{
  "acknowledged": false,
  "message": "Station 99 not found"
}
```

**Behavior:**
- Updates `station.last_heartbeat` to current time
- Sets `station.status` to `online`
- Updates device statuses if provided

**cURL Example:**
```bash
curl -X PUT http://odoo:8069/pos/api/station/1/status \
  -H "Content-Type: application/json" \
  -d '{
    "status": "online",
    "devices": {
      "printer": {"status": "online"}
    }
  }'
```

---

### GET /pos/api/station/<station_id>/status

Health check endpoint (simple status query).

**Authentication:** None (`auth='public'`)

**Parameters:**
- `station_id` (int, path): Station ID

**Response (Success):**
```json
{
  "status": "ok",
  "station_id": 1,
  "station_name": "Station A",
  "last_seen": "2025-11-18T14:30:00Z",
  "station_status": "online"
}
```

**Response (404):**
```json
{
  "error": true,
  "message": "Station 99 not found"
}
```

**cURL Example:**
```bash
curl http://odoo:8069/pos/api/station/1/status
```

---

## Print Queue Endpoints

### GET /pos/api/queue/<station_id>

Get pending print jobs in FIFO order. PyWebDriver polls this endpoint.

**Authentication:** None (`auth='public'`)

**Parameters:**
- `station_id` (int, path): Station ID
- `limit` (int, query, optional): Max jobs to return (default: 10)

**Response (Success):**
```json
[
  {
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "receipt_data": "G1tAG1thhG1tLRtbMDB0ZXN0...",  // Base64-encoded ESC/POS bytes
    "copies": 1,
    "created_at": "2025-11-18T14:30:00Z"
  },
  {
    "job_id": "550e8400-e29b-41d4-a716-446655440001",
    "receipt_data": "G1tAG1thhG1tLRtbMDB0ZXN0...",
    "copies": 2,
    "created_at": "2025-11-18T14:30:05Z"
  }
]
```

**Response (Empty Queue):**
```json
[]
```

**Response (404):**
```json
{
  "error": true,
  "message": "Station 99 not found"
}
```

**Behavior:**
- Returns jobs in strict **FIFO order** (ORDER BY created_at ASC)
- Automatically moves jobs from `pending` to `queued` status
- Excludes completed jobs (`printed` or `failed`)

**cURL Example:**
```bash
# Get first 5 jobs
curl http://odoo:8069/pos/api/queue/1?limit=5
```

---

### POST /pos/api/print-job/<station_id>

Create a new print job (low-level API, not typically used by POS).

**Authentication:** Odoo user (`auth='user'`)

**Parameters:**
- `station_id` (int, path): Station ID

**Request:**
```json
{
  "receipt_data": "G1tAG1thhG1tLRtbMDB0ZXN0...",  // Base64-encoded ESC/POS bytes
  "job_id": "optional-custom-uuid",  // Optional, auto-generated if not provided
  "copies": 1
}
```

**Response (Success):**
```json
{
  "success": true,
  "status": "queued",
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "station_id": 1,
  "station_name": "Station A"
}
```

**Response (Error - No Printer):**
```json
{
  "success": false,
  "message": "Station Station A has no printer assigned"
}
```

**Response (Error - Printer Offline):**
```json
{
  "success": false,
  "message": "Printer is offline at station Station A"
}
```

**cURL Example:**
```bash
curl -X POST http://odoo:8069/pos/api/print-job/1 \
  -u admin:admin \
  -H "Content-Type: application/json" \
  -d '{
    "receipt_data": "G1tAG1thhG1tLRtbMDB0ZXN0...",
    "copies": 1
  }'
```

---

## Receipt Generation Endpoints

### POST /pos/api/receipt/generate/<order_id>

Generate raw ESC/POS receipt bytes from a POS order.

**Authentication:** Odoo user (`auth='user'`)

**Parameters:**
- `order_id` (int, path): pos.order ID

**Request:** Empty (all data comes from order record)

**Response (Success):**
```json
{
  "success": true,
  "receipt_data_base64": "G1tAG1thhG1tLRtbMDB0ZXN0...",
  "order_name": "Order/12345",
  "byte_count": 1024
}
```

**Response (404):**
```json
{
  "success": false,
  "message": "Order 99 not found"
}
```

**Response (Error):**
```json
{
  "success": false,
  "message": "Receipt generation failed: <error details>"
}
```

**cURL Example:**
```bash
curl -X POST http://odoo:8069/pos/api/receipt/generate/123 \
  -u admin:admin \
  -H "Content-Type: application/json"
```

---

### POST /pos/api/receipt/print/<order_id>

Generate receipt and send to station's print queue.

**Authentication:** Odoo user (`auth='user'`)

**Parameters:**
- `order_id` (int, path): pos.order ID

**Request:**
```json
{
  "station_id": 1,  // Optional: specific station, otherwise uses order's session station
  "copies": 1       // Optional: default 1
}
```

**Response (Success):**
```json
{
  "success": true,
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "station_id": 1,
  "station_name": "Station A",
  "order_name": "Order/12345"
}
```

**Response (Error - No Station):**
```json
{
  "success": false,
  "message": "No station found for this order"
}
```

**Behavior:**
1. Generates raw ESC/POS bytes from order
2. Base64-encodes bytes
3. Creates print job in FIFO queue
4. Returns job_id for tracking

**cURL Example:**
```bash
curl -X POST http://odoo:8069/pos/api/receipt/print/123 \
  -u admin:admin \
  -H "Content-Type: application/json" \
  -d '{
    "station_id": 1,
    "copies": 2
  }'
```

---

### POST /pos/api/receipt/test

Print a test receipt to verify printer.

**Authentication:** Odoo user (`auth='user'`)

**Request:**
```json
{
  "station_id": 1
}
```

**Response (Success):**
```json
{
  "success": true,
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "station_id": 1,
  "station_name": "Station A",
  "message": "Test receipt queued successfully"
}
```

**cURL Example:**
```bash
curl -X POST http://odoo:8069/pos/api/receipt/test \
  -u admin:admin \
  -H "Content-Type: application/json" \
  -d '{"station_id": 1}'
```

---

## Webhook Endpoints

Webhooks are called by PyWebDriver to send events to Odoo.

**Critical:** All webhooks must include `webhook_uuid` for deduplication (idempotency).

### POST /pos/api/webhook/scale/<station_id>/weight

Receive weight reading from scale.

**Authentication:** None (`auth='public'`)

**Parameters:**
- `station_id` (int, path): Station ID

**Request:**
```json
{
  "weight": 2.5,
  "unit": "kg",
  "timestamp": "2025-11-18T14:30:00Z",
  "stability": true,
  "webhook_uuid": "550e8400-e29b-41d4-a716-446655440000"
}
```

**Response (Success - Session Bound):**
```json
{
  "acknowledged": true,
  "message": "Weight reading processed"
}
```

**Response (Rejected - No Session):**
```json
{
  "acknowledged": false,
  "message": "No active session on this station"
}
```

**Response (Duplicate):**
```json
{
  "acknowledged": true,
  "message": "Duplicate webhook (already processed)"
}
```

**Behavior:**
- **Critical:** Validates session binding (cross-station prevention)
- Checks `webhook_uuid` for duplicates (idempotency)
- Logs webhook to `pos.hardware.webhook_log`
- Sends bus notification to POS UI if session bound

**Bus Notification Format:**
```javascript
channel: 'pos.session.{session_id}'
type: 'weight_reading'
payload: {
  station_id: 1,
  station_name: "Station A",
  weight: 2.5,
  unit: "kg",
  stability: true,
  timestamp: "2025-11-18T14:30:00Z"
}
```

**cURL Example:**
```bash
curl -X POST http://odoo:8069/pos/api/webhook/scale/1/weight \
  -H "Content-Type: application/json" \
  -d '{
    "weight": 2.5,
    "unit": "kg",
    "stability": true,
    "webhook_uuid": "550e8400-e29b-41d4-a716-446655440000"
  }'
```

---

### POST /pos/api/webhook/device/<station_id>/status

Receive device status update.

**Authentication:** None (`auth='public'`)

**Parameters:**
- `station_id` (int, path): Station ID

**Request:**
```json
{
  "device_type": "printer",  // "printer" or "scale"
  "status": "online",        // "online", "offline", "error"
  "message": "Device initialized successfully",  // Optional
  "timestamp": "2025-11-18T14:30:00Z",
  "webhook_uuid": "550e8400-e29b-41d4-a716-446655440001"
}
```

**Response (Success):**
```json
{
  "acknowledged": true
}
```

**Behavior:**
- Updates device status in Odoo
- Logs webhook
- Checks for duplicates

**cURL Example:**
```bash
curl -X POST http://odoo:8069/pos/api/webhook/device/1/status \
  -H "Content-Type: application/json" \
  -d '{
    "device_type": "printer",
    "status": "online",
    "message": "Printer ready",
    "webhook_uuid": "550e8400-e29b-41d4-a716-446655440001"
  }'
```

---

### POST /pos/api/webhook/error/<station_id>

Receive error notification from station.

**Authentication:** None (`auth='public'`)

**Parameters:**
- `station_id` (int, path): Station ID

**Request:**
```json
{
  "error_code": "PRINTER_OFFLINE",
  "message": "USB device disconnected at /dev/ttyUSB0",
  "timestamp": "2025-11-18T14:30:00Z",
  "webhook_uuid": "550e8400-e29b-41d4-a716-446655440002"
}
```

**Response (Success):**
```json
{
  "acknowledged": true
}
```

**Behavior:**
- Sets station status to `error`
- Logs webhook
- (Phase 3) Triggers alerts (Slack, Email)

**cURL Example:**
```bash
curl -X POST http://odoo:8069/pos/api/webhook/error/1 \
  -H "Content-Type: application/json" \
  -d '{
    "error_code": "PRINTER_OFFLINE",
    "message": "Printer disconnected",
    "webhook_uuid": "550e8400-e29b-41d4-a716-446655440002"
  }'
```

---

### POST /pos/api/webhook/print-job/<station_id>/result

Receive print job completion result.

**Authentication:** None (`auth='public'`)

**Parameters:**
- `station_id` (int, path): Station ID

**Request:**
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "printed",  // "printed" or "failed"
  "message": "",        // Error message if failed
  "timestamp": "2025-11-18T14:30:30Z",
  "webhook_uuid": "550e8400-e29b-41d4-a716-446655440003"
}
```

**Response (Success):**
```json
{
  "acknowledged": true
}
```

**Response (404):**
```json
{
  "acknowledged": false,
  "message": "Print job 550e8400-e29b-41d4-a716-446655440000 not found"
}
```

**Behavior:**
- Marks job as `printed` or `failed`
- Sets `printed_at` timestamp
- Stores error message if failed

**cURL Example:**
```bash
curl -X POST http://odoo:8069/pos/api/webhook/print-job/1/result \
  -H "Content-Type: application/json" \
  -d '{
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "printed",
    "webhook_uuid": "550e8400-e29b-41d4-a716-446655440003"
  }'
```

---

## Data Models

### Station Configuration

```json
{
  "station_id": 1,
  "station_name": "Station A",
  "station_ip": "192.168.1.100",
  "station_port": 8069,
  "status": "online",  // "online", "offline", "error"
  "last_heartbeat": "2025-11-18T14:30:00Z",
  "session_binding_id": 5,  // pos.session ID or null
  "printer_device_id": 10,
  "scale_device_id": 11
}
```

### Device Configuration

```json
{
  "device_id": 10,
  "name": "Station A Printer",
  "device_type": "printer",  // "printer" or "scale"
  "connection_type": "usb",  // "usb", "serial", "network", "cups"
  "device_path": "/dev/usb/lp0",
  "status": "online",  // "online", "offline", "error"
  "config": {
    "vendor_id": "0x0519",
    "product_id": "0x0001",
    "timeout": 5000
  }
}
```

### Print Job

```json
{
  "job_uuid": "550e8400-e29b-41d4-a716-446655440000",
  "station_id": 1,
  "status": "pending",  // "pending", "queued", "printing", "printed", "failed"
  "receipt_data_base64": "G1tAG1thhG1tLRtbMDB0ZXN0...",
  "copies": 1,
  "created_at": "2025-11-18T14:30:00Z",
  "printed_at": null,
  "error_message": null
}
```

### Webhook Log

```json
{
  "id": 1,
  "station_id": 1,
  "event_type": "weight_reading",
  "webhook_uuid": "550e8400-e29b-41d4-a716-446655440000",
  "payload": "{\"weight\": 2.5, \"unit\": \"kg\"}",
  "processed": true,
  "error_message": null,
  "received_at": "2025-11-18T14:30:00Z"
}
```

---

## Error Codes

### HTTP Status Codes

| Code | Meaning | Usage |
|------|---------|-------|
| 200 | OK | All successful responses (even validation errors return 200 with `success: false`) |
| 404 | Not Found | Station/job not found (only for HTTP endpoints) |
| 500 | Server Error | Internal error (unexpected exceptions) |

### Application Error Codes

All JSON responses include `success` or `acknowledged` field:

**Success Response:**
```json
{
  "success": true,
  "data": {...}
}
```

**Error Response:**
```json
{
  "success": false,
  "message": "Error description"
}
```

### Common Error Messages

| Message | Cause | Solution |
|---------|-------|----------|
| `Station {id} not found` | Invalid station_id | Verify station exists in Odoo |
| `Order {id} not found` | Invalid order_id | Check order ID |
| `No active session on this station` | Weight webhook without session binding | Open POS session first |
| `Missing webhook_uuid` | Webhook without UUID | Add unique UUID to webhook payload |
| `Duplicate webhook (already processed)` | Retry with same UUID | This is OK - idempotent response |
| `Station {name} already has an active session` | Trying to bind second session | Unbind existing session first |
| `Printer is offline at station {name}` | Printer not available | Check printer status, PyWebDriver logs |
| `No station found for this order` | Order has no associated station | Assign station to POS config |

---

## Rate Limiting

**Phase 1:** No rate limiting

**Future (Phase 2):**
- Webhooks: 100 requests/minute per station
- Queue polling: 12 requests/minute (every 5 seconds)
- Heartbeat: 2 requests/minute (every 30 seconds)

---

## Versioning

**Current Version:** 1.0 (Phase 1)

**Version Header:** Not yet implemented

**Breaking Changes:** Will be communicated via changelog

---

## WebSocket Support

**Phase 1:** Not supported (polling only)

**Future (Phase 3):**
- WebSocket connection for real-time weight readings
- Eliminates polling delay
- Bidirectional communication

---

## Examples

### Complete PyWebDriver Integration Flow

```python
import requests
import uuid
import time

ODOO_URL = "http://192.168.1.50:8069"
STATION_IP = "192.168.1.100"

# 1. Register station
response = requests.post(
    f"{ODOO_URL}/pos/api/station/register",
    json={
        "station_ip": STATION_IP,
        "hostname": "pos-station-1",
        "pywebdriver_version": "3.0"
    }
)
data = response.json()
station_id = data["station_id"]

# 2. Download configuration
config = requests.get(f"{ODOO_URL}/pos/api/station/{station_id}/config").json()

# 3. Send heartbeat (every 30 seconds)
def send_heartbeat():
    requests.put(
        f"{ODOO_URL}/pos/api/station/{station_id}/status",
        json={
            "status": "online",
            "devices": {
                "printer": {"status": "online"},
                "scale": {"status": "online"}
            }
        }
    )

# 4. Poll for print jobs (every 5 seconds)
def poll_queue():
    jobs = requests.get(f"{ODOO_URL}/pos/api/queue/{station_id}?limit=10").json()
    
    for job in jobs:
        # Decode and print receipt
        receipt_bytes = base64.b64decode(job["receipt_data"])
        print_receipt(receipt_bytes)
        
        # Report success
        requests.post(
            f"{ODOO_URL}/pos/api/webhook/print-job/{station_id}/result",
            json={
                "job_id": job["job_id"],
                "status": "printed",
                "webhook_uuid": str(uuid.uuid4())
            }
        )

# 5. Send weight readings (every 0.5 seconds)
def send_weight():
    weight = read_scale()  # Your scale reading logic
    
    requests.post(
        f"{ODOO_URL}/pos/api/webhook/scale/{station_id}/weight",
        json={
            "weight": weight,
            "unit": "kg",
            "stability": True,
            "webhook_uuid": str(uuid.uuid4())
        }
    )

# Run loops
while True:
    send_heartbeat()
    
    for _ in range(6):  # 6 * 5 seconds = 30 seconds
        poll_queue()
        
        for _ in range(10):  # 10 * 0.5 seconds = 5 seconds
            send_weight()
            time.sleep(0.5)
```

---

## Support

For API issues:
- Check [INSTALLATION.md](INSTALLATION.md) for setup problems
- See [TESTING.md](TESTING.md) for integration testing
- Review [PLANNING.md](../PLANNING.md) for architecture details
