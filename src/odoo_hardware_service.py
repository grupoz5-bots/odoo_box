#!/usr/bin/env python3
"""
Odoo Hardware Service - Complete POS hardware integration service
Supports both printing (ESC/POS) and scale reading (USB HID, RS-232)

Installation:
    sudo cp odoo_hardware_service.py /usr/local/bin/
    sudo cp scale_reader.py /usr/local/bin/
    sudo chmod +x /usr/local/bin/odoo_hardware_service.py
    sudo cp odoo-hardware-service.service /etc/systemd/system/
    sudo systemctl enable --now odoo-hardware-service
"""

import os
import sys
import requests
import base64
import time
import json
import logging
import signal
import threading
from datetime import datetime, timezone
from pathlib import Path

# Import scale reader module
try:
    from scale_reader import create_scale_reader, WeightReading
    SCALE_SUPPORT = True
except ImportError:
    SCALE_SUPPORT = False
    logging.warning("scale_reader module not found - scale support disabled")

# Configuration file path
CONFIG_FILE = os.environ.get('ODOO_HARDWARE_CONFIG', '/etc/odoo-hardware-service/config.json')

# Default configuration
DEFAULT_CONFIG = {
    'odoo_url': 'http://localhost:8069',
    'database': None,  # Required for multi-database Odoo setups
    'station_id': 1,
    'poll_interval': 5,
    'printer': {
        'type': 'usb',
        'vendor_id': '0x1fc9',
        'product_id': '0x2014'
    },
    'scale': {
        'enabled': False,
        'type': 'serial',
        'port': '/dev/ttyUSB1',
        'baudrate': 9600,
        'protocol': 'ascii_generic',
        'read_interval': 0.5,  # Read weight every 500ms
        'webhook_on_change': True  # Only send webhook when weight changes
    },
    'log_level': 'INFO'
}   

# Global flags and state
shutdown_flag = False
scale_reader = None
last_weight = None
weight_lock = threading.Lock()
http_session = None  # Reusable HTTP session for connection pooling


def signal_handler(signum, frame):
    """Handle shutdown signals gracefully"""
    global shutdown_flag
    logger.info(f"Received signal {signum}, shutting down gracefully...")
    shutdown_flag = True


def load_config():
    """Load configuration from file or use defaults"""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                config = json.load(f)
                logging.info(f"Loaded configuration from {CONFIG_FILE}")
                # Merge with defaults (deep merge for nested dicts)
                merged = DEFAULT_CONFIG.copy()
                merged.update(config)
                # Merge nested printer config
                if 'printer' in config:
                    merged['printer'] = {**DEFAULT_CONFIG['printer'], **config['printer']}
                # Merge nested scale config
                if 'scale' in config:
                    merged['scale'] = {**DEFAULT_CONFIG['scale'], **config['scale']}
                return merged
        except Exception as e:
            logging.warning(f"Failed to load config from {CONFIG_FILE}: {e}")
            logging.info("Using default configuration")
    else:
        logging.warning(f"Config file not found: {CONFIG_FILE}")
        logging.info("Using default configuration")
    return DEFAULT_CONFIG.copy()


