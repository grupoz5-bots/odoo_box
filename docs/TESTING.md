# Testing Guide

Comprehensive testing documentation for the Odoo POS Hardware Integration project.

## Table of Contents

1. [Overview](#overview)
2. [Test Structure](#test-structure)
3. [Running Tests](#running-tests)
4. [Writing Tests](#writing-tests)
5. [Test Coverage](#test-coverage)
6. [Troubleshooting](#troubleshooting)

---

## Overview

This project uses a **multi-layered testing strategy**:

- **Unit Tests**: Test individual functions and classes in isolation
- **Integration Tests**: Test component interactions (API, webhooks, database)
- **End-to-End Tests**: Test complete workflows (print job lifecycle, weight reading flow)

**Goal**: 80%+ code coverage with focus on critical business logic.

---

## Test Structure

### Test Categories

| Category | Framework | Location | Purpose |
|----------|-----------|----------|---------|
| **Python Service** | pytest | `tests/` | Hardware service, scale reader |
| **Odoo Module** | Odoo Test Framework | `addons/pos_hardware/tests/` | Models, controllers, API |
| **JavaScript** | QUnit | `addons/pos_hardware/static/tests/` | POS client, UI |

---

## Running Tests

### Quick Start

Run all tests:
```bash
./run_tests.sh
```

Run with coverage:
```bash
./run_tests.sh --coverage
```

### Python Service Tests

```bash
# Install dependencies
pip install -r requirements-test.txt

# Run all Python tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=src --cov-report=html
```

### Odoo Module Tests

```bash
# Run all module tests
docker exec odoo_app odoo -d your_database --test-enable --stop-after-init -u pos_hardware --log-level=test
```

### JavaScript Tests

Open in browser:
```
http://localhost:8069/web/tests?mod=pos_hardware
```

---

## Test Checklist

Before committing code, ensure:

- [ ] All tests pass locally
- [ ] New features have tests
- [ ] Bug fixes include regression tests
- [ ] Code coverage > 80% for new code

---

**Questions or issues?** Check the main project documentation in CLAUDE.md.
