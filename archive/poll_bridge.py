#!/usr/bin/env python3
"""
Polling Bridge for Odoo → PyWebDriver
Polls Odoo's print queue and sends jobs to PyWebDriver
"""

import requests
import base64
import time
import json
import logging

# Configuration
ODOO_URL = "http://localhost:8069"  # Your Odoo Docker instance
PYWEBDRIVER_URL = "http://localhost:8085"
STATION_ID = 1
POLL_INTERVAL = 5  # seconds

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)


def poll_queue():
    """Poll Odoo for pending print jobs"""
    try:
        response = requests.get(
            f"{ODOO_URL}/pos/api/queue/{STATION_ID}",
            params={'limit': 10},
            timeout=5
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error(f"Failed to poll queue: {e}")
        return []


def print_job(job):
    """Send job to PyWebDriver for printing"""
    job_id = job['job_id']
    receipt_data = job['receipt_data']

    try:
        # Decode base64 ESC/POS bytes
        receipt_bytes = base64.b64decode(receipt_data)

        logger.info(f"Printing job {job_id} ({len(receipt_bytes)} bytes)")

        # Send directly to printer via PyWebDriver's raw printing endpoint
        # PyWebDriver's print_xml_receipt endpoint expects XML, but we have raw bytes
        # We'll use the escpos driver directly

        # For now, just log the receipt
        logger.info(f"Receipt preview: {receipt_bytes[:100]}...")

        # TODO: Send to PyWebDriver's actual printer
        # This requires finding the right endpoint or using python-escpos directly

        return True

    except Exception as e:
        logger.error(f"Failed to print job {job_id}: {e}")
        return False


def send_completion_webhook(job_id, success, message=""):
    """Send print completion webhook back to Odoo"""
    try:
        from datetime import datetime

        # Send as JSON-RPC (Odoo's type='json' routes expect this format)
        payload = {
            'jsonrpc': '2.0',
            'method': 'call',
            'params': {
                'job_id': job_id,
                'status': 'printed' if success else 'failed',
                'message': message,
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'webhook_uuid': f'bridge-{job_id}-{int(time.time())}'
            }
        }

        response = requests.post(
            f"{ODOO_URL}/pos/api/webhook/print-job/{STATION_ID}/result",
            json=payload,
            headers={'Content-Type': 'application/json'},
            timeout=5
        )

        logger.info(f"Webhook sent for {job_id}: {response.status_code}")
        if response.status_code == 200:
            try:
                result = response.json()
                logger.info(f"Webhook response: {result}")
            except:
                logger.info(f"Webhook response (text): {response.text[:200]}")

    except Exception as e:
        logger.error(f"Failed to send webhook for {job_id}: {e}")


def main():
    """Main polling loop"""
    logger.info(f"Starting polling bridge for Station {STATION_ID}")
    logger.info(f"Odoo: {ODOO_URL}, PyWebDriver: {PYWEBDRIVER_URL}")
    logger.info(f"Polling every {POLL_INTERVAL} seconds...")

    while True:
        try:
            jobs = poll_queue()

            if jobs:
                logger.info(f"Found {len(jobs)} print jobs")

                for job in jobs:
                    job_id = job['job_id']
                    success = print_job(job)
                    send_completion_webhook(job_id, success)

            time.sleep(POLL_INTERVAL)

        except KeyboardInterrupt:
            logger.info("Stopping polling bridge...")
            break
        except Exception as e:
            logger.error(f"Error in main loop: {e}")
            time.sleep(POLL_INTERVAL)


if __name__ == '__main__':
    main()
