# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
import time


class TestHardwareDevice(TransactionCase):
    """Unit tests for pos.hardware.device model"""

    def setUp(self):
        super().setUp()
        self.Device = self.env['pos.hardware.device']

    def test_device_creation_printer(self):
        """Test creating a printer device"""
        printer = self.Device.create({
            'name': 'Test Printer',
            'device_type': 'printer',
            'connection_type': 'usb',
            'device_path': '/dev/usb/lp0',
        })

        self.assertEqual(printer.device_type, 'printer')
        self.assertEqual(printer.status, 'offline')
        self.assertTrue(printer.name)

    def test_device_creation_scale(self):
        """Test creating a scale device"""
        scale = self.Device.create({
            'name': 'Test Scale',
            'device_type': 'scale',
            'connection_type': 'serial',
            'device_path': '/dev/ttyUSB0',
        })

        self.assertEqual(scale.device_type, 'scale')
        self.assertEqual(scale.connection_type, 'serial')

    def test_device_type_constraint(self):
        """Test that device_type must be printer or scale"""
        with self.assertRaises(ValidationError):
            self.Device.create({
                'name': 'Invalid Device',
                'device_type': 'scanner',  # Invalid type
                'connection_type': 'usb',
            })

    def test_set_status_online(self):
        """Test setting device status to online"""
        device = self.Device.create({
            'name': 'Test Device',
            'device_type': 'printer',
            'connection_type': 'usb',
        })

        device.set_status('online', message='Device connected')

        self.assertEqual(device.status, 'online')
        self.assertEqual(device.last_error_message, 'Device connected')
        self.assertTrue(device.last_status_change)

    def test_set_status_error(self):
        """Test setting device status to error"""
        device = self.Device.create({
            'name': 'Test Device',
            'device_type': 'printer',
            'connection_type': 'usb',
        })

        device.set_status('error', message='Paper jam')

        self.assertEqual(device.status, 'error')
        self.assertEqual(device.last_error_message, 'Paper jam')

    def test_is_available_online(self):
        """Test that online devices are available"""
        device = self.Device.create({
            'name': 'Test Device',
            'device_type': 'printer',
            'connection_type': 'usb',
        })

        device.set_status('online')
        self.assertTrue(device.is_available())

    def test_is_available_offline(self):
        """Test that offline devices are not available"""
        device = self.Device.create({
            'name': 'Test Device',
            'device_type': 'printer',
            'connection_type': 'usb',
        })

        self.assertFalse(device.is_available())

    def test_is_available_error(self):
        """Test that error devices are not available"""
        device = self.Device.create({
            'name': 'Test Device',
            'device_type': 'printer',
            'connection_type': 'usb',
        })

        device.set_status('error')
        self.assertFalse(device.is_available())


class TestHardwareStation(TransactionCase):
    """Unit tests for pos.hardware.station model"""

    def setUp(self):
        super().setUp()
        self.Station = self.env['pos.hardware.station']
        self.Device = self.env['pos.hardware.device']
        self.PosConfig = self.env['pos.config']
        self.PosSession = self.env['pos.session']

        # Create test devices
        self.printer = self.Device.create({
            'name': 'Test Printer',
            'device_type': 'printer',
            'connection_type': 'usb',
            'device_path': '/dev/usb/lp0',
        })

        self.scale = self.Device.create({
            'name': 'Test Scale',
            'device_type': 'scale',
            'connection_type': 'serial',
            'device_path': '/dev/ttyUSB0',
        })

        # Create POS config
        self.pos_config = self.PosConfig.create({
            'name': 'Test POS',
        })

    def test_station_creation(self):
        """Test creating a hardware station"""
        station = self.Station.create({
            'name': 'Station A',
            'station_ip': '192.168.1.100',
            'station_port': 8069,
            'pos_config_id': self.pos_config.id,
            'printer_device_id': self.printer.id,
            'scale_device_id': self.scale.id,
        })

        self.assertEqual(station.name, 'Station A')
        self.assertEqual(station.status, 'offline')
        self.assertEqual(station.printer_device_id.id, self.printer.id)
        self.assertEqual(station.scale_device_id.id, self.scale.id)

    def test_printer_type_constraint(self):
        """Test that printer_device_id must be a printer"""
        with self.assertRaises(ValidationError):
            self.Station.create({
                'name': 'Invalid Station',
                'station_ip': '192.168.1.100',
                'printer_device_id': self.scale.id,  # Scale, not printer!
            })

    def test_scale_type_constraint(self):
        """Test that scale_device_id must be a scale"""
        with self.assertRaises(ValidationError):
            self.Station.create({
                'name': 'Invalid Station',
                'station_ip': '192.168.1.100',
                'scale_device_id': self.printer.id,  # Printer, not scale!
            })

    def test_bind_session(self):
        """Test binding a POS session to a station"""
        station = self.Station.create({
            'name': 'Station A',
            'station_ip': '192.168.1.100',
        })

        # Create POS session
        session = self.PosSession.create({
            'config_id': self.pos_config.id,
            'user_id': self.env.uid,
        })

        # Bind session
        result = station.bind_session(session.id)

        self.assertTrue(result)
        self.assertEqual(station.session_binding_id.id, session.id)

    def test_bind_session_already_bound(self):
        """Test that binding fails if session already bound"""
        station = self.Station.create({
            'name': 'Station A',
            'station_ip': '192.168.1.100',
        })

        session1 = self.PosSession.create({
            'config_id': self.pos_config.id,
            'user_id': self.env.uid,
        })

        session2 = self.PosSession.create({
            'config_id': self.pos_config.id,
            'user_id': self.env.uid,
        })

        # Bind first session
        station.bind_session(session1.id)

        # Try to bind second session - should fail
        with self.assertRaises(UserError):
            station.bind_session(session2.id)

    def test_unbind_session(self):
        """Test unbinding a session from a station"""
        station = self.Station.create({
            'name': 'Station A',
            'station_ip': '192.168.1.100',
        })

        session = self.PosSession.create({
            'config_id': self.pos_config.id,
            'user_id': self.env.uid,
        })

        # Bind and unbind
        station.bind_session(session.id)
        self.assertTrue(station.session_binding_id)

        result = station.unbind_session()

        self.assertTrue(result)
        self.assertFalse(station.session_binding_id)

    def test_get_device_config(self):
        """Test generating device configuration"""
        station = self.Station.create({
            'name': 'Station A',
            'station_ip': '192.168.1.100',
            'printer_device_id': self.printer.id,
            'scale_device_id': self.scale.id,
        })

        config = station.get_device_config()

        self.assertIn('station_id', config)
        self.assertIn('printer', config)
        self.assertIn('scale', config)
        self.assertEqual(config['station_id'], station.id)

    def test_register_from_pywebdriver(self):
        """Test heartbeat registration"""
        station = self.Station.create({
            'name': 'Station A',
            'station_ip': '192.168.1.100',
        })

        # Initially offline
        self.assertEqual(station.status, 'offline')

        # Register
        station.register_from_pywebdriver()

        # Should be online with heartbeat
        self.assertEqual(station.status, 'online')
        self.assertTrue(station.last_heartbeat)


