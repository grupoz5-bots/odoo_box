#!/usr/bin/env python3
"""
Scale Reader Module for Odoo POS Hardware Integration
Supports USB HID and RS-232 scales with multiple protocols
"""

import logging
import time
import struct
from typing import Optional, Dict, Any, Callable
from dataclasses import dataclass
from enum import Enum

# Optional imports - will check availability at runtime
try:
    import serial
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False
    logging.warning("pyserial not available - RS-232 scales not supported")

try:
    import hid
    HID_AVAILABLE = True
except ImportError:
    HID_AVAILABLE = False
    logging.warning("hidapi not available - USB HID scales not supported")


class ScaleProtocol(Enum):
    """Supported scale communication protocols"""
    TOLEDO_8217 = "toledo_8217"  # Mettler Toledo 8217 protocol
    TOLEDO_GENERIC = "toledo_generic"  # Generic Toledo ASCII
    ASCII_GENERIC = "ascii_generic"  # Generic ASCII weight output
    BINARY_GENERIC = "binary_generic"  # Generic binary protocol
    AUTO_DETECT = "auto"  # Auto-detection


class WeightUnit(Enum):
    """Weight units"""
    GRAMS = "g"
    KILOGRAMS = "kg"
    POUNDS = "lb"
    OUNCES = "oz"


@dataclass
class WeightReading:
    """Weight reading from scale"""
    weight: float
    unit: WeightUnit
    stable: bool  # True if weight is stable/settled
    timestamp: float
    raw_data: bytes = b''

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'weight': self.weight,
            'unit': self.unit.value,
            'stable': self.stable,
            'timestamp': self.timestamp
        }


class ScaleReader:
    """
    Base class for scale readers
    Handles weight reading and stability detection
    """

    def __init__(self, stability_threshold: float = 0.01, stability_timeout: float = 2.0):
        """
        Args:
            stability_threshold: Max weight change to consider stable (in kg)
            stability_timeout: Seconds to wait for stability
        """
        self.stability_threshold = stability_threshold
        self.stability_timeout = stability_timeout
        self.last_weight: Optional[float] = None
        self.last_stable_time: Optional[float] = None
        self.logger = logging.getLogger(self.__class__.__name__)

    def read(self) -> Optional[WeightReading]:
        """Read current weight from scale - must be implemented by subclass"""
        raise NotImplementedError

    def is_stable(self, current_weight: float) -> bool:
        """
        Check if weight is stable
        Returns True if weight hasn't changed by more than threshold for stability_timeout
        """
        now = time.time()

        if self.last_weight is None:
            self.last_weight = current_weight
            self.last_stable_time = now
            return False

        weight_diff = abs(current_weight - self.last_weight)

        if weight_diff > self.stability_threshold:
            # Weight changed significantly
            self.last_weight = current_weight
            self.last_stable_time = now
            return False
        else:
            # Weight stable, check if enough time has passed
            time_stable = now - self.last_stable_time
            return time_stable >= self.stability_timeout

    def close(self):
        """Close connection to scale"""
        pass


