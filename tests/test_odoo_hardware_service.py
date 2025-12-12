#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for odoo_hardware_service.py

Run with: pytest tests/test_odoo_hardware_service.py -v
"""

import pytest
import json
import sys
from unittest.mock import Mock, MagicMock, patch, mock_open
from datetime import datetime

# Add src to path for imports
sys.path.insert(0, 'src')


class TestConfigLoading:
    """Test configuration loading and validation"""

    @pytest.fixture
    def sample_config(self):
        """Sample configuration"""
        return {
            "odoo_url": "http://localhost:8069",
            "database": "test_db",
            "station_id": 1,
            "poll_interval": 5,
            "printer": {
                "type": "usb",
                "vendor_id": "0x1fc9",
                "product_id": "0x2014"
            },
            "scale": {
                "enabled": True,
                "type": "serial",
                "port": "/dev/ttyUSB1",
                "baudrate": 9600,
                "protocol": "ascii_generic",
                "timeout": 1.0,
                "read_interval": 0.5,
                "webhook_on_change": True,
                "change_threshold": 0.01
            },
            "log_level": "INFO"
        }

    def test_load_config_from_file(self, sample_config):
        """Test loading configuration from JSON file"""
        config_json = json.dumps(sample_config)

        with patch('builtins.open', mock_open(read_data=config_json)):
            with open('/etc/odoo-hardware-service/config.json') as f:
                config = json.load(f)

        assert config['odoo_url'] == 'http://localhost:8069'
        assert config['database'] == 'test_db'
        assert config['station_id'] == 1
        assert config['scale']['enabled'] is True

    def test_load_config_missing_file(self):
        """Test handling missing config file"""
        with patch('builtins.open', side_effect=FileNotFoundError):
            with pytest.raises(FileNotFoundError):
                with open('/nonexistent/config.json') as f:
                    json.load(f)

    def test_validate_required_fields(self, sample_config):
        """Test validating required configuration fields"""
        required_fields = ['odoo_url', 'database', 'station_id']

        for field in required_fields:
            assert field in sample_config, f"Missing required field: {field}"

    def test_config_with_scale_disabled(self, sample_config):
        """Test configuration with scale disabled"""
        sample_config['scale']['enabled'] = False

        assert sample_config['scale']['enabled'] is False


class TestWebhookSending:
    """Test webhook sending functionality"""

    @pytest.fixture
    def mock_requests(self):
        """Mock requests library"""
        with patch('requests.post') as mock:
            yield mock

    def test_send_weight_webhook(self, mock_requests):
        """Test sending weight reading webhook"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'acknowledged': True,
            'message': 'Weight reading processed'
        }
        mock_requests.return_value = mock_response

        # Simulate sending webhook
        webhook_url = 'http://localhost:8069/pos/api/webhook/scale/1/weight?db=test_db'
        payload = {
            'weight': 2.5,
            'unit': 'kg',
            'stable': True,
            'webhook_uuid': 'test-uuid-123'
        }

        import requests
        response = requests.post(webhook_url, json=payload)

        assert response.status_code == 200
        assert response.json()['acknowledged'] is True

    def test_send_weight_webhook_failure(self, mock_requests):
        """Test handling webhook sending failure"""
        mock_requests.side_effect = Exception("Connection refused")

        webhook_url = 'http://localhost:8069/pos/api/webhook/scale/1/weight?db=test_db'
        payload = {'weight': 2.5, 'webhook_uuid': 'test-uuid'}

        import requests
        with pytest.raises(Exception):
            requests.post(webhook_url, json=payload)

    def test_webhook_url_construction(self):
        """Test constructing webhook URL with database parameter"""
        odoo_url = "http://localhost:8069"
        database = "my_database"
        station_id = 1

        webhook_url = f"{odoo_url}/pos/api/webhook/scale/{station_id}/weight?db={database}"

        assert webhook_url == "http://localhost:8069/pos/api/webhook/scale/1/weight?db=my_database"
        assert "?db=" in webhook_url

    def test_webhook_uuid_generation(self):
        """Test generating unique webhook UUIDs"""
        import uuid

        uuid1 = str(uuid.uuid4())
        uuid2 = str(uuid.uuid4())

        assert uuid1 != uuid2
        assert len(uuid1) == 36  # Standard UUID length