def setup_logging(config):
    """Setup logging configuration"""
    log_level = getattr(logging, config.get('log_level', 'INFO'))

    # Force reconfigure logging (basicConfig doesn't work after first log message)
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Clear existing handlers and add new one with correct format
    root_logger.handlers.clear()
    handler = logging.StreamHandler()
    handler.setLevel(log_level)
    formatter = logging.Formatter(
        '%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    handler.setFormatter(formatter)
    root_logger.addHandler(handler)

    return logging.getLogger(__name__)


def get_printer(config):
    """Initialize ESC/POS printer connection"""
    try:
        from escpos.printer import Usb, Serial, Network

        printer_config = config.get('printer', {})
        printer_type = printer_config.get('type', 'usb')

        if printer_type == 'usb':
            vendor_id = int(printer_config.get('vendor_id', '0x1fc9'), 16)
            product_id = int(printer_config.get('product_id', '0x2014'), 16)

            logger.info(f"Connecting to USB printer (vendor: {hex(vendor_id)}, product: {hex(product_id)})")
            return Usb(vendor_id, product_id)

        elif printer_type == 'serial':
            device = printer_config.get('device', '/dev/ttyUSB1')
            baudrate = printer_config.get('baudrate', 9600)

            logger.info(f"Connecting to serial printer at {device} ({baudrate} baud)")
            return Serial(devfile=device, baudrate=baudrate)

        elif printer_type == 'network':
            host = printer_config.get('host', '192.168.1.100')
            port = printer_config.get('port', 9100)

            logger.info(f"Connecting to network printer at {host}:{port}")
            return Network(host, port)

        else:
            logger.error(f"Unknown printer type: {printer_type}")
            return None

    except ImportError:
        logger.error("python-escpos not installed. Install with: pip install python-escpos")
        return None
    except Exception as e:
        logger.error(f"Failed to initialize printer: {e}")
        return None


def get_scale(config):
    """Initialize scale reader"""
    if not SCALE_SUPPORT:
        logger.warning("Scale support not available (scale_reader module not found)")
        return None

    scale_config = config.get('scale', {})

    if not scale_config.get('enabled', False):
        logger.info("Scale support disabled in configuration")
        return None

    try:
        reader = create_scale_reader(scale_config)
        if reader:
            logger.info(f"Scale reader initialized: {scale_config.get('type')}")
        else:
            logger.warning("Failed to create scale reader")
        return reader
    except Exception as e:
        logger.error(f"Failed to initialize scale: {e}")
        return None


def poll_queue(config):
    """Poll Odoo for pending print jobs"""
    try:
        odoo_url = config['odoo_url']
        station_id = config['station_id']
        database = config.get('database')

        params = {'limit': 10}
        if database:
            params['db'] = database

        response = requests.get(
            f"{odoo_url}/pos/api/queue/{station_id}",
            params=params,
            timeout=5
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error(f"Failed to poll queue: {e}")
        return []


def print_job(job, printer, config):
    """Print a job to the physical printer"""
    job_id = job['job_id']
    receipt_data = job['receipt_data']

    try:
        # Decode base64 ESC/POS bytes
        receipt_bytes = base64.b64decode(receipt_data)

        logger.info(f"Printing job {job_id} ({len(receipt_bytes)} bytes)")

        if printer is None:
            logger.warning("No printer available, simulating print")
            # Simulate successful print
            time.sleep(0.5)
            return True, "Simulated print (no printer configured)"

        # Send raw bytes to printer
        printer._raw(receipt_bytes)

        logger.info(f"Successfully printed job {job_id}")
        return True, "Print successful"

    except Exception as e:
        error_msg = f"Print failed: {str(e)}"
        logger.error(f"Failed to print job {job_id}: {e}")
        return False, error_msg


def send_completion_webhook(job_id, success, message, config):
    """Send print completion webhook back to Odoo"""
    try:
        odoo_url = config['odoo_url']
        station_id = config['station_id']
        database = config.get('database')

        payload = {
            'jsonrpc': '2.0',
            'method': 'call',
            'params': {
                'job_id': job_id,
                'status': 'printed' if success else 'failed',
                'message': message,
                'timestamp': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                'webhook_uuid': f'service-{job_id}-{int(time.time())}'
            }
        }

        url = f"{odoo_url}/pos/api/webhook/print-job/{station_id}/result"
        if database:
            url += f"?db={database}"

        response = requests.post(
            url,
            json=payload,
            headers={'Content-Type': 'application/json'},
            timeout=5
        )

        if response.status_code == 200:
            result = response.json()
            if result.get('result', {}).get('acknowledged'):
                logger.debug(f"Print webhook acknowledged for {job_id}")
            else:
                logger.warning(f"Print webhook not acknowledged: {result}")
        else:
            logger.warning(f"Print webhook failed with status {response.status_code}")

    except Exception as e:
        logger.error(f"Failed to send print webhook for {job_id}: {e}")


def send_weight_webhook(reading: 'WeightReading', config):
    """Send weight reading webhook to Odoo"""
    global http_session
    try:
        odoo_url = config['odoo_url']
        station_id = config['station_id']
        database = config.get('database')

        payload = {
            'jsonrpc': '2.0',
            'method': 'call',
            'params': {
                'weight': reading.weight,
                'unit': reading.unit.value,
                'stable': reading.stable,
                'timestamp': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                'webhook_uuid': f'weight-{station_id}-{int(reading.timestamp * 1000)}'
            }
        }

        url = f"{odoo_url}/pos/api/webhook/scale/{station_id}/weight"
        if database:
            url += f"?db={database}"

        # Use session for connection pooling (faster)
        session = http_session or requests
        response = session.post(
            url,
            json=payload,
            headers={'Content-Type': 'application/json'},
            timeout=2  # Reduced timeout for faster response
        )

        if response.status_code == 200:
            result = response.json()
            if result.get('result', {}).get('acknowledged'):
                logger.debug(f"Weight webhook acknowledged: {reading.weight:.3f}kg (stable: {reading.stable})")
            else:
                logger.warning(f"Weight webhook not acknowledged: {result}")
        else:
            logger.warning(f"Weight webhook failed with status {response.status_code}")

    except Exception as e:
        logger.error(f"Failed to send weight webhook: {e}")


def scale_reading_loop(config):
    """
    Background thread for continuous scale reading
    Reads weight and sends webhooks to Odoo
    """
    global shutdown_flag, scale_reader, last_weight, weight_lock

    logger.info("Scale reading thread started")

    scale_config = config.get('scale', {})
    read_interval = scale_config.get('read_interval', 0.5)
    webhook_on_change = scale_config.get('webhook_on_change', True)
    change_threshold = scale_config.get('change_threshold', 0.01)  # 10g minimum change

    last_stable = False  # Track previous stability state

    while not shutdown_flag:
        try:
            if scale_reader is None:
                logger.warning("Scale reader not initialized, retrying...")
                time.sleep(5)
                scale_reader = get_scale(config)
                continue

            # Read current weight
            reading = scale_reader.read()

            if reading:
                logger.debug(f"Scale read: {reading.weight:.3f}kg (stable: {reading.stable})")

                with weight_lock:
                    # Check if weight changed significantly
                    weight_changed = (
                        last_weight is None or
                        abs(reading.weight - last_weight) >= change_threshold
                    )

                    # Also send webhook when weight BECOMES stable (transition from unstable to stable)
                    became_stable = reading.stable and not last_stable

                    if weight_changed or became_stable or not webhook_on_change:
                        # Send webhook to Odoo - always log at INFO level for visibility
                        if became_stable:
                            logger.info(f"Weight STABLE: {reading.weight:.3f}kg -> sending webhook")
                        elif weight_changed:
                            prev = f"{last_weight:.3f}" if last_weight is not None else "None"
                            logger.info(f"Weight CHANGED: {prev}kg -> {reading.weight:.3f}kg -> sending webhook")
                        else:
                            logger.info(f"Weight update: {reading.weight:.3f}kg (stable: {reading.stable}) -> sending webhook")
                        send_weight_webhook(reading, config)
                        last_weight = reading.weight
                    else:
                        # Weight hasn't changed enough - keep as debug
                        logger.debug(f"Weight unchanged at {reading.weight:.3f}kg (diff < {change_threshold}kg)")

                    last_stable = reading.stable
            else:
                logger.warning("Scale read returned None")

            time.sleep(read_interval)

        except Exception as e:
            logger.error(f"Error in scale reading loop: {e}")
            time.sleep(read_interval)

    logger.info("Scale reading thread stopped")


def print_polling_loop(config, printer):
    """
    Main thread for print job polling
    Polls Odoo queue and prints jobs
    """
    global shutdown_flag

    logger.info("Print polling thread started")

    consecutive_errors = 0
    max_consecutive_errors = 10

    while not shutdown_flag:
        try:
            jobs = poll_queue(config)

            if jobs:
                logger.info(f"Found {len(jobs)} print job(s)")

                for job in jobs:
                    if shutdown_flag:
                        break

                    job_id = job['job_id']
                    success, message = print_job(job, printer, config)
                    send_completion_webhook(job_id, success, message, config)

                consecutive_errors = 0

            time.sleep(config['poll_interval'])

        except KeyboardInterrupt:
            logger.info("Keyboard interrupt received in print loop")
            break
        except Exception as e:
            consecutive_errors += 1
            logger.error(f"Error in print polling loop: {e}")

            if consecutive_errors >= max_consecutive_errors:
                logger.critical(f"Too many consecutive errors ({consecutive_errors}), shutting down")
                break

            time.sleep(config['poll_interval'])

    logger.info("Print polling thread stopped")


def main():
    """Main service entry point"""
    global logger, shutdown_flag, scale_reader, http_session

    # Load configuration
    config = load_config()
    logger = setup_logging(config)

    # Create HTTP session for connection pooling (much faster than new connections)
    http_session = requests.Session()

    logger.info("=" * 70)
    logger.info("Odoo Hardware Service Starting")
    logger.info("=" * 70)
    logger.info(f"Odoo URL: {config['odoo_url']}")
    logger.info(f"Station ID: {config['station_id']}")
    logger.info(f"Poll Interval: {config['poll_interval']}s")
    logger.info(f"Printer: {config.get('printer', {}).get('type', 'not configured')}")
    logger.info(f"Scale: {'enabled' if config.get('scale', {}).get('enabled') else 'disabled'}")

    # Register signal handlers for graceful shutdown
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)

    # Initialize printer
    printer = get_printer(config)
    if printer is None:
        logger.warning("Running in simulation mode (no printer)")
    else:
        logger.info("Printer initialized successfully")

    # Initialize scale (if enabled)
    if config.get('scale', {}).get('enabled'):
        scale_reader = get_scale(config)
        if scale_reader:
            logger.info("Scale initialized successfully")
        else:
            logger.warning("Scale initialization failed, will retry in background thread")

    logger.info("Service ready, starting polling loops...")
    logger.info("=" * 70)

    # Start scale reading thread if scale is enabled
    scale_thread = None
    if config.get('scale', {}).get('enabled'):
        scale_thread = threading.Thread(
            target=scale_reading_loop,
            args=(config,),
            daemon=True,
            name="ScaleReader"
        )
        scale_thread.start()
        logger.info("Scale reading thread started")

    # Run print polling in main thread
    try:
        print_polling_loop(config, printer)
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received")

    # Cleanup
    shutdown_flag = True

    if scale_thread and scale_thread.is_alive():
        logger.info("Waiting for scale thread to stop...")
        scale_thread.join(timeout=5)

    if scale_reader:
        try:
            scale_reader.close()
            logger.info("Scale reader closed")
        except Exception as e:
            logger.error(f"Error closing scale reader: {e}")

    if http_session:
        http_session.close()
        logger.info("HTTP session closed")

    logger.info("=" * 70)
    logger.info("Odoo Hardware Service Stopped")
    logger.info("=" * 70)


if __name__ == '__main__':
    main()
