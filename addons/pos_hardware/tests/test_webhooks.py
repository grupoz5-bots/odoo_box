# -*- coding: utf-8 -*-

from odoo.tests.common import HttpCase
import json


class TestPosHardwareWebhooks(HttpCase):
    """Integration tests for webhook endpoints"""

    def setUp(self):
        super().setUp()
        self.Station = self.env['pos.hardware.station']
        self.Device = self.env['pos.hardware.device']
        self.WebhookLog = self.env['pos.hardware.webhook_log']
        self.PrintJob = self.env['pos.hardware.print_job']
        self.PosConfig = self.env['pos.config']
        self.PosSession = self.env['pos.session']

        # Create test station with devices
        self.printer = self.Device.create({
            'name': 'Test Printer',
            'device_type': 'printer',
            'connection_type': 'usb',
        })

        self.scale = self.Device.create({
            'name': 'Test Scale',
            'device_type': 'scale',
            'connection_type': 'serial',
        })

        self.pos_config = self.PosConfig.create({
            'name': 'Test POS',
        })

        self.station = self.Station.create({
            'name': 'Station A',
            'station_ip': '192.168.1.100',
            'pos_config_id': self.pos_config.id,
            'printer_device_id': self.printer.id,
            'scale_device_id': self.scale.id,
        })

    def test_webhook_weight_reading_no_session(self):
        """Test weight webhook when no session bound (should reject)"""
        payload = {
            'weight': 2.5,
            'unit': 'kg',
            'timestamp': '2025-11-18T14:30:00Z',
            'stability': True,
            'webhook_uuid': 'uuid-weight-001',
        }

        response = self.url_open(
            f'/pos/api/webhook/scale/{self.station.id}/weight',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(data['acknowledged'])
        self.assertIn('No active session', data['message'])

    def test_webhook_weight_reading_with_session(self):
        """Test weight webhook when session is bound"""
        # Create and bind session
        session = self.PosSession.create({
            'config_id': self.pos_config.id,
            'user_id': self.env.uid,
        })
        self.station.bind_session(session.id)

        payload = {
            'weight': 2.5,
            'unit': 'kg',
            'timestamp': '2025-11-18T14:30:00Z',
            'stability': True,
            'webhook_uuid': 'uuid-weight-002',
        }

        response = self.url_open(
            f'/pos/api/webhook/scale/{self.station.id}/weight',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(data['acknowledged'])

        # Verify webhook logged
        log = self.WebhookLog.search([('webhook_uuid', '=', 'uuid-weight-002')])
        self.assertTrue(log.exists())
        self.assertTrue(log.processed)

    def test_webhook_weight_deduplication(self):
        """Test webhook deduplication (idempotency)"""
        # Create and bind session
        session = self.PosSession.create({
            'config_id': self.pos_config.id,
            'user_id': self.env.uid,
        })
        self.station.bind_session(session.id)

        payload = {
            'weight': 2.5,
            'unit': 'kg',
            'webhook_uuid': 'uuid-weight-dup-001',
        }

        # First request
        response1 = self.url_open(
            f'/pos/api/webhook/scale/{self.station.id}/weight',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data1 = json.loads(response1.content)
        self.assertTrue(data1['acknowledged'])

        # Second request (duplicate)
        response2 = self.url_open(
            f'/pos/api/webhook/scale/{self.station.id}/weight',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data2 = json.loads(response2.content)
        self.assertTrue(data2['acknowledged'])
        self.assertIn('Duplicate', data2['message'])

        # Verify only one log entry
        logs = self.WebhookLog.search([('webhook_uuid', '=', 'uuid-weight-dup-001')])
        self.assertEqual(len(logs), 1)

    def test_webhook_device_status(self):
        """Test POST /pos/api/webhook/device/<station_id>/status"""
        payload = {
            'device_type': 'printer',
            'status': 'online',
            'message': 'Printer ready',
            'timestamp': '2025-11-18T14:30:00Z',
            'webhook_uuid': 'uuid-status-001',
        }

        response = self.url_open(
            f'/pos/api/webhook/device/{self.station.id}/status',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(data['acknowledged'])

        # Verify device status updated
        self.printer.invalidate_recordset()
        self.assertEqual(self.printer.status, 'online')

    def test_webhook_device_status_deduplication(self):
        """Test device status webhook deduplication"""
        payload = {
            'device_type': 'printer',
            'status': 'online',
            'webhook_uuid': 'uuid-status-dup-001',
        }

        # First request
        response1 = self.url_open(
            f'/pos/api/webhook/device/{self.station.id}/status',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        # Second request (duplicate)
        response2 = self.url_open(
            f'/pos/api/webhook/device/{self.station.id}/status',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data1 = json.loads(response1.content)
        data2 = json.loads(response2.content)

        self.assertTrue(data1['acknowledged'])
        self.assertTrue(data2['acknowledged'])
        self.assertIn('Duplicate', data2['message'])

    def test_webhook_error(self):
        """Test POST /pos/api/webhook/error/<station_id>"""
        payload = {
            'error_code': 'PRINTER_OFFLINE',
            'message': 'USB device disconnected',
            'timestamp': '2025-11-18T14:30:00Z',
            'webhook_uuid': 'uuid-error-001',
        }

        response = self.url_open(
            f'/pos/api/webhook/error/{self.station.id}',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(data['acknowledged'])

        # Verify station status set to error
        self.station.invalidate_recordset()
        self.assertEqual(self.station.status, 'error')

    def test_webhook_print_result_success(self):
        """Test POST /pos/api/webhook/print-job/<station_id>/result (success)"""
        # Create print job
        job = self.PrintJob.create({
            'station_id': self.station.id,
            'receipt_data_base64': 'dGVzdA==',
        })

        payload = {
            'job_id': job.job_uuid,
            'status': 'printed',
            'timestamp': '2025-11-18T14:30:30Z',
            'webhook_uuid': 'uuid-result-001',
        }

        response = self.url_open(
            f'/pos/api/webhook/print-job/{self.station.id}/result',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(data['acknowledged'])

        # Verify job marked as printed
        job.invalidate_recordset()
        self.assertEqual(job.status, 'printed')
        self.assertTrue(job.printed_at)

    def test_webhook_print_result_failure(self):
        """Test POST /pos/api/webhook/print-job/<station_id>/result (failure)"""
        # Create print job
        job = self.PrintJob.create({
            'station_id': self.station.id,
            'receipt_data_base64': 'dGVzdA==',
        })

        payload = {
            'job_id': job.job_uuid,
            'status': 'failed',
            'message': 'Paper jam',
            'timestamp': '2025-11-18T14:30:30Z',
            'webhook_uuid': 'uuid-result-002',
        }

        response = self.url_open(
            f'/pos/api/webhook/print-job/{self.station.id}/result',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(data['acknowledged'])

        # Verify job marked as failed
        job.invalidate_recordset()
        self.assertEqual(job.status, 'failed')
        self.assertEqual(job.error_message, 'Paper jam')

    def test_webhook_print_result_not_found(self):
        """Test print result webhook with invalid job_id"""
        payload = {
            'job_id': 'invalid-job-uuid',
            'status': 'printed',
            'webhook_uuid': 'uuid-result-003',
        }

        response = self.url_open(
            f'/pos/api/webhook/print-job/{self.station.id}/result',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(data['acknowledged'])
        self.assertIn('not found', data['message'])

    def test_webhook_missing_uuid(self):
        """Test webhook with missing webhook_uuid (should reject)"""
        payload = {
            'weight': 2.5,
            'unit': 'kg',
            # Missing webhook_uuid
        }

        response = self.url_open(
            f'/pos/api/webhook/scale/{self.station.id}/weight',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(data['acknowledged'])
        self.assertIn('Missing webhook_uuid', data['message'])

    def test_webhook_invalid_station(self):
        """Test webhook with invalid station_id"""
        payload = {
            'weight': 2.5,
            'webhook_uuid': 'uuid-invalid-station',
        }

        response = self.url_open(
            '/pos/api/webhook/scale/99999/weight',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(data['acknowledged'])
        self.assertIn('not found', data['message'])
