# -*- coding: utf-8 -*-

import json
import logging
from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class PosHardwareWebhookController(http.Controller):
    """
    Webhook receivers for events from hardware service stations.

    Critical features:
    - UUID-based deduplication (idempotent)
    - Cross-station validation for weight readings
    - Event logging for audit trail

    Endpoints:
    - POST /pos/api/webhook/scale/<station_id>/weight - Weight readings
    - POST /pos/api/webhook/device/<station_id>/status - Device status changes
    - POST /pos/api/webhook/error/<station_id> - Error notifications
    - POST /pos/api/webhook/print-job/<station_id>/result - Print job results
    """

    def _json_response(self, data, status=200):
        """Helper to return JSON responses"""
        return http.Response(
            json.dumps(data),
            status=status,
            mimetype='application/json'
        )

    def _jsonrpc_response(self, result):
        """Helper to return JSON-RPC formatted responses for HTTP routes"""
        return http.Response(
            json.dumps({
                'jsonrpc': '2.0',
                'id': None,
                'result': result
            }),
            status=200,
            mimetype='application/json'
        )

    @http.route('/pos/api/webhook/scale/<int:station_id>/weight', type='http', auth='public', methods=['POST'], csrf=False)
    def webhook_weight_reading(self, station_id, **kwargs):
        """
        Receive weight reading from scale.

        CRITICAL: Implements cross-station prevention - only processes weight
        if it comes from the station bound to the active POS session.

        Request body (JSON-RPC format):
        {
            "jsonrpc": "2.0",
            "method": "call",
            "params": {
                "weight": 2.5,
                "unit": "kg",
                "timestamp": "2025-11-18T14:30:00Z",
                "stability": true,
                "webhook_uuid": "uuid-weight-123"
            }
        }

        Returns:
            JSON: {"jsonrpc": "2.0", "result": {"acknowledged": true}}
        """
        try:
            # Parse JSON-RPC request body
            body = json.loads(request.httprequest.data)
            data = body.get('params', {})
            webhook_uuid = data.get('webhook_uuid')

            if not webhook_uuid:
                return self._jsonrpc_response({
                    'acknowledged': False,
                    'message': 'Missing webhook_uuid'
                })

            # Check for duplicate (idempotent)
            WebhookLog = request.env['pos.hardware.webhook_log'].sudo()
            if WebhookLog.check_duplicate_webhook(webhook_uuid):
                _logger.info(f"Duplicate weight webhook {webhook_uuid}, returning OK")
                return self._jsonrpc_response({'acknowledged': True, 'message': 'Duplicate webhook (already processed)'})

            # Validate station exists
            station = request.env['pos.hardware.station'].sudo().browse(station_id)
            if not station.exists():
                return self._jsonrpc_response({
                    'acknowledged': False,
                    'message': f'Station {station_id} not found'
                })

            # CRITICAL: Cross-station validation
            # Only process weight if station has an active bound session
            if not station.session_binding_id:
                _logger.warning(
                    f"Weight reading from station {station.name} rejected: "
                    "No active session bound to this station"
                )
                WebhookLog.log_webhook(
                    station_id=station_id,
                    event_type='weight_reading',
                    webhook_uuid=webhook_uuid,
                    payload=json.dumps(data),
                    processed=False,
                    error_message='No active session bound to station'
                )
                return self._jsonrpc_response({
                    'acknowledged': False,
                    'message': 'No active session on this station'
                })

            # Log the webhook
            WebhookLog.log_webhook(
                station_id=station_id,
                event_type='weight_reading',
                webhook_uuid=webhook_uuid,
                payload=json.dumps(data),
                processed=True
            )

            # Emit weight reading to POS UI (via bus notification)
            weight = data.get('weight', 0)
            unit = data.get('unit', 'kg')
            stability = data.get('stable', False)  # Hardware service sends 'stable', not 'stability'

            # Send notification to POS session
            session = station.session_binding_id
            if session:
                request.env['bus.bus']._sendone(
                    f'pos.session.{session.id}',
                    'weight_reading',
                    {
                        'station_id': station_id,
                        'station_name': station.name,
                        'weight': weight,
                        'unit': unit,
                        'stability': stability,
                        'timestamp': data.get('timestamp'),
                    }
                )

            _logger.info(
                f"Weight reading: {weight}{unit} (stable: {stability}) "
                f"from station {station.name} for session {session.name}"
            )

            return self._jsonrpc_response({
                'acknowledged': True,
                'message': 'Weight reading processed'
            })

        except Exception as e:
            _logger.error(f"Weight webhook error: {str(e)}", exc_info=True)
            return self._jsonrpc_response({
                'acknowledged': False,
                'message': f'Processing failed: {str(e)}'
            })

    @http.route('/pos/api/webhook/device/<int:station_id>/status', type='http', auth='public', methods=['POST'], csrf=False)
    def webhook_device_status(self, station_id, **kwargs):
        """
        Receive device status update.

        Request body (JSON-RPC format):
        {
            "jsonrpc": "2.0",
            "method": "call",
            "params": {
                "device_type": "printer",
                "status": "online",
                "message": "Device initialized successfully",
                "timestamp": "2025-11-18T14:30:00Z",
                "webhook_uuid": "uuid-status-456"
            }
        }

        Returns:
            JSON: {"jsonrpc": "2.0", "result": {"acknowledged": true}}
        """
        try:
            # Parse JSON-RPC request body
            body = json.loads(request.httprequest.data)
            data = body.get('params', {})
            webhook_uuid = data.get('webhook_uuid')

            if not webhook_uuid:
                return self._jsonrpc_response({
                    'acknowledged': False,
                    'message': 'Missing webhook_uuid'
                })

            # Check for duplicate
            WebhookLog = request.env['pos.hardware.webhook_log'].sudo()
            if WebhookLog.check_duplicate_webhook(webhook_uuid):
                return self._jsonrpc_response({'acknowledged': True, 'message': 'Duplicate webhook'})

            # Validate station
            station = request.env['pos.hardware.station'].sudo().browse(station_id)
            if not station.exists():
                return self._jsonrpc_response({
                    'acknowledged': False,
                    'message': f'Station {station_id} not found'
                })

            # Update device status
            device_type = data.get('device_type')
            new_status = data.get('status', 'offline')
            message = data.get('message', '')

            if device_type == 'printer' and station.printer_device_id:
                station.printer_device_id.set_status(new_status, message=message)
            elif device_type == 'scale' and station.scale_device_id:
                station.scale_device_id.set_status(new_status, message=message)

            # Log webhook
            WebhookLog.log_webhook(
                station_id=station_id,
                event_type='status_update',
                webhook_uuid=webhook_uuid,
                payload=json.dumps(data),
                processed=True
            )

            _logger.info(
                f"Device status update: {device_type} -> {new_status} "
                f"at station {station.name}"
            )

            return self._jsonrpc_response({'acknowledged': True})

        except Exception as e:
            _logger.error(f"Device status webhook error: {str(e)}", exc_info=True)
            return self._jsonrpc_response({
                'acknowledged': False,
                'message': f'Processing failed: {str(e)}'
            })

    @http.route('/pos/api/webhook/error/<int:station_id>', type='http', auth='public', methods=['POST'], csrf=False)
    def webhook_error(self, station_id, **kwargs):
        """
        Receive error notification from station.

        Request body (JSON-RPC format):
        {
            "jsonrpc": "2.0",
            "method": "call",
            "params": {
                "error_code": "PRINTER_OFFLINE",
                "message": "USB device disconnected at /dev/ttyUSB0",
                "timestamp": "2025-11-18T14:30:00Z",
                "webhook_uuid": "uuid-error-789"
            }
        }

        Returns:
            JSON: {"jsonrpc": "2.0", "result": {"acknowledged": true}}
        """
        try:
            # Parse JSON-RPC request body
            body = json.loads(request.httprequest.data)
            data = body.get('params', {})
            webhook_uuid = data.get('webhook_uuid')

            if not webhook_uuid:
                return self._jsonrpc_response({
                    'acknowledged': False,
                    'message': 'Missing webhook_uuid'
                })

            # Check for duplicate
            WebhookLog = request.env['pos.hardware.webhook_log'].sudo()
            if WebhookLog.check_duplicate_webhook(webhook_uuid):
                return self._jsonrpc_response({'acknowledged': True, 'message': 'Duplicate webhook'})

            # Validate station
            station = request.env['pos.hardware.station'].sudo().browse(station_id)
            if not station.exists():
                return self._jsonrpc_response({
                    'acknowledged': False,
                    'message': f'Station {station_id} not found'
                })

            # Update station status to error
            station.write({'status': 'error'})

            # Log webhook
            WebhookLog.log_webhook(
                station_id=station_id,
                event_type='error',
                webhook_uuid=webhook_uuid,
                payload=json.dumps(data),
                processed=True
            )

            error_code = data.get('error_code', 'UNKNOWN')
            error_message = data.get('message', 'No details provided')

            _logger.error(
                f"Error from station {station.name}: [{error_code}] {error_message}"
            )

            # Send notification to admin (optional)
            # TODO: Implement Slack/Email alerts in Phase 3

            return self._jsonrpc_response({'acknowledged': True})

        except Exception as e:
            _logger.error(f"Error webhook processing failed: {str(e)}", exc_info=True)
            return self._jsonrpc_response({
                'acknowledged': False,
                'message': f'Processing failed: {str(e)}'
            })

    @http.route('/pos/api/webhook/print-job/<int:station_id>/result', type='http', auth='public', methods=['POST'], csrf=False)
    def webhook_print_result(self, station_id, **kwargs):
        """
        Receive print job completion result.

        Request body (JSON-RPC format):
        {
            "jsonrpc": "2.0",
            "method": "call",
            "params": {
                "job_id": "uuid-12345",
                "status": "printed" or "failed",
                "message": "..." (optional, for failures),
                "timestamp": "2025-11-18T14:30:30Z",
                "webhook_uuid": "uuid-result-999"
            }
        }

        Returns:
            JSON: {"jsonrpc": "2.0", "result": {"acknowledged": true}}
        """
        try:
            # Parse JSON-RPC request body
            body = json.loads(request.httprequest.data)
            data = body.get('params', {})
            webhook_uuid = data.get('webhook_uuid')

            if not webhook_uuid:
                return self._jsonrpc_response({
                    'acknowledged': False,
                    'message': 'Missing webhook_uuid'
                })

            # Check for duplicate
            WebhookLog = request.env['pos.hardware.webhook_log'].sudo()
            if WebhookLog.check_duplicate_webhook(webhook_uuid):
                return self._jsonrpc_response({'acknowledged': True, 'message': 'Duplicate webhook'})

            # Validate station
            station = request.env['pos.hardware.station'].sudo().browse(station_id)
            if not station.exists():
                return self._jsonrpc_response({
                    'acknowledged': False,
                    'message': f'Station {station_id} not found'
                })

            # Find print job
            job_uuid = data.get('job_id')
            PrintJob = request.env['pos.hardware.print_job'].sudo()
            job = PrintJob.search([
                ('job_uuid', '=', job_uuid),
                ('station_id', '=', station_id),
            ], limit=1)

            if not job:
                _logger.warning(f"Print job {job_uuid} not found for station {station_id}")
                return self._jsonrpc_response({
                    'acknowledged': False,
                    'message': f'Print job {job_uuid} not found'
                })

            # Update job status
            result_status = data.get('status')
            message = data.get('message', '')

            if result_status == 'printed':
                job.mark_printed()
            elif result_status == 'failed':
                job.mark_failed(error_message=message)
            else:
                _logger.warning(f"Unknown print result status: {result_status}")

            # Log webhook
            WebhookLog.log_webhook(
                station_id=station_id,
                event_type='print_result',
                webhook_uuid=webhook_uuid,
                payload=json.dumps(data),
                processed=True
            )

            _logger.info(
                f"Print job {job_uuid} completed: {result_status} "
                f"at station {station.name}"
            )

            return self._jsonrpc_response({'acknowledged': True})

        except Exception as e:
            _logger.error(f"Print result webhook error: {str(e)}", exc_info=True)
            return self._jsonrpc_response({
                'acknowledged': False,
                'message': f'Processing failed: {str(e)}'
            })