class TestPrintJob(TransactionCase):
    """Unit tests for pos.hardware.print_job model (FIFO queue logic)"""

    def setUp(self):
        super().setUp()
        self.PrintJob = self.env['pos.hardware.print_job']
        self.Station = self.env['pos.hardware.station']
        self.Device = self.env['pos.hardware.device']

        # Create test station
        self.printer = self.Device.create({
            'name': 'Test Printer',
            'device_type': 'printer',
            'connection_type': 'usb',
        })

        self.station = self.Station.create({
            'name': 'Station A',
            'station_ip': '192.168.1.100',
            'printer_device_id': self.printer.id,
        })

    def test_print_job_creation(self):
        """Test creating a print job"""
        job = self.PrintJob.create({
            'station_id': self.station.id,
            'receipt_data_base64': 'dGVzdCBkYXRh',  # "test data" in base64
            'copies': 1,
        })

        self.assertTrue(job.job_uuid)
        self.assertEqual(job.status, 'pending')
        self.assertEqual(job.station_id.id, self.station.id)

    def test_station_immutability(self):
        """Test that station_id cannot be changed after creation"""
        job = self.PrintJob.create({
            'station_id': self.station.id,
            'receipt_data_base64': 'dGVzdA==',
        })

        station2 = self.Station.create({
            'name': 'Station B',
            'station_ip': '192.168.1.101',
        })

        # Try to change station_id - should fail
        with self.assertRaises(ValidationError):
            job.write({'station_id': station2.id})

    def test_fifo_ordering(self):
        """Test that jobs are returned in FIFO order"""
        # Create jobs with slight delays to ensure ordering
        job1 = self.PrintJob.create({
            'station_id': self.station.id,
            'receipt_data_base64': 'am9iMQ==',  # "job1"
        })
        time.sleep(0.01)

        job2 = self.PrintJob.create({
            'station_id': self.station.id,
            'receipt_data_base64': 'am9iMg==',  # "job2"
        })
        time.sleep(0.01)

        job3 = self.PrintJob.create({
            'station_id': self.station.id,
            'receipt_data_base64': 'am9iMw==',  # "job3"
        })

        # Get FIFO queue
        queue = self.PrintJob.get_fifo_queue(self.station.id)

        # Verify order
        self.assertEqual(len(queue), 3)
        self.assertEqual(queue[0].id, job1.id)
        self.assertEqual(queue[1].id, job2.id)
        self.assertEqual(queue[2].id, job3.id)

    def test_fifo_queue_limit(self):
        """Test that get_fifo_queue respects limit"""
        for i in range(5):
            self.PrintJob.create({
                'station_id': self.station.id,
                'receipt_data_base64': f'am9ie{i}'.encode().hex(),
            })
            time.sleep(0.01)

        # Get only first 3
        queue = self.PrintJob.get_fifo_queue(self.station.id, limit=3)

        self.assertEqual(len(queue), 3)

    def test_queue_for_printing(self):
        """Test moving job from pending to queued"""
        job = self.PrintJob.create({
            'station_id': self.station.id,
            'receipt_data_base64': 'dGVzdA==',
        })

        self.assertEqual(job.status, 'pending')

        job.queue_for_printing()

        self.assertEqual(job.status, 'queued')

    def test_mark_printed(self):
        """Test marking job as printed"""
        job = self.PrintJob.create({
            'station_id': self.station.id,
            'receipt_data_base64': 'dGVzdA==',
        })

        job.mark_printed()

        self.assertEqual(job.status, 'printed')
        self.assertTrue(job.printed_at)

    def test_mark_failed(self):
        """Test marking job as failed"""
        job = self.PrintJob.create({
            'station_id': self.station.id,
            'receipt_data_base64': 'dGVzdA==',
        })

        job.mark_failed(error_message='Printer offline')

        self.assertEqual(job.status, 'failed')
        self.assertEqual(job.error_message, 'Printer offline')

    def test_fifo_excludes_completed_jobs(self):
        """Test that FIFO queue excludes printed/failed jobs"""
        job1 = self.PrintJob.create({
            'station_id': self.station.id,
            'receipt_data_base64': 'am9iMQ==',
        })

        job2 = self.PrintJob.create({
            'station_id': self.station.id,
            'receipt_data_base64': 'am9iMg==',
        })

        job3 = self.PrintJob.create({
            'station_id': self.station.id,
            'receipt_data_base64': 'am9iMw==',
        })

        # Mark job1 as printed
        job1.mark_printed()

        # Get queue
        queue = self.PrintJob.get_fifo_queue(self.station.id)

        # Should only have job2 and job3
        self.assertEqual(len(queue), 2)
        self.assertNotIn(job1, queue)
        self.assertIn(job2, queue)
        self.assertIn(job3, queue)


