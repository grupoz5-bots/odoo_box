# Odoo 18 + PyWebDriver Integration - Implementation Summary

**Status:** Planning complete | Ready for implementation  
**Last Updated:** November 16, 2025  
**Location:** `/home/gor/Documents/devs/odoo_box/`

---

## Quick Reference: Your Specifications

### ✅ Confirmed Requirements

| Aspect | Your Choice | Details |
|--------|------------|---------|
| **Deployment** | One per station | Each POS station has independent PyWebDriver + printer + scale |
| **Network** | Local LAN (future VPS) | Start local, migrate to cloud later |
| **Scale Connection** | USB + RS-232 | Support both connection types |
| **Scale Protocols** | Generic (no pre-testing) | Will handle Toledo, ASCII, binary protocols |
| **Stations** | 2-5 stations | Supports current and future expansion |
| **Device Binding** | Each station unique | No shared devices across stations |
| **Integration** | Odoo-specific initially | Frappe migration path included |
| **Network Auth** | Local trust (no auth) | Simplifies POC, can add keys later |
| **Monitoring** | Device status only | No transaction logging initially |
| **Compliance** | Non-HIPAA | Standard POS data, no special reqs |
| **Architecture** | Single central POSBox | One primary server, multiple stations |
| **Weight Trigger** | `price_per_weight` field | Weight modal triggers when product has this flag |
| **Receipt Generation** | Raw ESC/POS bytes | Odoo generates bytes, PyWebDriver sends directly (no templates) |
| **Scale Validation** | None (hardware handles) | Scale device handles min/max, Odoo just relays |
| **Print Queue** | FIFO only | All jobs equal priority, no exceptions |
| **Cross-Station** | Prevent transactions | Session binds to station; weight reading limited to bound station |

---

## Files Created

### PLANNING.md (15 sections, ~500 lines)
**What:** Architecture, design, data models, workflows, API specs  
**How to use:** Reference during implementation; shows complete picture

**Key sections:**
1. System architecture diagram (3 stations + Odoo)
2. Integration flows (printing, weight reading, status)
3. Technical stack (Python, Flask, ESC/POS)
4. Device support matrix
5. Data models (station, device, webhook_log, print_job)
6. Receipt generation approach (raw bytes)
7. API endpoints (config, webhooks, print jobs, FIFO queue)
8. Weight reading workflow (cross-station prevention)
9. Security model
10. Monitoring & future paths

---

### TASK.md (Detailed task breakdown)
**What:** Step-by-step implementation tasks with code snippets  
**How to use:** Your implementation checklist; each task has subtasks and acceptance criteria

**Structure:**
- **Phase 1 (Week 1-2):** Single station POC
  - 1A: Module setup & models (5 models: device, station, webhook_log, print_job)
  - 1B: REST API endpoints (config, status, print job)
  - 1C: Webhook receivers (weight, status, error)
  - 1D: ESC/POS byte generator (no templates, raw bytes)
  - 1E: POS frontend integration (weight modal, device status)
  - 1F: PyWebDriver single station setup
  - 1G: Testing & documentation

- **Phase 2 (Week 3):** Multi-station
  - 2A: Station registry UI
  - 2B: Print job routing (FIFO queue explained)
  - 2C: Webhook queue reliability
  - 2D: Monitoring dashboard
  - 2E: Deploy to 2-5 stations
  - 2F: Runbooks & docs

- **Phase 3 (Week 4+):** Production ready
  - 3A: Offline queue, auto-detection
  - 3B: Alerts, metrics
  - 3C: Scale protocol library
  - 3D: Frappe migration path

---

## Key Implementation Details (New from Your Specs)

### 1. Receipt Generation (Raw ESC/POS Bytes)

```
Odoo Flow:
  pos.order → EscposReceiptGenerator → raw bytes (not template)
           → base64 encode
           → POST /pos/api/print-job/<station_id>
           → PyWebDriver decodes & sends to printer

Why: No template complexity, full control, hardware-native
```

### 2. Cross-Station Transaction Prevention

```
Odoo Flow:
  pos.session starts → bind_session(station_id)
  user selects weight-based product → weight modal
  modal shows: "Use scale at [Station A]"
  weight webhook arrives from Station B → REJECTED
  user must be at correct station
```

### 3. FIFO Print Queue (No Priority)

```
Database Query:
  SELECT * FROM pos_hardware_print_job
  WHERE station_id=1 AND status IN ('pending','queued')
  ORDER BY created_at ASC
  
All jobs treated equally, first-come-first-served
No urgent/priority overrides
```

### 4. Scale Handling (No Odoo Validation)

```
Odoo:
  - Just relays weight readings
  - No min/max validation
  - Scale hardware does own checks
  
PyWebDriver:
  - Connects to scale
  - Reads weight continuously
  - Validates connection, not values
```

---

## Next Steps When You Start Implementation

1. **Week 1, Day 1:**
   - Create `pos_hardware` module structure
   - Define 5 models (device, station, webhook_log, print_job, + session binding)
   - Write model tests

2. **Week 1, Day 2-3:**
   - Implement REST API endpoints (6 main endpoints)
   - Write API tests
   - Implement webhook receivers

3. **Week 1, Day 4-5:**
   - Create `EscposReceiptGenerator` class (raw byte generation)
   - Integrate into POS print workflow
   - Test with actual 3nStar printer

4. **Week 2, Day 1-3:**
   - POS JavaScript integration (weight modal, status display)
   - PyWebDriver single station setup

5. **Week 2, Day 4-5:**
   - Full integration testing
   - Documentation

6. **Week 3:**
   - Deploy to 2-5 stations
   - Test FIFO queue, multi-station workflows
   - Test cross-station prevention

---

## File Structure (Your Implementation)

```
odoo_box/
├── PLANNING.md          ← Architecture & design (read first)
├── TASK.md              ← Implementation checklist (follow during dev)
└── addons/
    └── pos_hardware/
        ├── __init__.py
        ├── __manifest__.py
        ├── models/
        │   ├── hardware_station.py
        │   ├── hardware_device.py
        │   ├── webhook_log.py
        │   ├── print_job.py
        │   └── __init__.py
        ├── controllers/
        │   ├── api.py
        │   ├── webhook.py
        │   ├── receipt.py
        │   └── __init__.py
        ├── drivers/
        │   ├── escpos_generator.py
        │   └── __init__.py
        ├── views/
        ├── static/js/
        ├── tests/
        └── README.md
```

---

## Important: Clarifications Already Built In

✅ **Price-per-weight trigger:** Product with `price_per_weight` field selected → weight modal  
✅ **Raw ESC/POS generation:** No template engine, pure bytes  
✅ **No scale validation in Odoo:** Hardware handles min/max  
✅ **FIFO queue:** Strict ordering, no priority  
✅ **Cross-station prevention:** Session binding enforced  

These are all detailed in TASK.md with code snippets and tests.

---

## Questions for Later Implementation?

- **Receipt customization:** How detailed? (Just items + total, or logos, etc.)
- **Error handling:** Should failed prints retry automatically or alert immediately?
- **Multi-printer per station:** Future requirement, or stick with 1 printer per station?
- **Scale calibration:** UI in Odoo to calibrate scales, or manual hardware setup only?

---

## Resources Included

- PLANNING.md: 15 sections, architecture diagrams, API specs
- TASK.md: 40+ subtasks, code snippets, test cases
- Acceptance criteria for every task
- Risk mitigation matrix
- Deployment checklist
- Troubleshooting appendix

**Start with PLANNING.md to understand the big picture, then use TASK.md as your implementation guide.**

Good luck with implementation! 🚀
