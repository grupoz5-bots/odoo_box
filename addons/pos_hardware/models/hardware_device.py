# -*- coding: utf-8 -*-

import json
import logging
from odoo import models, fields, api
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class PosHardwareDevice(models.Model):
    """
    Represents a physical hardware device (printer or scale) connected to a station.

    Each device has:
    - Type: printer or scale (immutable)
    - Connection details: USB, RS-232, network, or CUPS
    - Status tracking: online/offline/error
    - Configuration stored as JSON
    """
    _name = 'pos.hardware.device'
    _description = 'POS Hardware Device (Printer or Scale)'
    _order = 'device_type, name'

    # Basic Information
    name = fields.Char(
        string='Device Name',
        required=True,
        help='Friendly name for the device (e.g., "Main Counter Printer")'
    )

    device_type = fields.Selection(
        selection=[
            ('printer', 'Printer'),
            ('scale', 'Scale'),
        ],
        string='Device Type',
        required=True,
        help='Type of hardware device'
    )

    hardware_model = fields.Char(
        string='Hardware Model',
        help='Device model (e.g., "3nStar TSP100", "Mettler Toledo", "Generic USB Scale")'
    )

    # Connection Configuration
    connection_type = fields.Selection(
        selection=[
            ('usb', 'USB'),
            ('rs232', 'RS-232 (Serial)'),
            ('network', 'Network'),
            ('cups', 'CUPS Printer'),
        ],
        string='Connection Type',
        help='How the device connects to the station'
    )

    device_path = fields.Char(
        string='Device Path',
        help='System path or identifier (e.g., "/dev/ttyUSB0", "USB:0x04b8:0x0202", "192.168.1.100")'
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
        help='Current device status'
    )

    last_status_check = fields.Datetime(
        string='Last Status Check',
        help='Timestamp of last device status update'
    )

    # Device-Specific Configuration
    config_json = fields.Text(
        string='Configuration (JSON)',
        help='Device-specific configuration as JSON (e.g., baud rate, timeout, protocol)',
        default='{}',
    )

    # Relationships
    station_id = fields.Many2one(
        comodel_name='pos.hardware.station',
        string='Station',
        ondelete='cascade',
        help='POS station this device belongs to'
    )

    # Standard Fields
    active = fields.Boolean(
        string='Active',
        default=True,
        help='Set to False to archive the device without deleting it'
    )

    # Computed Fields
    status_display = fields.Char(
        string='Status Display',
        compute='_compute_status_display',
        help='Formatted status for display'
    )

    @api.depends('status', 'hardware_model')
    def _compute_status_display(self):
        """Compute formatted status display"""
        status_icons = {
            'online': '🟢',
            'offline': '🔴',
            'error': '🟠',
        }
        for device in self:
            icon = status_icons.get(device.status, '⚫')
            model = device.hardware_model or 'Unknown Model'
            device.status_display = f"{icon} {device.status.title()} - {model}"

    @api.constrains('config_json')
    def _check_valid_json(self):
        """Validate that config_json is valid JSON"""
        for device in self:
            if device.config_json:
                try:
                    json.loads(device.config_json)
                except json.JSONDecodeError as e:
                    raise ValidationError(
                        f"Invalid JSON in configuration: {str(e)}"
                    )

    def get_config(self):
        """
        Parse and return device configuration as dictionary.

        Returns:
            dict: Parsed configuration or empty dict if invalid
        """
        self.ensure_one()
        try:
            return json.loads(self.config_json or '{}')
        except json.JSONDecodeError:
            _logger.error(f"Invalid JSON config for device {self.name}")
            return {}

    def set_status(self, new_status, message=None):
        """
        Update device status and log the change.

        Args:
            new_status (str): New status value ('online', 'offline', 'error')
            message (str, optional): Additional message about status change

        Returns:
            bool: True if status was updated
        """
        self.ensure_one()

        if new_status not in ['online', 'offline', 'error']:
            raise ValidationError(f"Invalid status: {new_status}")

        old_status = self.status
        if old_status != new_status:
            self.write({
                'status': new_status,
                'last_status_check': fields.Datetime.now(),
            })

            _logger.info(
                f"Device {self.name} status changed: {old_status} -> {new_status}"
                + (f" ({message})" if message else "")
            )

            # If this device belongs to a station, update station status
            if self.station_id:
                self.station_id._update_station_status()

            return True
        else:
            # Still update last_status_check even if status hasn't changed
            self.write({'last_status_check': fields.Datetime.now()})
            return False

    def is_available(self):
        """
        Check if device is available for use.

        Returns:
            bool: True if device is online and active
        """
        self.ensure_one()
        return self.active and self.status == 'online'

    def test_connectivity(self):
        """
        Test device connectivity (to be implemented station-side).
        This is a placeholder for future station-side testing.

        Returns:
            dict: Test result with status and message
        """
        self.ensure_one()
        # This would typically call the station's PyWebDriver to test the device
        # For now, return a placeholder
        return {
            'success': False,
            'message': 'Device testing must be performed from the station'
        }
