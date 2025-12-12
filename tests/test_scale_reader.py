#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for scale_reader.py

Run with: pytest tests/test_scale_reader.py -v
"""

import pytest
import sys
from unittest.mock import Mock, MagicMock, patch
from dataclasses import dataclass

# Add src to path for imports
sys.path.insert(0, 'src')

from scale_reader import (
    ScaleReading,
    WeightUnit,
    ScaleReader,
    SerialScaleReader,
    create_scale_reader
)


class TestScaleReading:
    """Test ScaleReading dataclass"""

    def test_scale_reading_creation(self):
        """Test creating a ScaleReading object"""
        reading = ScaleReading(
            weight=2.5,
            unit=WeightUnit.KG,
            stable=True
        )

        assert reading.weight == 2.5
        assert reading.unit == WeightUnit.KG
        assert reading.stable is True

    def test_scale_reading_default_stable(self):
        """Test ScaleReading default stable value"""
        reading = ScaleReading(
            weight=1.0,
            unit=WeightUnit.LB
        )

        assert reading.stable is False

    def test_weight_unit_values(self):
        """Test WeightUnit enum values"""
        assert WeightUnit.KG.value == "kg"
        assert WeightUnit.LB.value == "lb"
        assert WeightUnit.G.value == "g"


class TestSerialScaleReader:
    """Test SerialScaleReader class"""

    @pytest.fixture
    def mock_serial(self):
        """Create mock serial connection"""
        with patch('scale_reader.serial.Serial') as mock:
            serial_instance = MagicMock()
            serial_instance.is_open = True
            mock.return_value = serial_instance
            yield serial_instance

    @pytest.fixture
    def scale_config(self):
        """Standard scale configuration"""
        return {
            'port': '/dev/ttyUSB0',
            'baudrate': 9600,
            'protocol': 'ascii_generic',
            'timeout': 1.0
        }

    def test_serial_scale_creation(self, mock_serial, scale_config):
        """Test creating a SerialScaleReader"""
        scale = SerialScaleReader(scale_config)

        assert scale.port == '/dev/ttyUSB0'
        assert scale.baudrate == 9600
        assert scale.protocol == 'ascii_generic'
        assert scale.timeout == 1.0

    def test_serial_scale_read_ascii_generic_stable(self, mock_serial, scale_config):
        """Test reading stable weight from ASCII generic protocol"""
        mock_serial.readline.return_value = b'  2.500 kg\r\n'

        scale = SerialScaleReader(scale_config)
        reading = scale.read()

        assert reading is not None
        assert reading.weight == 2.5
        assert reading.unit == WeightUnit.KG
        assert reading.stable is True

    def test_serial_scale_read_ascii_generic_unstable(self, mock_serial, scale_config):
        """Test reading unstable weight (negative value)"""
        mock_serial.readline.return_value = b'? 2.500 kg\r\n'

        scale = SerialScaleReader(scale_config)
        reading = scale.read()

        # Unstable readings might be marked as unstable
        assert reading is not None
        assert reading.weight == 2.5

    def test_serial_scale_read_grams(self, mock_serial, scale_config):
        """Test reading weight in grams"""
        mock_serial.readline.return_value = b'  500 g\r\n'

        scale = SerialScaleReader(scale_config)
        reading = scale.read()

        assert reading is not None
        assert reading.weight == 500.0
        assert reading.unit == WeightUnit.G

    def test_serial_scale_read_pounds(self, mock_serial, scale_config):
        """Test reading weight in pounds"""
        mock_serial.readline.return_value = b'  5.5 lb\r\n'

        scale = SerialScaleReader(scale_config)
        reading = scale.read()

        assert reading is not None
        assert reading.weight == 5.5
        assert reading.unit == WeightUnit.LB

    def test_serial_scale_read_empty_line(self, mock_serial, scale_config):
        """Test reading empty line returns None"""
        mock_serial.readline.return_value = b''

        scale = SerialScaleReader(scale_config)
        reading = scale.read()

        assert reading is None

    def test_serial_scale_read_invalid_format(self, mock_serial, scale_config):
        """Test reading invalid format returns None"""
        mock_serial.readline.return_value = b'invalid data\r\n'

        scale = SerialScaleReader(scale_config)
        reading = scale.read()

        assert reading is None

    def test_serial_scale_close(self, mock_serial, scale_config):
        """Test closing serial connection"""
        scale = SerialScaleReader(scale_config)
        scale.close()

        mock_serial.close.assert_called_once()

    def test_serial_scale_context_manager(self, mock_serial, scale_config):
        """Test using scale as context manager"""
        with SerialScaleReader(scale_config) as scale:
            assert scale is not None

        mock_serial.close.assert_called_once()

    def test_serial_connection_error(self, scale_config):
        """Test handling serial connection error"""
        with patch('scale_reader.serial.Serial') as mock:
            mock.side_effect = Exception("Serial port not found")

            with pytest.raises(Exception):
                SerialScaleReader(scale_config)

    def test_serial_scale_zero_weight(self, mock_serial, scale_config):
        """Test reading zero weight"""
        mock_serial.readline.return_value = b'  0.000 kg\r\n'

        scale = SerialScaleReader(scale_config)
        reading = scale.read()

        assert reading is not None
        assert reading.weight == 0.0
        assert reading.unit == WeightUnit.KG

    def test_serial_scale_negative_weight(self, mock_serial, scale_config):
        """Test reading negative weight (tare)"""
        mock_serial.readline.return_value = b' -0.100 kg\r\n'

        scale = SerialScaleReader(scale_config)
        reading = scale.read()

        assert reading is not None
        assert reading.weight == -0.1
        assert reading.unit == WeightUnit.KG


class TestCreateScaleReader:
    """Test create_scale_reader factory function"""

    def test_create_serial_scale(self):
        """Test creating serial scale reader"""
        config = {
            'type': 'serial',
            'port': '/dev/ttyUSB0',
            'baudrate': 9600,
            'protocol': 'ascii_generic',
            'timeout': 1.0
        }

        with patch('scale_reader.SerialScaleReader') as mock:
            scale = create_scale_reader(config)
            mock.assert_called_once_with(config)

    def test_create_unknown_type(self):
        """Test creating scale with unknown type returns None"""
        config = {
            'type': 'bluetooth',  # Not implemented
            'port': '/dev/ttyUSB0'
        }

        scale = create_scale_reader(config)
        assert scale is None

    def test_create_missing_type(self):
        """Test creating scale with missing type returns None"""
        config = {
            'port': '/dev/ttyUSB0'
        }

        scale = create_scale_reader(config)
        assert scale is None


class TestScaleReaderIntegration:
    """Integration tests for scale reading workflows"""

    @pytest.fixture
    def mock_serial(self):
        """Create mock serial connection"""
        with patch('scale_reader.serial.Serial') as mock:
            serial_instance = MagicMock()
            serial_instance.is_open = True
            mock.return_value = serial_instance
            yield serial_instance

    def test_continuous_reading_workflow(self, mock_serial):
        """Test reading multiple weights in sequence"""
        readings = [
            b'  0.000 kg\r\n',
            b'  1.250 kg\r\n',
            b'  2.500 kg\r\n',
            b'  2.500 kg\r\n',
        ]
        mock_serial.readline.side_effect = readings

        config = {
            'type': 'serial',
            'port': '/dev/ttyUSB0',
            'baudrate': 9600,
            'protocol': 'ascii_generic',
            'timeout': 1.0
        }

        scale = create_scale_reader(config)
        results = []

        for _ in range(4):
            reading = scale.read()
            if reading:
                results.append(reading.weight)

        assert results == [0.0, 1.25, 2.5, 2.5]
        scale.close()

    def test_weight_change_detection(self, mock_serial):
        """Test detecting weight changes"""
        readings = [
            b'  1.000 kg\r\n',
            b'  1.000 kg\r\n',
            b'  2.500 kg\r\n',  # Change!
            b'  2.500 kg\r\n',
        ]
        mock_serial.readline.side_effect = readings

        config = {
            'type': 'serial',
            'port': '/dev/ttyUSB0',
            'baudrate': 9600,
            'protocol': 'ascii_generic',
            'timeout': 1.0
        }

        scale = create_scale_reader(config)
        prev_weight = None
        changes = []

        for _ in range(4):
            reading = scale.read()
            if reading and reading.weight != prev_weight:
                changes.append(reading.weight)
                prev_weight = reading.weight

        assert changes == [1.0, 2.5]
        scale.close()


class TestScaleReaderErrorHandling:
    """Test error handling and edge cases"""

    @pytest.fixture
    def mock_serial(self):
        """Create mock serial connection"""
        with patch('scale_reader.serial.Serial') as mock:
            serial_instance = MagicMock()
            serial_instance.is_open = True
            mock.return_value = serial_instance
            yield serial_instance

    def test_serial_timeout(self, mock_serial):
        """Test handling serial timeout"""
        mock_serial.readline.return_value = b''

        config = {
            'type': 'serial',
            'port': '/dev/ttyUSB0',
            'baudrate': 9600,
            'protocol': 'ascii_generic',
            'timeout': 0.1
        }

        scale = create_scale_reader(config)
        reading = scale.read()

        assert reading is None

    def test_serial_decode_error(self, mock_serial):
        """Test handling decode errors"""
        mock_serial.readline.return_value = b'\xff\xfe invalid utf-8'

        config = {
            'type': 'serial',
            'port': '/dev/ttyUSB0',
            'baudrate': 9600,
            'protocol': 'ascii_generic',
            'timeout': 1.0
        }

        scale = create_scale_reader(config)
        reading = scale.read()

        # Should handle decode error gracefully
        assert reading is None

    def test_malformed_weight_data(self, mock_serial):
        """Test handling malformed weight data"""
        test_cases = [
            b'  abc kg\r\n',  # Non-numeric weight
            b'  2.5\r\n',     # Missing unit
            b'kg\r\n',        # Missing weight
            b'  2.5 oz\r\n',  # Unknown unit
        ]

        config = {
            'type': 'serial',
            'port': '/dev/ttyUSB0',
            'baudrate': 9600,
            'protocol': 'ascii_generic',
            'timeout': 1.0
        }

        for test_data in test_cases:
            mock_serial.readline.return_value = test_data
            scale = create_scale_reader(config)
            reading = scale.read()

            # All malformed data should return None
            assert reading is None, f"Failed for: {test_data}"
