# -*- coding: utf-8 -*-

import logging
from datetime import datetime, timedelta
from odoo import models, fields, api
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class PosHardwareWebhookLog(models.Model):
    """
    Audit trail for all webhook events received from PyWebDriver stations.

    Critical features:
    - UUID-based deduplication prevents double-processing on retry
    - Logs all events: weight readings, status updates, errors, print results
    - 30-day retention (configurable)
    - Indexed for fast lookup by station and UUID
    """
    _name = 'pos.hardware.webhook_log'
    _description = 'POS Hardware Webhook Event Log'
    _order = 'timestamp desc'

    # Core Fields
    station_id = fields.Many2one(
        comodel_name='pos.hardware.station',
        string='Station',
        required=True,
        ondelete='cascade',
        index=True,
        help='Station that sent this webhook'
    )

    event_type = fields.Selection(
        selection=[
            ('weight_reading', 'Weight Reading'),
            ('status_update', 'Status Update'),
            ('error', 'Error'),
            ('print_result', 'Print Job Result'),
        ],
        string='Event Type',
        required=True,
        index=True,
        help='Type of webhook event'
    )

    webhook_uuid = fields.Char(
        string='Webhook UUID',
        required=True,
        index=True,
        help='Unique identifier for this webhook (used for deduplication)'
    )

    payload = fields.Text(
        string='Payload (JSON)',
        required=True,
        help='Raw JSON data received from PyWebDriver'
    )

    timestamp = fields.Datetime(
        string='Timestamp',
        required=True,
        default=fields.Datetime.now,
        index=True,
        help='When this webhook was received by Odoo'
    )

    # Processing Status
    processed = fields.Boolean(
        string='Processed',
        default=False,
        help='Whether this webhook has been successfully processed'
    )

    error_message = fields.Text(
        string='Error Message',
        help='Error message if processing failed'
    )

    # Computed Fields
    station_name = fields.Char(
        string='Station Name',
        related='station_id.name',
        store=True,
        help='Station name for quick filtering'
    )

    @api.constrains('webhook_uuid')
    def _check_unique_uuid(self):
        """Ensure webhook UUID is unique (critical for deduplication)"""
        for log in self:
            duplicate = self.search([
                ('id', '!=', log.id),
                ('webhook_uuid', '=', log.webhook_uuid),
            ], limit=1)
            if duplicate:
                raise ValidationError(
                    f"Webhook with UUID {log.webhook_uuid} already exists "
                    f"(received at {duplicate.timestamp})"
                )

    @api.model
    def check_duplicate_webhook(self, webhook_uuid):
        """
        Check if a webhook with this UUID has already been received.
        Used by webhook receivers to implement idempotent processing.

        Args:
            webhook_uuid (str): UUID to check

        Returns:
            bool: True if duplicate exists, False otherwise
        """
        existing = self.search([('webhook_uuid', '=', webhook_uuid)], limit=1)
        return bool(existing)

    @api.model
    def log_webhook(self, station_id, event_type, webhook_uuid, payload, processed=False, error_message=None):
        """
        Create a new webhook log entry.

        Args:
            station_id (int): ID of the station
            event_type (str): Type of event
            webhook_uuid (str): Unique webhook identifier
            payload (str): JSON payload
            processed (bool): Whether event was successfully processed
            error_message (str, optional): Error message if processing failed

        Returns:
            recordset: Created webhook_log record
        """
        # Check for duplicate first
        if self.check_duplicate_webhook(webhook_uuid):
            _logger.warning(
                f"Duplicate webhook {webhook_uuid} from station {station_id}, "
                "returning existing log entry"
            )
            return self.search([('webhook_uuid', '=', webhook_uuid)], limit=1)

        log_entry = self.create({
            'station_id': station_id,
            'event_type': event_type,
            'webhook_uuid': webhook_uuid,
            'payload': payload,
            'processed': processed,
            'error_message': error_message,
            'timestamp': fields.Datetime.now(),
        })

        _logger.info(
            f"Webhook logged: {event_type} from station {station_id} "
            f"(UUID: {webhook_uuid}, Processed: {processed})"
        )

        return log_entry

    def mark_processed(self, error_message=None):
        """
        Mark webhook as processed (with optional error).

        Args:
            error_message (str, optional): Error message if processing failed
        """
        self.ensure_one()
        self.write({
            'processed': True,
            'error_message': error_message,
        })

    @api.model
    def purge_old_logs(self, days=30):
        """
        Delete webhook logs older than specified days.
        Called by scheduled action for log retention.

        Args:
            days (int): Number of days to retain logs (default: 30)

        Returns:
            int: Number of logs deleted
        """
        threshold = datetime.now() - timedelta(days=days)
        old_logs = self.search([('timestamp', '<', threshold)])
        count = len(old_logs)

        if count > 0:
            old_logs.unlink()
            _logger.info(f"Purged {count} webhook logs older than {days} days")

        return count

    @api.model
    def get_recent_events(self, station_id=None, event_type=None, limit=20):
        """
        Get recent webhook events for monitoring dashboard.

        Args:
            station_id (int, optional): Filter by station
            event_type (str, optional): Filter by event type
            limit (int): Maximum number of events to return

        Returns:
            list: List of webhook log dictionaries
        """
        domain = []
        if station_id:
            domain.append(('station_id', '=', station_id))
        if event_type:
            domain.append(('event_type', '=', event_type))

        logs = self.search(domain, limit=limit, order='timestamp desc')

        return [{
            'id': log.id,
            'station_name': log.station_id.name,
            'event_type': log.event_type,
            'timestamp': log.timestamp.isoformat() if log.timestamp else None,
            'processed': log.processed,
            'error_message': log.error_message,
        } for log in logs]
