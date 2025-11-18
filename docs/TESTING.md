# Testing Guide - POS Hardware Integration

This document describes the comprehensive test suite for the pos_hardware module.

## Test Structure

The test suite is organized into 4 main test files covering all critical functionality:

```
addons/pos_hardware/tests/
├── __init__.py
├── test_models.py                      # Unit tests for Odoo models (~500 lines)
├── test_api.py                         # REST API integration tests (~260 lines)
├── test_webhooks.py                    # Webhook integration tests (~400 lines)
└── test_cross_station_prevention.py    # Cross-station logic tests (~470 lines)

Total: ~1,630 lines of test code
```

## Test Coverage

### 1. Model Unit Tests (`test_models.py`)

**TestHardwareDevice** - Device model tests
- ✅ Device creation (printer and scale)
- ✅ Device type constraints (only 'printer' or 'scale')
- ✅ Status changes (online, offline, error)
- ✅ Device availability checks
- ✅ Error message tracking

**TestHardwareStation** - Station model tests
- ✅ Station creation with device assignment
- ✅ Printer/scale type validation constraints
- ✅ Session binding logic
- ✅ Session binding conflicts (one session per station)
- ✅ Session unbinding
- ✅ Device configuration generation
- ✅ Heartbeat registration

**TestPrintJob** - Print job FIFO queue tests
- ✅ Print job creation
- ✅ Station immutability constraint
- ✅ **FIFO ordering** (critical: strict ORDER BY created_at ASC)
- ✅ Queue limiting
- ✅ Status transitions (pending → queued → printed/failed)
- ✅ Exclusion of completed jobs from queue

**TestWebhookLog** - Webhook deduplication tests
- ✅ Webhook logging
- ✅ **UUID-based deduplication** (idempotency)
- ✅ Duplicate detection
- ✅ Old log cleanup (retention period)

### 2. API Integration Tests (`test_api.py`)

**Station Registration & Config**
- ✅ POST /pos/api/station/register
- ✅ GET /pos/api/station/<id>/config
- ✅ GET /pos/api/station/<id>/config (404 for invalid ID)
- ✅ PUT /pos/api/station/<id>/status (heartbeat)
- ✅ GET /pos/api/station/<id>/status (health check)

**Print Queue Management**
- ✅ GET /pos/api/queue/<id> (empty queue)
- ✅ GET /pos/api/queue/<id> (FIFO ordering)
- ✅ GET /pos/api/queue/<id>?limit=N
- ✅ POST /pos/api/print-job/<id>
- ✅ POST /pos/api/print-job/<id> (invalid station)
- ✅ POST /pos/api/print-job/<id> (no printer)

### 3. Webhook Integration Tests (`test_webhooks.py`)

**Weight Webhooks**
- ✅ Weight reading without session (rejected)
- ✅ Weight reading with session bound (accepted)
- ✅ **Weight webhook deduplication**

**Device Status Webhooks**
- ✅ Device status updates
- ✅ Status webhook deduplication

**Error Webhooks**
- ✅ Error notification handling
- ✅ Station status update on error

**Print Result Webhooks**
- ✅ Print job success callback
- ✅ Print job failure callback
- ✅ Invalid job_id handling

**Webhook Validation**
- ✅ Missing webhook_uuid rejection
- ✅ Invalid station_id handling

### 4. Cross-Station Prevention Tests (`test_cross_station_prevention.py`)

**Critical Business Logic Tests**

**Session Binding** (TransactionCase)
- ✅ Single session per station constraint
- ✅ Session unbind and rebind workflow
- ✅ Multiple stations with separate sessions
- ✅ Weight reading from correct station
- ✅ Weight reading rejection without session
- ✅ Station-locked print jobs

**Cross-Station Webhooks** (HttpCase)
- ✅ Weight webhook from bound station (accepted)
- ✅ Weight webhook from unbound station (rejected)
- ✅ **Complete cross-station scenario**:
  - User at Station A
  - Weight from Station A: ✅ ACCEPTED
  - Weight from Station B: ❌ REJECTED
- ✅ Station switching workflow (shift changes)

## Running Tests

### Run All Tests

```bash
./odoo-bin -c odoo.conf -d test_database \
    --test-enable \
    --stop-after-init \
    -i pos_hardware
```

### Run Specific Test Module

```bash
# Models only
./odoo-bin -c odoo.conf -d test_database \
    --test-enable \
    --test-tags pos_hardware.test_models

# API tests only
./odoo-bin -c odoo.conf -d test_database \
    --test-enable \
    --test-tags pos_hardware.test_api

# Webhooks only
./odoo-bin -c odoo.conf -d test_database \
    --test-enable \
    --test-tags pos_hardware.test_webhooks

# Cross-station prevention only
./odoo-bin -c odoo.conf -d test_database \
    --test-enable \
    --test-tags pos_hardware.test_cross_station_prevention
```

### Run Specific Test Class

```bash
./odoo-bin -c odoo.conf -d test_database \
    --test-enable \
    --test-tags pos_hardware.TestCrossStationPrevention
```

