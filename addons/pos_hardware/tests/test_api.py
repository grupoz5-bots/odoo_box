# -*- coding: utf-8 -*-

from odoo.tests.common import HttpCase
import json


class TestPosHardwareApi(HttpCase):
    """Integration tests for REST API endpoints"""

    def setUp(self):
        super().setUp()
        self.Station = self.env['pos.hardware.station']
        self.Device = self.env['pos.hardware.device']
        self.PrintJob = self.env['pos.hardware.print_job']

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

    def test_station_register(self):
        """Test POST /pos/api/station/register"""
        payload = {
            'station_ip': '192.168.1.200',
            'hostname': 'pos-station-2',
            'pywebdriver_version': '3.0',
        }

        response = self.url_open(
            '/pos/api/station/register',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(data['success'])
        self.assertIn('station_id', data)
        self.assertIn('config_url', data)

    def test_station_get_config(self):
        """Test GET /pos/api/station/<station_id>/config"""
        url = f'/pos/api/station/{self.station.id}/config'
        response = self.url_open(url)

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertIn('station_id', data)
        self.assertIn('printer', data)
        self.assertEqual(data['station_id'], self.station.id)

    def test_station_get_config_not_found(self):
        """Test GET /pos/api/station/<invalid_id>/config"""
        url = '/pos/api/station/99999/config'
        response = self.url_open(url)

        self.assertEqual(response.status_code, 404)

    def test_station_update_status(self):
        """Test PUT /pos/api/station/<station_id>/status (heartbeat)"""
        payload = {
            'status': 'online',
            'devices': {
                'printer': {'status': 'online'},
            },
        }

        response = self.url_open(
            f'/pos/api/station/{self.station.id}/status',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(data['acknowledged'])

        # Verify station status updated
        self.station.invalidate_recordset()
        self.assertEqual(self.station.status, 'online')

    def test_station_check_status(self):
        """Test GET /pos/api/station/<station_id>/status (health check)"""
        url = f'/pos/api/station/{self.station.id}/status'
        response = self.url_open(url)

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['status'], 'ok')
        self.assertEqual(data['station_id'], self.station.id)

    def test_queue_get_jobs_empty(self):
        """Test GET /pos/api/queue/<station_id> with empty queue"""
        url = f'/pos/api/queue/{self.station.id}'
        response = self.url_open(url)

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(data), 0)

    def test_queue_get_jobs_fifo(self):
        """Test GET /pos/api/queue/<station_id> returns FIFO order"""
        # Create 3 print jobs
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

        # Poll queue
        url = f'/pos/api/queue/{self.station.id}'
        response = self.url_open(url)

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(data), 3)

        # Verify FIFO order
        self.assertEqual(data[0]['job_id'], job1.job_uuid)
        self.assertEqual(data[1]['job_id'], job2.job_uuid)
        self.assertEqual(data[2]['job_id'], job3.job_uuid)

    def test_queue_get_jobs_limit(self):
        """Test GET /pos/api/queue/<station_id>?limit=2"""
        # Create 5 jobs
        for i in range(5):
            self.PrintJob.create({
                'station_id': self.station.id,
                'receipt_data_base64': f'am9ie{i}'.encode().hex(),
            })

        # Poll with limit
        url = f'/pos/api/queue/{self.station.id}?limit=2'
        response = self.url_open(url)

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(data), 2)

    def test_print_job_create(self):
        """Test POST /pos/api/print-job/<station_id>"""
        payload = {
            'receipt_data': 'dGVzdCByZWNlaXB0',
            'copies': 2,
        }

        # Authenticate (required for this endpoint)
        self.authenticate('admin', 'admin')

        response = self.url_open(
            f'/pos/api/print-job/{self.station.id}',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(data['success'])
        self.assertIn('job_id', data)
        self.assertEqual(data['status'], 'queued')

    def test_print_job_create_invalid_station(self):
        """Test POST /pos/api/print-job/<invalid_id>"""
        payload = {'receipt_data': 'dGVzdA=='}

        self.authenticate('admin', 'admin')

        response = self.url_open(
            '/pos/api/print-job/99999',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(data['success'])
        self.assertIn('not found', data['message'])

    def test_print_job_create_no_printer(self):
        """Test creating print job when station has no printer"""
        # Create station without printer
        station_no_printer = self.Station.create({
            'name': 'Station No Printer',
            'station_ip': '192.168.1.201',
        })

        payload = {'receipt_data': 'dGVzdA=='}

        self.authenticate('admin', 'admin')

        response = self.url_open(
            f'/pos/api/print-job/{station_no_printer.id}',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertFalse(data['success'])
        self.assertIn('no printer', data['message'].lower())