class SerialScaleReader(ScaleReader):
    """
    RS-232 Serial scale reader
    Supports multiple protocols: Toledo, generic ASCII
    """

    def __init__(self, port: str, baudrate: int = 9600,
                 protocol: ScaleProtocol = ScaleProtocol.ASCII_GENERIC,
                 timeout: float = 1.0, **kwargs):
        """
        Args:
            port: Serial port path (e.g., '/dev/ttyUSB0', 'COM3')
            baudrate: Baud rate (9600, 19200, etc.)
            protocol: Scale protocol
            timeout: Read timeout in seconds
        """
        super().__init__(**kwargs)

        if not SERIAL_AVAILABLE:
            raise RuntimeError("pyserial not installed - cannot use serial scales")

        self.port = port
        self.baudrate = baudrate
        self.protocol = protocol
        self.timeout = timeout
        self.serial: Optional[serial.Serial] = None

        self._connect()

    def _connect(self):
        """Connect to serial port"""
        try:
            self.serial = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=self.timeout
            )
            self.logger.info(f"Connected to serial scale at {self.port} ({self.baudrate} baud)")
        except serial.SerialException as e:
            self.logger.error(f"Failed to connect to serial port {self.port}: {e}")
            raise

    def read(self) -> Optional[WeightReading]:
        """Read weight from serial scale"""
        if not self.serial or not self.serial.is_open:
            return None

        try:
            # Read raw bytes directly, get the latest complete line
            # Read all available data
            data = b''
            while True:
                chunk = self.serial.read(self.serial.in_waiting or 1)
                if not chunk:
                    break
                data += chunk
                # Stop when we have at least one complete line
                if b'\n' in data or b'\r' in data:
                    # Keep reading briefly to get more recent data
                    time.sleep(0.05)
                    more = self.serial.read(self.serial.in_waiting)
                    if more:
                        data += more
                    break

            if not data:
                return None

            # Split and get the last complete line
            lines = data.replace(b'\r\n', b'\n').replace(b'\r', b'\n').split(b'\n')
            lines = [l.strip() for l in lines if l.strip()]
            if not lines:
                return None
            line = lines[-1]  # Last (most recent) reading

            # Parse based on protocol
            if self.protocol == ScaleProtocol.TOLEDO_8217:
                return self._parse_toledo_8217(line)
            elif self.protocol == ScaleProtocol.ASCII_GENERIC:
                return self._parse_ascii_generic(line)
            else:
                self.logger.warning(f"Unsupported protocol: {self.protocol}")
                return None

        except Exception as e:
            self.logger.error(f"Error reading from scale: {e}")
            return None

    def _parse_toledo_8217(self, data: bytes) -> Optional[WeightReading]:
        """
        Parse Toledo 8217 protocol
        Format: STX + Status + Weight + Unit + ETX
        Example: b'\x02S     1.234kg\x03'
        """
        try:
            # Strip STX/ETX if present
            data = data.strip(b'\x02\x03\r\n ')
            text = data.decode('ascii')

            # Extract status (first char)
            status = text[0] if text else ''

            # Parse weight value and unit
            # Format: "S     1.234kg" or "S  1234g"
            parts = text[1:].strip().split()
            if not parts:
                return None

            weight_str = parts[0]

            # Extract numeric value and unit
            weight_val = ''
            unit_str = ''
            for char in weight_str:
                if char.isdigit() or char in '.-':
                    weight_val += char
                else:
                    unit_str += char

            weight = float(weight_val) if weight_val else 0.0

            # Convert unit
            unit = WeightUnit.KILOGRAMS
            if 'g' in unit_str.lower() and 'k' not in unit_str.lower():
                unit = WeightUnit.GRAMS
                weight = weight / 1000.0  # Convert to kg for consistency
            elif 'lb' in unit_str.lower():
                unit = WeightUnit.POUNDS
                weight = weight * 0.453592  # Convert to kg

            stable = self.is_stable(weight)

            return WeightReading(
                weight=weight,
                unit=WeightUnit.KILOGRAMS,  # Normalize to kg
                stable=stable,
                timestamp=time.time(),
                raw_data=data
            )

        except Exception as e:
            self.logger.error(f"Error parsing Toledo 8217 data: {e}, data: {data}")
            return None

    def _parse_ascii_generic(self, data: bytes) -> Optional[WeightReading]:
        """
        Parse generic ASCII weight output
        Expects format like: "1.234" or "1234g" or "1.234kg"
        """
        try:
            text = data.decode('ascii').strip()

            # Extract numeric value
            weight_str = ''
            unit_str = ''
            for char in text:
                if char.isdigit() or char in '.-':
                    weight_str += char
                elif char.isalpha():
                    unit_str += char

            if not weight_str:
                return None

            weight = float(weight_str)

            # Determine unit
            unit = WeightUnit.KILOGRAMS
            unit_lower = unit_str.lower()

            if 'g' in unit_lower and 'k' not in unit_lower:
                # Grams
                weight = weight / 1000.0
            elif 'lb' in unit_lower:
                # Pounds
                weight = weight * 0.453592
            elif 'oz' in unit_lower:
                # Ounces
                weight = weight * 0.0283495

            stable = self.is_stable(weight)

            return WeightReading(
                weight=weight,
                unit=WeightUnit.KILOGRAMS,
                stable=stable,
                timestamp=time.time(),
                raw_data=data
            )

        except Exception as e:
            self.logger.error(f"Error parsing ASCII data: {e}, data: {data}")
            return None

    def close(self):
        """Close serial connection"""
        if self.serial and self.serial.is_open:
            self.serial.close()
            self.logger.info(f"Closed serial connection to {self.port}")


