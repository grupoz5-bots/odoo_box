#!/usr/bin/env python3
"""
Odoo Print Service - Production-ready polling service for POS hardware
Polls Odoo's print queue and prints to ESC/POS printers

Installation:
    sudo cp odoo_print_service.py /usr/local/bin/
    sudo chmod +x /usr/local/bin/odoo_print_service.py
    sudo cp odoo-print-service.service /etc/systemd/system/
    sudo systemctl enable --now odoo-print-service
"""

import os
import sys
import requests
import base64
import time
import json
import logging
import signal
from datetime import datetime
from pathlib import Path

# Configuration file path
CONFIG_FILE = os.environ.get('ODOO_PRINT_CONFIG', '/etc/odoo-print-service/config.json')

# Default configuration
DEFAULT_CONFIG = {
    'odoo_url': 'http://localhost:8069',
    'database': 'pos_test',  # Odoo database name
    'station_id': 1,
    'poll_interval': 5,
    'printer': {
        'type': 'usb',
        'vendor_id': '0x1fc9',
        'product_id': '0x2014'
    },
    'log_level': 'INFO'
}

# Global flag for graceful shutdown
shutdown_flag = False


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
                # Note: logger not available yet, will log after setup
                return {**DEFAULT_CONFIG, **config}
        except Exception:
            # Note: logger not available yet, will use defaults
            pass
    return DEFAULT_CONFIG


def setup_logging(config):
    """Setup logging configuration"""
    log_level = getattr(logging, config.get('log_level', 'INFO'))
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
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
            device = printer_config.get('device', '/dev/ttyUSB0')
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


def poll_queue(config, session=None):
    """Poll Odoo for pending print jobs"""
    try:
        odoo_url = config['odoo_url']
        station_id = config['station_id']

        # Use session if provided, otherwise create one
        if session is None:
            session = requests.Session()

        response = session.get(
            f"{odoo_url}/pos/api/queue/{station_id}",
            params={'limit': 10},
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


def send_completion_webhook(job_id, success, message, config, session=None):
    """Send print completion webhook back to Odoo"""
    try:
        odoo_url = config['odoo_url']
        station_id = config['station_id']

        payload = {
            'jsonrpc': '2.0',
            'method': 'call',
            'params': {
                'job_id': job_id,
                'status': 'printed' if success else 'failed',
                'message': message,
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'webhook_uuid': f'service-{job_id}-{int(time.time())}'
            }
        }

        # Use session if provided
        if session is None:
            session = requests.Session()

        response = session.post(
            f"{odoo_url}/pos/api/webhook/print-job/{station_id}/result",
            json=payload,
            headers={'Content-Type': 'application/json'},
            timeout=5
        )

        if response.status_code == 200:
            result = response.json()
            if result.get('result', {}).get('acknowledged'):
                logger.debug(f"Webhook acknowledged for {job_id}")
            else:
                logger.warning(f"Webhook not acknowledged: {result}")
        else:
            logger.warning(f"Webhook failed with status {response.status_code}")

    except Exception as e:
        logger.error(f"Failed to send webhook for {job_id}: {e}")


def main():
    """Main service loop"""
    global logger, shutdown_flag

    # Load configuration
    config = load_config()
    logger = setup_logging(config)

    logger.info("=" * 60)
    logger.info("Odoo Print Service Starting")
    logger.info("=" * 60)
    logger.info(f"Odoo URL: {config['odoo_url']}")
    logger.info(f"Station ID: {config['station_id']}")
    logger.info(f"Poll Interval: {config['poll_interval']}s")

    # Register signal handlers for graceful shutdown
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)

    # Initialize printer
    printer = get_printer(config)
    if printer is None:
        logger.warning("Running in simulation mode (no printer)")
    else:
        logger.info("Printer initialized successfully")

    logger.info("Service ready, starting polling loop...")
    logger.info("=" * 60)

    # Create persistent session for all API calls
    session = requests.Session()

    # Establish database context by accessing /web with db parameter
    # This creates a session cookie with database context
    db_name = config.get('database', 'pos_test')  # Default to pos_test if not specified
    try:
        logger.info(f"Establishing session with database: {db_name}")
        session.get(f"{config['odoo_url']}/web?db={db_name}", timeout=5)
        logger.info("Session established successfully")
    except Exception as e:
        logger.warning(f"Failed to establish initial session: {e}")
        logger.info("Will attempt to connect anyway...")

    # Main polling loop
    consecutive_errors = 0
    max_consecutive_errors = 10

    while not shutdown_flag:
        try:
            jobs = poll_queue(config, session)

            if jobs:
                logger.info(f"Found {len(jobs)} print job(s)")

                for job in jobs:
                    if shutdown_flag:
                        break

                    job_id = job['job_id']
                    success, message = print_job(job, printer, config)
                    send_completion_webhook(job_id, success, message, config, session)

                consecutive_errors = 0

            time.sleep(config['poll_interval'])

        except KeyboardInterrupt:
            logger.info("Keyboard interrupt received")
            break
        except Exception as e:
            consecutive_errors += 1
            logger.error(f"Error in main loop: {e}")

            if consecutive_errors >= max_consecutive_errors:
                logger.critical(f"Too many consecutive errors ({consecutive_errors}), shutting down")
                break

            time.sleep(config['poll_interval'])

    logger.info("=" * 60)
    logger.info("Odoo Print Service Stopped")
    logger.info("=" * 60)


if __name__ == '__main__':
    main()
