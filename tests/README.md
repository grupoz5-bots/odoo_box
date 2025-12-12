# Python Service Tests

This directory contains pytest-based unit and integration tests for the Odoo Hardware Service.

## Structure

- `test_scale_reader.py` - Unit tests for scale reading functionality
- `test_odoo_hardware_service.py` - Unit tests for the main hardware service

## Running Tests

### Run all tests
```bash
pytest tests/ -v
```

### Run specific test file
```bash
pytest tests/test_scale_reader.py -v
```

### Run with coverage
```bash
pytest tests/ --cov=src --cov-report=html
```

### Run only unit tests (skip hardware tests)
```bash
pytest tests/ -m "not hardware"
```

## Test Markers

- `unit` - Unit tests (isolated, no external dependencies)
- `integration` - Integration tests (test component interaction)
- `hardware` - Tests requiring physical hardware (skip in CI)
- `serial` - Tests requiring serial port access
- `slow` - Tests that take longer to run

## Writing Tests

Follow the existing patterns:

```python
import pytest
from src.scale_reader import ScaleReading, WeightUnit

class TestFeature:
    """Test description"""

    @pytest.fixture
    def mock_dependency(self):
        """Fixture for mocking"""
        # Setup mock
        yield mock
        # Teardown

    def test_specific_behavior(self, mock_dependency):
        """Test specific behavior"""
        # Arrange
        # Act
        # Assert
        assert True
```

## Configuration

Test configuration is in `pytest.ini` at project root.

## See Also

- [Full Testing Guide](../docs/TESTING.md)
- [CLAUDE.md](../CLAUDE.md) - Project documentation