class TestWebhookLog(TransactionCase):
    """Unit tests for pos.hardware.webhook_log model (deduplication)"""

    def setUp(self):
        super().setUp()
        self.WebhookLog = self.env['pos.hardware.webhook_log']
        self.Station = self.env['pos.hardware.station']

        self.station = self.Station.create({
            'name': 'Station A',
            'station_ip': '192.168.1.100',
        })

    def test_log_webhook(self):
        """Test logging a webhook"""
        webhook = self.WebhookLog.log_webhook(
            station_id=self.station.id,
            event_type='weight_reading',
            webhook_uuid='uuid-12345',
            payload='{"weight": 2.5}',
            processed=True
        )

        self.assertTrue(webhook)
        self.assertEqual(webhook.webhook_uuid, 'uuid-12345')
        self.assertEqual(webhook.event_type, 'weight_reading')
        self.assertTrue(webhook.processed)

    def test_check_duplicate_webhook_new(self):
        """Test checking for duplicate when webhook is new"""
        is_duplicate = self.WebhookLog.check_duplicate_webhook('uuid-new-123')

        self.assertFalse(is_duplicate)

    def test_check_duplicate_webhook_existing(self):
        """Test checking for duplicate when webhook already exists"""
        # Log webhook
        self.WebhookLog.log_webhook(
            station_id=self.station.id,
            event_type='weight_reading',
            webhook_uuid='uuid-existing-456',
            payload='{}',
            processed=True
        )

        # Check for duplicate
        is_duplicate = self.WebhookLog.check_duplicate_webhook('uuid-existing-456')

        self.assertTrue(is_duplicate)

    def test_webhook_deduplication_flow(self):
        """Test complete deduplication flow"""
        webhook_uuid = 'uuid-test-789'

        # First request
        is_dup_1 = self.WebhookLog.check_duplicate_webhook(webhook_uuid)
        self.assertFalse(is_dup_1)

        # Log webhook
        self.WebhookLog.log_webhook(
            station_id=self.station.id,
            event_type='weight_reading',
            webhook_uuid=webhook_uuid,
            payload='{}',
            processed=True
        )

        # Retry request (duplicate)
        is_dup_2 = self.WebhookLog.check_duplicate_webhook(webhook_uuid)
        self.assertTrue(is_dup_2)

    def test_cleanup_old_logs(self):
        """Test cleanup of old webhook logs"""
        # Create old webhook (31 days ago)
        old_webhook = self.WebhookLog.create({
            'station_id': self.station.id,
            'event_type': 'weight_reading',
            'webhook_uuid': 'uuid-old',
            'payload': '{}',
            'processed': True,
            'received_at': datetime.now() - timedelta(days=31),
        })

        # Create recent webhook
        recent_webhook = self.WebhookLog.create({
            'station_id': self.station.id,
            'event_type': 'weight_reading',
            'webhook_uuid': 'uuid-recent',
            'payload': '{}',
            'processed': True,
        })

        # Cleanup
        self.WebhookLog.cleanup_old_logs(retention_days=30)

        # Old should be deleted, recent should remain
        self.assertFalse(old_webhook.exists())
        self.assertTrue(recent_webhook.exists())