### Run with Verbose Output

```bash
./odoo-bin -c odoo.conf -d test_database \
    --test-enable \
    --log-level=test:DEBUG \
    -i pos_hardware
```

## Test Database Setup

For isolated testing, use a dedicated test database:

```bash
# Create test database
createdb test_pos_hardware

# Initialize with base modules
./odoo-bin -c odoo.conf -d test_pos_hardware \
    --without-demo=all \
    -i base,point_of_sale

# Run tests
./odoo-bin -c odoo.conf -d test_pos_hardware \
    --test-enable \
    --stop-after-init \
    -i pos_hardware

# Drop test database when done
dropdb test_pos_hardware
```

## Critical Test Scenarios

### FIFO Queue Ordering

**Test:** `test_fifo_ordering` in `test_models.py`

Ensures print jobs are processed in strict chronological order:
```python
job1 = create_job()  # Created at 14:30:00
job2 = create_job()  # Created at 14:30:01
job3 = create_job()  # Created at 14:30:02

queue = get_fifo_queue()
assert queue[0] == job1  # MUST be first
assert queue[1] == job2
assert queue[2] == job3
```

### Cross-Station Prevention

**Test:** `test_cross_station_scenario` in `test_cross_station_prevention.py`

Validates business requirement:
```python
# User starts transaction at Station A
bind_session(station_a, session)

# Weight from Station A
response = webhook_weight(station_a, 2.5kg)
assert response.acknowledged == True  # ✅ ACCEPTED

# Weight from Station B (wrong station!)
response = webhook_weight(station_b, 1.5kg)
assert response.acknowledged == False  # ❌ REJECTED
assert "No active session" in response.message
```

### Webhook Deduplication

**Test:** `test_webhook_deduplication` in `test_webhooks.py`

Ensures idempotent webhook handling:
```python
payload = {'webhook_uuid': 'uuid-123', 'weight': 2.5}

# First request
response1 = POST /webhook/weight
assert response1.acknowledged == True

# Retry (duplicate UUID)
response2 = POST /webhook/weight  # Same UUID
assert response2.acknowledged == True
assert "Duplicate" in response2.message

# Only one log entry created
assert count_logs('uuid-123') == 1
```

## Test Coverage Report

| Component | Tests | Coverage |
|-----------|-------|----------|
| **Models** | 28 tests | Device, Station, PrintJob, WebhookLog |
| **REST API** | 11 tests | Registration, config, queue, heartbeat |
| **Webhooks** | 12 tests | Weight, status, error, print result |
| **Cross-Station** | 9 tests | Session binding, prevention logic |
| **Total** | **60 tests** | All critical paths covered |

## Continuous Integration

For CI/CD pipelines, use:

```bash
#!/bin/bash
# ci-test.sh

set -e

# Create test DB
createdb test_pos_hardware

# Run tests with coverage
./odoo-bin -c odoo.conf -d test_pos_hardware \
    --test-enable \
    --stop-after-init \
    --log-level=test:INFO \
    -i pos_hardware

# Check exit code
if [ $? -eq 0 ]; then
    echo "✅ All tests passed"
    dropdb test_pos_hardware
    exit 0
else
    echo "❌ Tests failed"
    dropdb test_pos_hardware
    exit 1
fi
```

## Known Test Limitations

1. **No hardware simulation**: Tests don't simulate actual ESC/POS printers or scales (only model/API layer)
2. **No bus notifications**: Tests don't verify real-time bus messages to POS UI
3. **No JavaScript tests**: Frontend components not covered (requires QUnit/JS test framework)
4. **No PyWebDriver tests**: Station-side software tested separately

## Manual Testing Checklist

After automated tests pass, perform manual testing:

- [ ] Install module on real Odoo instance
- [ ] Create station with real printer
- [ ] Test actual ESC/POS printing on 3nStar TSP100/150
- [ ] Connect real USB/RS-232 scale
- [ ] Test weight reading flow end-to-end
- [ ] Verify FIFO queue on multi-job scenario (5+ jobs)
- [ ] Test cross-station prevention with 2 stations
- [ ] Verify webhook deduplication with retry

See [TASK.md](../TASK.md) Module 1G.3 for complete manual test checklist.

## Debugging Failed Tests

### View test output

```bash
./odoo-bin -c odoo.conf -d test_database \
    --test-enable \
    --log-level=test:DEBUG \
    --log-handler=odoo.addons.pos_hardware:DEBUG \
    -i pos_hardware
```

### Run single test method

```bash
./odoo-bin -c odoo.conf -d test_database \
    --test-enable \
    --test-tags pos_hardware.TestPrintJob.test_fifo_ordering
```

### Check test database state

```bash
psql test_database -c "SELECT * FROM pos_hardware_print_job ORDER BY created_at;"
```

## Next Steps

- **Phase 2**: Add multi-station load tests (10+ concurrent jobs)
- **Phase 3**: Add webhook retry queue tests
- **Phase 4**: Add offline mode tests (station disconnected)
