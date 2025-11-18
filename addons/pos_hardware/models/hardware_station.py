# -*- coding: utf-8 -*-

import logging
import requests
from datetime import datetime, timedelta
from odoo import models, fields, api
from odoo.exceptions import ValidationError, UserError

_logger = logging.getLogger(__name__)


class PosHardwareStation(models.Model):
    """
    Represents a physical POS station with connected hardware devices.

    Critical features:
    - Binds to exactly one printer and one scale
    - Tracks online/offline status via heartbeat
    - Can bind to a single pos.session to prevent cross-station transactions
    - Provides device configuration to PyWebDriver instances
    """
    _name = 'pos.hardware.station'
    _description = 'POS Hardware Station'
    _order = 'name'

    # Basic Information
    name = fields.Char(
        string='Station Name',
        required=True,
        help='Station identifier (e.g., "Station A - Main Counter")'
    )

    # Network Configuration
    station_ip = fields.Char(
        string='IP Address',
        required=True,
        help='IP address of the PyWebDriver instance'
    )

    station_port = fields.Integer(
        string='Port',
        default=8069,
        required=True,
        help='Port number for PyWebDriver service'
    )

    # Status Tracking
    status = fields.Selection(
        selection=[
            ('online', 'Online'),
            ('offline', 'Offline'),
            ('error', 'Error'),
        ],
        string='Status',
        default='offline',
        required=True,
        help='Current station status'
    )

    last_heartbeat = fields.Datetime(
        string='Last Heartbeat',
        help='Last time this station sent a heartbeat/status update'
    )

    # Device Assignments
    printer_device_id = fields.Many2one(
        comodel_name='pos.hardware.device',
        string='Printer',
        domain=[('device_type', '=', 'printer')],
        help='Assigned printer device'
    )

    scale_device_id = fields.Many2one(
        comodel_name='pos.hardware.device',
        string='Scale',
        domain=[('device_type', '=', 'scale')],
        help='Assigned scale device'
    )

    # POS Configuration
    pos_config_id = fields.Many2one(
        comodel_name='pos.config',
        string='POS Configuration',
        help='Which POS configuration uses this station'
    )

    # Session Binding (Critical for cross-station prevention)
    session_binding_id = fields.Many2one(
        comodel_name='pos.session',
        string='Bound Session',
        help='Currently active POS session bound to this station (prevents cross-station transactions)',
        ondelete='set null',
    )

    # Additional Information
    notes = fields.Text(
        string='Notes',
        help='Deployment details, location, etc.'
    )

    # Standard Fields
    active = fields.Boolean(
        string='Active',
        default=True,
        help='Set to False to archive the station'
    )

    # Computed Fields
    devices_summary = fields.Char(
        string='Devices Summary',
        compute='_compute_devices_summary',
        help='Quick overview of device statuses'
    )

    active_session_display = fields.Char(
        string='Active Session',
        compute='_compute_active_session_display',
        help='Display name of bound session if any'
    )

    station_url = fields.Char(
        string='Station URL',
        compute='_compute_station_url',
        help='Base URL for PyWebDriver API'
    )

    @api.depends('printer_device_id.status', 'scale_device_id.status')
    def _compute_devices_summary(self):
        """Compute devices summary for display"""
        for station in self:
            parts = []
            if station.printer_device_id:
                status = station.printer_device_id.status.title()
                parts.append(f"Printer: {status}")
            else:
                parts.append("Printer: Not Assigned")

            if station.scale_device_id:
                status = station.scale_device_id.status.title()
                parts.append(f"Scale: {status}")
            else:
                parts.append("Scale: Not Assigned")

            station.devices_summary = ", ".join(parts)

    @api.depends('session_binding_id')
    def _compute_active_session_display(self):
        """Display bound session info"""
        for station in self:
            if station.session_binding_id:
                session = station.session_binding_id
                station.active_session_display = f"{session.name} ({session.user_id.name})"
            else:
                station.active_session_display = "No Active Session"

    @api.depends('station_ip', 'station_port')
    def _compute_station_url(self):
        """Compute base URL for station"""
        for station in self:
            station.station_url = f"http://{station.station_ip}:{station.station_port}"

    @api.constrains('station_ip', 'station_port')
    def _check_unique_station(self):
        """Ensure each station has unique IP:port combination"""
        for station in self:
            duplicate = self.search([
                ('id', '!=', station.id),
                ('station_ip', '=', station.station_ip),
                ('station_port', '=', station.station_port),
            ], limit=1)
            if duplicate:
                raise ValidationError(
                    f"Station with IP {station.station_ip}:{station.station_port} "
                    f"already exists: {duplicate.name}"
                )

    @api.constrains('printer_device_id')
    def _check_printer_type(self):
        """Ensure assigned printer is actually a printer"""
        for station in self:
            if station.printer_device_id and station.printer_device_id.device_type != 'printer':
                raise ValidationError(
                    f"Device {station.printer_device_id.name} is not a printer"
                )

    @api.constrains('scale_device_id')
    def _check_scale_type(self):
        """Ensure assigned scale is actually a scale"""
        for station in self:
            if station.scale_device_id and station.scale_device_id.device_type != 'scale':
                raise ValidationError(
                    f"Device {station.scale_device_id.name} is not a scale"
                )

    def register_from_pywebdriver(self):
        """
        Update station status when PyWebDriver sends registration/heartbeat.
        Called from API endpoint when station checks in.

        Returns:
            bool: True if registration successful
        """
        self.ensure_one()
        self.write({
            'last_heartbeat': fields.Datetime.now(),
            'status': 'online',
        })
        _logger.info(f"Station {self.name} registered/heartbeat received")
        return True

    def get_webhook_url(self, event_type):
        """
        Construct full webhook URL for specific event type.

        Args:
            event_type (str): Type of webhook (e.g., 'weight', 'status', 'error')

        Returns:
            str: Full webhook URL
        """
        self.ensure_one()
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
        station_id = self.id
        return f"{base_url}/pos/api/webhook/{event_type}/{station_id}"

    def test_connectivity(self):
        """
        Test connectivity to PyWebDriver instance.

        Returns:
            dict: Test result with success status and message
        """
        self.ensure_one()
        try:
            response = requests.get(
                f"{self.station_url}/status",
                timeout=5
            )
            if response.status_code == 200:
                self.write({
                    'status': 'online',
                    'last_heartbeat': fields.Datetime.now(),
                })
                return {
                    'success': True,
                    'message': 'Station is online and responding',
                    'data': response.json() if response.headers.get('content-type') == 'application/json' else {}
                }
            else:
                self.write({'status': 'error'})
                return {
                    'success': False,
                    'message': f'Station returned status code {response.status_code}'
                }
        except requests.exceptions.RequestException as e:
            self.write({'status': 'offline'})
            _logger.warning(f"Connectivity test failed for station {self.name}: {str(e)}")
            return {
                'success': False,
                'message': f'Connection failed: {str(e)}'
            }

    def get_device_config(self):
        """
        Build device configuration dictionary for PyWebDriver to download.

        Returns:
            dict: Complete configuration for this station
        """
        self.ensure_one()

        config = {
            'station_id': self.id,
            'station_name': self.name,
            'webhook_url_base': self.env['ir.config_parameter'].sudo().get_param('web.base.url') + '/pos/api/webhook',
            'polling_intervals': {
                'heartbeat_seconds': 30,
                'device_check_seconds': 60,
                'queue_poll_seconds': 5,
            }
        }

        # Printer configuration
        if self.printer_device_id:
            config['printer'] = {
                'device_path': self.printer_device_id.device_path,
                'connection_type': self.printer_device_id.connection_type,
                'hardware_model': self.printer_device_id.hardware_model,
                'config': self.printer_device_id.get_config(),
            }

        # Scale configuration
        if self.scale_device_id:
            config['scale'] = {
                'device_path': self.scale_device_id.device_path,
                'connection_type': self.scale_device_id.connection_type,
                'hardware_model': self.scale_device_id.hardware_model,
                'config': self.scale_device_id.get_config(),
            }

        return config

    def bind_session(self, session_id):
        """
        Bind a POS session to this station.
        Critical for preventing cross-station transactions.

        Args:
            session_id (int): ID of pos.session to bind

        Returns:
            bool: True if binding successful

        Raises:
            UserError: If station already has a bound session
        """
        self.ensure_one()

        if self.session_binding_id:
            raise UserError(
                f"Station {self.name} already has an active session: "
                f"{self.session_binding_id.name}. Please close that session first."
            )

        session = self.env['pos.session'].browse(session_id)
        if not session.exists():
            raise ValidationError(f"Session with ID {session_id} does not exist")

        self.write({'session_binding_id': session_id})
        _logger.info(f"Session {session.name} bound to station {self.name}")
        return True

    def unbind_session(self):
        """
        Release session binding from this station.

        Returns:
            bool: True if unbinding successful
        """
        self.ensure_one()

        if self.session_binding_id:
            session_name = self.session_binding_id.name
            self.write({'session_binding_id': False})
            _logger.info(f"Session {session_name} unbound from station {self.name}")

        return True

    def _update_station_status(self):
        """
        Update station status based on device statuses.
        Called when device status changes.
        """
        self.ensure_one()

        # Station is offline if any critical device is offline
        devices = [self.printer_device_id, self.scale_device_id]
        devices = [d for d in devices if d]  # Filter out None

        if not devices:
            # No devices assigned
            return

        if any(d.status == 'error' for d in devices):
            self.status = 'error'
        elif any(d.status == 'offline' for d in devices):
            self.status = 'offline'
        elif all(d.status == 'online' for d in devices):
            self.status = 'online'

    @api.model
    def check_offline_stations(self):
        """
        Cron job to check for stations that haven't sent heartbeat recently.
        Mark them as offline if last heartbeat > 5 minutes ago.
        """
        threshold = datetime.now() - timedelta(minutes=5)
        offline_stations = self.search([
            ('status', '!=', 'offline'),
            '|',
            ('last_heartbeat', '<', threshold),
            ('last_heartbeat', '=', False),
        ])

        for station in offline_stations:
            station.write({'status': 'offline'})
            _logger.warning(f"Station {station.name} marked offline due to missing heartbeat")

        return True