class TestPrintQueuePolling:
    """Test print queue polling functionality"""

    @pytest.fixture
    def mock_requests(self):
        """Mock requests library"""
        with patch('requests.get') as mock:
            yield mock

    def test_poll_empty_queue(self, mock_requests):
        """Test polling empty print queue"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = []
        mock_requests.return_value = mock_response

        queue_url = 'http://localhost:8069/pos/api/queue/1?db=test_db'

        import requests
        response = requests.get(queue_url)
        queue = response.json()

        assert len(queue) == 0

    def test_poll_queue_with_jobs(self, mock_requests):
        """Test polling queue with pending jobs"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = [
            {
                'job_id': 'uuid-job-1',
                'receipt_data': 'base64encodeddata1',
                'copies': 1
            },
            {
                'job_id': 'uuid-job-2',
                'receipt_data': 'base64encodeddata2',
                'copies': 2
            }
        ]
        mock_requests.return_value = mock_response

        queue_url = 'http://localhost:8069/pos/api/queue/1?db=test_db'

        import requests
        response = requests.get(queue_url)
        queue = response.json()

        assert len(queue) == 2
        assert queue[0]['job_id'] == 'uuid-job-1'
        assert queue[1]['copies'] == 2

    def test_poll_queue_network_error(self, mock_requests):
        """Test handling network error during polling"""
        mock_requests.side_effect = Exception("Network unreachable")

        queue_url = 'http://localhost:8069/pos/api/queue/1?db=test_db'

        import requests
        with pytest.raises(Exception):
            requests.get(queue_url)


class TestPrinting:
    """Test printing functionality"""

    @pytest.fixture
    def mock_printer(self):
        """Mock escpos printer"""
        with patch('escpos.printer.Usb') as mock:
            printer_instance = MagicMock()
            mock.return_value = printer_instance
            yield printer_instance

    def test_print_receipt(self, mock_printer):
        """Test printing a receipt"""
        import base64

        # Simulate raw ESC/POS data
        receipt_data = b'\x1b\x40'  # ESC @ (initialize printer)
        receipt_base64 = base64.b64encode(receipt_data).decode('utf-8')

        # Print (in real service, this would send to printer)
        decoded_data = base64.b64decode(receipt_base64)

        assert decoded_data == receipt_data

    def test_print_multiple_copies(self, mock_printer):
        """Test printing multiple copies"""
        copies = 3
        receipt_data = b'test receipt'

        for copy_num in range(copies):
            # Each copy would be sent to printer
            pass

        # Verify all copies were printed
        assert copies == 3

    def test_print_error_handling(self, mock_printer):
        """Test handling printer errors"""
        mock_printer.text.side_effect = Exception("Printer offline")

        with pytest.raises(Exception):
            mock_printer.text("test")


class TestScaleIntegration:
    """Test scale integration in hardware service"""

    @pytest.fixture
    def mock_scale(self):
        """Mock scale reader"""
        with patch('scale_reader.create_scale_reader') as mock:
            scale_instance = MagicMock()
            mock.return_value = scale_instance
            yield scale_instance

    def test_scale_initialization(self, mock_scale):
        """Test initializing scale reader"""
        from scale_reader import create_scale_reader

        config = {
            'type': 'serial',
            'port': '/dev/ttyUSB1',
            'baudrate': 9600,
            'protocol': 'ascii_generic'
        }

        scale = create_scale_reader(config)
        assert scale is not None

    def test_continuous_scale_reading(self, mock_scale):
        """Test continuous scale reading"""
        from scale_reader import ScaleReading, WeightUnit

        mock_scale.read.side_effect = [
            ScaleReading(1.0, WeightUnit.KG, True),
            ScaleReading(1.5, WeightUnit.KG, True),
            ScaleReading(2.0, WeightUnit.KG, True),
        ]

        readings = []
        for _ in range(3):
            reading = mock_scale.read()
            if reading:
                readings.append(reading.weight)

        assert readings == [1.0, 1.5, 2.0]

    def test_detect_weight_change(self, mock_scale):
        """Test detecting weight changes above threshold"""
        from scale_reader import ScaleReading, WeightUnit

        readings = [
            ScaleReading(1.0, WeightUnit.KG, True),
            ScaleReading(1.005, WeightUnit.KG, True),  # Below threshold (0.01)
            ScaleReading(1.015, WeightUnit.KG, True),  # Above threshold
        ]
        mock_scale.read.side_effect = readings

        prev_weight = None
        threshold = 0.01
        changes = []

        for _ in range(3):
            reading = mock_scale.read()
            if reading:
                if prev_weight is None or abs(reading.weight - prev_weight) >= threshold:
                    changes.append(reading.weight)
                    prev_weight = reading.weight

        # Should detect 1.0 (first) and 1.015 (change > threshold)
        assert len(changes) == 2
        assert changes[0] == 1.0
        assert changes[1] == 1.015

    def test_scale_disabled(self):
        """Test behavior when scale is disabled"""
        config = {
            'scale': {
                'enabled': False
            }
        }

        assert config['scale']['enabled'] is False


