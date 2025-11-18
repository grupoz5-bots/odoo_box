# -*- coding: utf-8 -*-

import base64
import logging
from odoo import http
from odoo.http import request
from ..drivers.escpos_generator import EscposReceiptGenerator, generate_receipt_from_order

_logger = logging.getLogger(__name__)


class PosHardwareReceiptController(http.Controller):
    """
    Receipt generation endpoints.

    Generates raw ESC/POS bytes from POS orders and sends to station print queue.
    """

    @http.route('/pos/api/receipt/generate/<int:order_id>', type='json', auth='user', methods=['POST'], csrf=False)
    def generate_receipt(self, order_id, **kwargs):
        """
        Generate receipt bytes from a POS order.

        Args:
            order_id (int): pos.order ID

        Returns:
            dict: {
                "success": true,
                "receipt_data_base64": "base64_encoded_bytes",
                "order_name": "Order/12345"
            }
        """
        try:
            order = request.env['pos.order'].browse(order_id)

            if not order.exists():
                return {
                    'success': False,
                    'message': f'Order {order_id} not found'
                }

            # Generate raw ESC/POS bytes
            receipt_bytes = generate_receipt_from_order(order)

            # Base64 encode for transmission
            receipt_base64 = base64.b64encode(receipt_bytes).decode('utf-8')

            _logger.info(f"Receipt generated for order {order.name} ({len(receipt_bytes)} bytes)")

            return {
                'success': True,
                'receipt_data_base64': receipt_base64,
                'order_name': order.name,
                'byte_count': len(receipt_bytes),
            }

        except Exception as e:
            _logger.error(f"Receipt generation error for order {order_id}: {str(e)}", exc_info=True)
            return {
                'success': False,
                'message': f'Receipt generation failed: {str(e)}'
            }

    @http.route('/pos/api/receipt/print/<int:order_id>', type='json', auth='user', methods=['POST'], csrf=False)
    def print_receipt(self, order_id, station_id=None, copies=1, **kwargs):
        """
        Generate and print receipt for a POS order.

        Args:
            order_id (int): pos.order ID
            station_id (int, optional): Specific station to print to
            copies (int): Number of copies (default: 1)

        Returns:
            dict: {
                "success": true,
                "job_id": "uuid-12345",
                "station_name": "Station A"
            }
        """
        try:
            order = request.env['pos.order'].browse(order_id)

            if not order.exists():
                return {
                    'success': False,
                    'message': f'Order {order_id} not found'
                }

            # Determine which station to use
            if station_id:
                station = request.env['pos.hardware.station'].browse(station_id)
            elif order.session_id:
                # Find station bound to this session
                station = request.env['pos.hardware.station'].search([
                    ('session_binding_id', '=', order.session_id.id)
                ], limit=1)
            else:
                # Try to find station for this POS config
                if order.config_id:
                    station = request.env['pos.hardware.station'].search([
                        ('pos_config_id', '=', order.config_id.id),
                        ('status', '=', 'online'),
                    ], limit=1)
                else:
                    return {
                        'success': False,
                        'message': 'No station found for this order'
                    }

            if not station or not station.exists():
                return {
                    'success': False,
                    'message': 'No suitable station found for printing'
                }

            # Generate receipt bytes
            receipt_bytes = generate_receipt_from_order(order)
            receipt_base64 = base64.b64encode(receipt_bytes).decode('utf-8')

            # Create print job
            PrintJob = request.env['pos.hardware.print_job']
            job = PrintJob.create({
                'station_id': station.id,
                'receipt_data_base64': receipt_base64,
                'copies': copies,
                'session_id': order.session_id.id if order.session_id else False,
            })

            _logger.info(
                f"Print job {job.job_uuid} created for order {order.name} "
                f"at station {station.name} ({copies} copies)"
            )

            return {
                'success': True,
                'job_id': job.job_uuid,
                'station_id': station.id,
                'station_name': station.name,
                'order_name': order.name,
            }

        except Exception as e:
            _logger.error(f"Print receipt error for order {order_id}: {str(e)}", exc_info=True)
            return {
                'success': False,
                'message': f'Print failed: {str(e)}'
            }

    @http.route('/pos/api/receipt/test', type='json', auth='user', methods=['POST'], csrf=False)
    def test_receipt(self, station_id, **kwargs):
        """
        Print a test receipt.

        Args:
            station_id (int): Station to print test receipt on

        Returns:
            dict: {
                "success": true,
                "job_id": "uuid-12345"
            }
        """
        try:
            station = request.env['pos.hardware.station'].browse(station_id)

            if not station.exists():
                return {
                    'success': False,
                    'message': f'Station {station_id} not found'
                }

            # Generate test receipt
            gen = EscposReceiptGenerator()
            receipt = gen.reset()
            receipt += gen.text('TEST RECEIPT', align='center', bold=True, double_height=True)
            receipt += gen.newline(2)
            receipt += gen.text(f'Station: {station.name}', align='center')
            receipt += gen.newline()
            receipt += gen.text(f'Printer: {station.printer_device_id.name if station.printer_device_id else "None"}', align='center')
            receipt += gen.newline(2)
            receipt += gen.line('=')
            receipt += gen.text('This is a test receipt.', align='center')
            receipt += gen.newline()
            receipt += gen.text('If you can read this, the printer is working!', align='center')
            receipt += gen.newline()
            receipt += gen.line('=')
            receipt += gen.newline()
            receipt += gen.text('Odoo POS Hardware Module', align='center')
            receipt += gen.newline()
            receipt += gen.cut()

            # Base64 encode
            receipt_base64 = base64.b64encode(receipt).decode('utf-8')

            # Create print job
            PrintJob = request.env['pos.hardware.print_job']
            job = PrintJob.create({
                'station_id': station.id,
                'receipt_data_base64': receipt_base64,
                'copies': 1,
            })

            _logger.info(f"Test receipt job {job.job_uuid} created for station {station.name}")

            return {
                'success': True,
                'job_id': job.job_uuid,
                'station_id': station.id,
                'station_name': station.name,
                'message': 'Test receipt queued successfully'
            }

        except Exception as e:
            _logger.error(f"Test receipt error for station {station_id}: {str(e)}", exc_info=True)
            return {
                'success': False,
                'message': f'Test print failed: {str(e)}'
            }