class USBHIDScaleReader(ScaleReader):
    """
    USB HID scale reader
    Supports USB scales that use HID protocol
    """

    def __init__(self, vendor_id: int, product_id: int, **kwargs):
        """
        Args:
            vendor_id: USB vendor ID (e.g., 0x0eb8 for Mettler Toledo)
            product_id: USB product ID
        """
        super().__init__(**kwargs)

        if not HID_AVAILABLE:
            raise RuntimeError("hidapi not installed - cannot use USB HID scales")

        self.vendor_id = vendor_id
        self.product_id = product_id
        self.device: Optional[hid.device] = None

        self._connect()

    def _connect(self):
        """Connect to USB HID device"""
        try:
            self.device = hid.device()
            self.device.open(self.vendor_id, self.product_id)
            self.device.set_nonblocking(1)

            manufacturer = self.device.get_manufacturer_string()
            product = self.device.get_product_string()
            self.logger.info(f"Connected to USB HID scale: {manufacturer} {product}")

        except Exception as e:
            self.logger.error(f"Failed to connect to USB HID scale {self.vendor_id:04x}:{self.product_id:04x}: {e}")
            raise

    def read(self) -> Optional[WeightReading]:
        """Read weight from USB HID scale"""
        if not self.device:
            return None

        try:
            # Read HID report (typical USB scale report is 6-8 bytes)
            data = self.device.read(64, timeout_ms=100)
            if not data:
                return None

            # Parse HID report
            # Standard USB scale report format (6 bytes):
            # Byte 0: Report ID
            # Byte 1: Status (bit flags)
            # Byte 2: Unit (1=mg, 2=g, 3=kg, etc.)
            # Bytes 3-4: Weight (little-endian signed integer)
            # Byte 5: Decimal point position

            if len(data) < 6:
                return None

            status = data[1]
            unit_code = data[2]
            weight_raw = struct.unpack('<h', bytes(data[3:5]))[0]  # Signed 16-bit
            decimal_pos = data[5]

            # Check if scale is ready (bit 4 of status)
            if status & 0x10:  # Negative weight
                weight_raw = -weight_raw

            # Apply decimal point
            weight = weight_raw / (10 ** decimal_pos)

            # Convert to kilograms based on unit code
            # 1=mg, 2=g, 3=kg, 11=oz, 12=lb
            if unit_code == 1:  # mg
                weight = weight / 1_000_000
            elif unit_code == 2:  # g
                weight = weight / 1000
            elif unit_code == 3:  # kg
                pass
            elif unit_code == 11:  # oz
                weight = weight * 0.0283495
            elif unit_code == 12:  # lb
                weight = weight * 0.453592

            stable = self.is_stable(weight)

            return WeightReading(
                weight=weight,
                unit=WeightUnit.KILOGRAMS,
                stable=stable,
                timestamp=time.time(),
                raw_data=bytes(data)
            )

        except Exception as e:
            self.logger.error(f"Error reading from USB HID scale: {e}")
            return None

    def close(self):
        """Close USB HID connection"""
        if self.device:
            self.device.close()
            self.logger.info(f"Closed USB HID scale connection")


def create_scale_reader(config: Dict[str, Any]) -> Optional[ScaleReader]:
    """
    Factory function to create appropriate scale reader based on config

    Args:
        config: Scale configuration dictionary
            For serial: {'type': 'serial', 'port': '/dev/ttyUSB0', 'baudrate': 9600, 'protocol': 'toledo_8217'}
            For USB HID: {'type': 'usb_hid', 'vendor_id': '0x0eb8', 'product_id': '0x0001'}

    Returns:
        ScaleReader instance or None if config invalid
    """
    scale_type = config.get('type', '').lower()

    try:
        if scale_type == 'serial' or scale_type == 'rs232':
            if not SERIAL_AVAILABLE:
                logging.error("Serial scale requested but pyserial not installed")
                return None

            port = config.get('port')
            if not port:
                logging.error("Serial port not specified in scale config")
                return None

            baudrate = config.get('baudrate', 9600)
            protocol_str = config.get('protocol', 'ascii_generic')

            # Convert protocol string to enum
            try:
                protocol = ScaleProtocol[protocol_str.upper()]
            except KeyError:
                logging.warning(f"Unknown protocol '{protocol_str}', using ASCII_GENERIC")
                protocol = ScaleProtocol.ASCII_GENERIC

            return SerialScaleReader(
                port=port,
                baudrate=baudrate,
                protocol=protocol,
                timeout=config.get('timeout', 1.0)
            )

        elif scale_type == 'usb_hid' or scale_type == 'usb':
            if not HID_AVAILABLE:
                logging.error("USB HID scale requested but hidapi not installed")
                return None

            vendor_id = config.get('vendor_id')
            product_id = config.get('product_id')

            if not vendor_id or not product_id:
                logging.error("USB vendor_id and product_id required for HID scale")
                return None

            # Convert hex strings to int if needed
            if isinstance(vendor_id, str):
                vendor_id = int(vendor_id, 16)
            if isinstance(product_id, str):
                product_id = int(product_id, 16)

            return USBHIDScaleReader(
                vendor_id=vendor_id,
                product_id=product_id
            )

        else:
            logging.error(f"Unknown scale type: {scale_type}")
            return None

    except Exception as e:
        logging.error(f"Failed to create scale reader: {e}")
        return None


# Example usage
if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)

    # Example 1: Serial scale (Toledo)
    # config = {
    #     'type': 'serial',
    #     'port': '/dev/ttyUSB0',
    #     'baudrate': 9600,
    #     'protocol': 'toledo_8217'
    # }

    # Example 2: USB HID scale
    # config = {
    #     'type': 'usb_hid',
    #     'vendor_id': '0x0eb8',
    #     'product_id': '0x0001'
    # }

    # reader = create_scale_reader(config)
    # if reader:
    #     try:
    #         while True:
    #             reading = reader.read()
    #             if reading:
    #                 print(f"Weight: {reading.weight:.3f} kg, Stable: {reading.stable}")
    #             time.sleep(0.5)
    #     finally:
    #         reader.close()

    print("Scale reader module loaded successfully")
    print("Available scale types: serial, usb_hid")
    print(f"pyserial available: {SERIAL_AVAILABLE}")
    print(f"hidapi available: {HID_AVAILABLE}")