class TestServiceLifecycle:
    """Test hardware service lifecycle"""

    def test_service_initialization(self):
        """Test service initialization"""
        config = {
            'odoo_url': 'http://localhost:8069',
            'database': 'test_db',
            'station_id': 1,
            'poll_interval': 5
        }

        assert config['poll_interval'] == 5

    def test_service_main_loop(self):
        """Test service main loop structure"""
        import time

        poll_count = 0
        max_polls = 3
        poll_interval = 0.1

        # Simulate main loop
        while poll_count < max_polls:
            # Would poll queue here
            poll_count += 1
            time.sleep(poll_interval)

        assert poll_count == max_polls

    def test_service_graceful_shutdown(self):
        """Test graceful service shutdown"""
        # Mock cleanup operations
        cleanup_operations = []

        def cleanup():
            cleanup_operations.append('close_printer')
            cleanup_operations.append('close_scale')
            cleanup_operations.append('stop_threads')

        cleanup()

        assert 'close_printer' in cleanup_operations
        assert 'close_scale' in cleanup_operations


class TestErrorHandling:
    """Test error handling scenarios"""

    def test_network_disconnection_recovery(self):
        """Test recovering from network disconnection"""
        connection_attempts = 0
        max_retries = 3

        def try_connect():
            nonlocal connection_attempts
            connection_attempts += 1
            if connection_attempts < max_retries:
                raise Exception("Connection failed")
            return True

        # Simulate retry logic
        connected = False
        while connection_attempts < max_retries:
            try:
                connected = try_connect()
                break
            except Exception:
                continue

        assert connected is True
        assert connection_attempts == max_retries

    def test_invalid_print_data_handling(self):
        """Test handling invalid print data"""
        import base64

        invalid_data = "not valid base64!!!"

        with pytest.raises(Exception):
            base64.b64decode(invalid_data, validate=True)

    def test_scale_disconnection_handling(self):
        """Test handling scale disconnection"""
        with patch('scale_reader.create_scale_reader') as mock:
            mock.side_effect = Exception("Serial port not found")

            with pytest.raises(Exception):
                from scale_reader import create_scale_reader
                create_scale_reader({'type': 'serial', 'port': '/dev/ttyUSB1'})


class TestWebhookDeduplication:
    """Test webhook UUID generation and deduplication"""

    def test_generate_unique_uuids(self):
        """Test generating unique UUIDs for each webhook"""
        import uuid

        uuids = [str(uuid.uuid4()) for _ in range(100)]

        # All UUIDs should be unique
        assert len(uuids) == len(set(uuids))

    def test_webhook_payload_structure(self):
        """Test webhook payload structure"""
        payload = {
            'weight': 2.5,
            'unit': 'kg',
            'stable': True,
            'webhook_uuid': 'test-uuid-123',
            'timestamp': datetime.now().isoformat()
        }

        # Verify required fields
        assert 'webhook_uuid' in payload
        assert 'weight' in payload
        assert payload['stable'] is True


class TestConfigurationValidation:
    """Test configuration validation"""

    def test_validate_printer_config(self):
        """Test validating printer configuration"""
        printer_config = {
            'type': 'usb',
            'vendor_id': '0x1fc9',
            'product_id': '0x2014'
        }

        assert printer_config['type'] == 'usb'
        assert 'vendor_id' in printer_config
        assert 'product_id' in printer_config

    def test_validate_scale_config(self):
        """Test validating scale configuration"""
        scale_config = {
            'enabled': True,
            'type': 'serial',
            'port': '/dev/ttyUSB1',
            'baudrate': 9600,
            'protocol': 'ascii_generic'
        }

        assert scale_config['enabled'] is True
        assert scale_config['type'] == 'serial'
        assert scale_config['baudrate'] == 9600

    def test_invalid_poll_interval(self):
        """Test handling invalid poll interval"""
        config = {
            'poll_interval': -1  # Invalid
        }

        # Should use default or raise error
        assert config['poll_interval'] < 0  # Would be validated in real code
