# -*- coding: utf-8 -*-

import json
import logging
from odoo import http
from odoo.http import request, Response

_logger = logging.getLogger(__name__)


class PosHardwareApiController(http.Controller):
    """
    REST API endpoints for PyWebDriver station configuration and management.

    Endpoints:
    - POST /pos/api/station/register - Station registration/handshake
    - GET /pos/api/station/<station_id>/config - Download device configuration
    - PUT /pos/api/station/<station_id>/status - Heartbeat/status update
    - GET /pos/api/station/<station_id>/status - Health check
    """

    def _json_response(self, data, status=200):
        """
        Helper method to return JSON responses.

        Args:
            data (dict): Response data
            status (int): HTTP status code

        Returns:
            Response: JSON response
        """
        return Response(
            json.dumps(data),
            status=status,
            mimetype='application/json'
        )

    def _error_response(self, message, status=400):
        """
        Helper method to return error responses.

        Args:
            message (str): Error message
            status (int): HTTP status code

        Returns:
            Response: JSON error response
        """
        return self._json_response({
            'error': True,
            'message': message
        }, status=status)

    @http.route('/pos/api/station/register', type='json', auth='public', methods=['POST'], csrf=False)
    def station_register(self, **kwargs):
        """
        Station registration endpoint.
        Called by PyWebDriver on startup to register or identify itself.

        Request body:
        {
            "station_ip": "192.168.1.100",
            "hostname": "pos-station-1",
            "pywebdriver_version": "3.0"
        }

        Returns:
            dict: {
                "success": true,
                "station_id": 123,
                "station_name": "Station A",
                "config_url": "http://odoo:8069/pos/api/station/123/config"
            }
        """
        try:
            data = request.jsonrequest
            station_ip = data.get('station_ip')
            hostname = data.get('hostname', 'Unknown')
            pywebdriver_version = data.get('pywebdriver_version', 'Unknown')

            if not station_ip:
                return {
                    'success': False,
                    'message': 'Missing station_ip parameter'
                }

            # Find existing station by IP or create placeholder
            Station = request.env['pos.hardware.station'].sudo()
            station = Station.search([('station_ip', '=', station_ip)], limit=1)

            if not station:
                # Auto-create station if it doesn't exist
                station = Station.create({
                    'name': hostname or f'Station {station_ip}',
                    'station_ip': station_ip,
                    'station_port': data.get('station_port', 8069),
                    'status': 'online',
                })
                _logger.info(f"Auto-created new station: {station.name} ({station_ip})")
            else:
                # Update existing station
                station.register_from_pywebdriver()

            base_url = request.httprequest.host_url.rstrip('/')
            config_url = f"{base_url}/pos/api/station/{station.id}/config"

            return {
                'success': True,
                'station_id': station.id,
                'station_name': station.name,
                'config_url': config_url,
                'message': f'Station registered successfully (PyWebDriver {pywebdriver_version})'
            }

        except Exception as e:
            _logger.error(f"Station registration error: {str(e)}", exc_info=True)
            return {
                'success': False,
                'message': f'Registration failed: {str(e)}'
            }

    @http.route('/pos/api/station/<int:station_id>/config', type='http', auth='public', methods=['GET'], csrf=False)
    def station_get_config(self, station_id, **kwargs):
        """
        Get station device configuration.
        Requires database context (established via session cookie from print service).

        Args:
            station_id: Station ID

        Returns:
            JSON: Complete configuration for station devices
        """
        try:
            station = request.env['pos.hardware.station'].sudo().browse(station_id)

            if not station.exists():
                return self._error_response(f'Station {station_id} not found', status=404)

            config = station.get_device_config()
            _logger.info(f"Config downloaded by station {station.name}")
            return self._json_response(config)

        except Exception as e:
            _logger.error(f"Config retrieval error for station {station_id}: {str(e)}", exc_info=True)
            return self._error_response(f'Config retrieval failed: {str(e)}', status=500)

    @http.route('/pos/api/station/<int:station_id>/status', type='json', auth='public', methods=['PUT'], csrf=False)
    def station_update_status(self, station_id, **kwargs):
        """
        Update station status (heartbeat).
        Called by PyWebDriver periodically to report status.

        Request body:
        {
            "status": "online",
            "devices": {
                "printer": {"status": "online", "model": "3nStar TSP100"},
                "scale": {"status": "offline", "error": "device not detected"}
            },
            "timestamp": "2025-11-18T14:30:00Z"
        }

        Returns:
            dict: {
                "acknowledged": true,
                "next_heartbeat_seconds": 30
            }
        """
        try:
            data = request.jsonrequest
            station = request.env['pos.hardware.station'].sudo().browse(station_id)

            if not station.exists():
                return {
                    'acknowledged': False,
                    'message': f'Station {station_id} not found'
                }

            # Update station heartbeat
            station.register_from_pywebdriver()

            # Update device statuses if provided
            devices_data = data.get('devices', {})

            if 'printer' in devices_data and station.printer_device_id:
                printer_status = devices_data['printer'].get('status', 'offline')
                station.printer_device_id.set_status(
                    printer_status,
                    message=devices_data['printer'].get('message')
                )

            if 'scale' in devices_data and station.scale_device_id:
                scale_status = devices_data['scale'].get('status', 'offline')
                station.scale_device_id.set_status(
                    scale_status,
                    message=devices_data['scale'].get('message')
                )

            _logger.debug(f"Heartbeat received from station {station.name}")

            return {
                'acknowledged': True,
                'next_heartbeat_seconds': 30,
                'message': 'Status updated successfully'
            }

        except Exception as e:
            _logger.error(f"Status update error for station {station_id}: {str(e)}", exc_info=True)
            return {
                'acknowledged': False,
                'message': f'Status update failed: {str(e)}'
            }

    @http.route('/pos/api/station/<int:station_id>/status', type='http', auth='public', methods=['GET'], csrf=False)
    def station_check_status(self, station_id, **kwargs):
        """
        Health check endpoint (GET).
        Requires database context (established via session cookie from print service).

        Args:
            station_id: Station ID

        Returns:
            JSON: {
                "status": "ok",
                "station_name": "Station A",
                "last_seen": "2025-11-18T14:30:00Z"
            }
        """
        try:
            station = request.env['pos.hardware.station'].sudo().browse(station_id)

            if not station.exists():
                return self._error_response(f'Station {station_id} not found', status=404)

            return self._json_response({
                'status': 'ok',
                'station_id': station.id,
                'station_name': station.name,
                'last_seen': station.last_heartbeat.isoformat() if station.last_heartbeat else None,
                'station_status': station.status,
            })

        except Exception as e:
            _logger.error(f"Health check error for station {station_id}: {str(e)}", exc_info=True)
            return self._error_response(f'Health check failed: {str(e)}', status=500)

    @http.route('/pos/api/queue/<int:station_id>', type='http', auth='public', methods=['GET'], csrf=False)
    def queue_get_jobs(self, station_id, limit=10, **kwargs):
        """
        Get pending print jobs for station (FIFO order).
        Called by odoo_print_service.py to fetch jobs.
        Requires database context (established via session cookie from print service).

        Args:
            station_id (int): Station ID
            limit (int): Maximum number of jobs to return

        Returns:
            JSON: [
                {
                    "job_id": "uuid-12345",
                    "receipt_data": "base64...",
                    "copies": 1,
                    "created_at": "2025-11-18T14:30:00Z"
                }
            ]
        """
        try:
            station = request.env['pos.hardware.station'].sudo().browse(station_id)

            if not station.exists():
                return self._json_response([])  # Return empty array if station not found

            # Get pending jobs in FIFO order
            PrintJob = request.env['pos.hardware.print_job'].sudo()
            jobs = PrintJob.get_fifo_queue(station_id, limit=int(limit))

            # Mark jobs as queued
            for job in jobs:
                if job.status == 'pending':
                    job.queue_for_printing()

            # Build response
            job_list = []
            for job in jobs:
                job_list.append({
                    'job_id': job.job_uuid,
                    'receipt_data': job.receipt_data_base64,
                    'copies': job.copies,
                    'created_at': job.created_at.isoformat() if job.created_at else None,
                })

            _logger.info(f"Station {station.name} polled queue: {len(job_list)} jobs returned")
            return self._json_response(job_list)

        except Exception as e:
            _logger.error(f"Queue poll error for station {station_id}: {str(e)}", exc_info=True)
            return self._error_response(f'Queue retrieval failed: {str(e)}', status=500)

    @http.route('/pos/api/print-job/<int:station_id>', type='json', auth='user', methods=['POST'], csrf=False)
    def print_job_create(self, station_id, **kwargs):
        """
        Create a new print job for a station.
        Called by POS when a receipt needs to be printed.

        Request body:
        {
            "receipt_data": "base64_encoded_espos_bytes",
            "job_id": "uuid-12345" (optional, auto-generated if not provided),
            "copies": 1
        }

        Returns:
            dict: {
                "status": "queued",
                "job_id": "uuid-12345",
                "station_id": 123
            }
        """
        try:
            data = request.jsonrequest
            station = request.env['pos.hardware.station'].sudo().browse(station_id)

            if not station.exists():
                return {
                    'success': False,
                    'message': f'Station {station_id} not found'
                }

            if not station.printer_device_id:
                return {
                    'success': False,
                    'message': f'Station {station.name} has no printer assigned'
                }

            if not station.printer_device_id.is_available():
                return {
                    'success': False,
                    'message': f'Printer is {station.printer_device_id.status} at station {station.name}'
                }

            receipt_data = data.get('receipt_data')
            if not receipt_data:
                return {
                    'success': False,
                    'message': 'Missing receipt_data parameter'
                }

            # Create print job
            PrintJob = request.env['pos.hardware.print_job'].sudo()
            job = PrintJob.create({
                'station_id': station_id,
                'job_uuid': data.get('job_id'),  # Use provided or auto-generate
                'receipt_data_base64': receipt_data,
                'copies': data.get('copies', 1),
                'session_id': request.env.context.get('pos_session_id'),
            })

            _logger.info(f"Print job {job.job_uuid} created for station {station.name}")

            return {
                'success': True,
                'status': 'queued',
                'job_id': job.job_uuid,
                'station_id': station_id,
                'station_name': station.name,
            }

        except Exception as e:
            _logger.error(f"Print job creation error: {str(e)}", exc_info=True)
            return {
                'success': False,
                'message': f'Print job creation failed: {str(e)}'
            }
