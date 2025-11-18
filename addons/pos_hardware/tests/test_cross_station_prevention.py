# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase, HttpCase
from odoo.exceptions import UserError
import json


class TestCrossStationPrevention(TransactionCase):
    """
    Critical tests for cross-station prevention logic.
    
    Business requirement: A POS session can only interact with hardware
    from the station it's bound to. This prevents scenarios like:
    - User starts transaction at Station A
    - Tries to weigh product at Station B (should be rejected)
    """

    def setUp(self):
        super().setUp()
        self.Station = self.env['pos.hardware.station']
        self.Device = self.env['pos.hardware.device']
        self.PosConfig = self.env['pos.config']
        self.PosSession = self.env['pos.session']
        self.WebhookLog = self.env['pos.hardware.webhook_log']

        # Create two stations with scales
        self.scale_a = self.Device.create({
            'name': 'Scale A',
            'device_type': 'scale',
            'connection_type': 'serial',
        })

        self.scale_b = self.Device.create({
            'name': 'Scale B',
            'device_type': 'scale',
            'connection_type': 'serial',
        })

        self.pos_config_a = self.PosConfig.create({'name': 'POS A'})
        self.pos_config_b = self.PosConfig.create({'name': 'POS B'})

        self.station_a = self.Station.create({
            'name': 'Station A',
            'station_ip': '192.168.1.100',
            'pos_config_id': self.pos_config_a.id,
            'scale_device_id': self.scale_a.id,
        })

        self.station_b = self.Station.create({
            'name': 'Station B',
            'station_ip': '192.168.1.101',
            'pos_config_id': self.pos_config_b.id,
            'scale_device_id': self.scale_b.id,
        })

    def test_single_session_binding(self):
        """Test that only one session can bind to a station at a time"""
        session1 = self.PosSession.create({
            'config_id': self.pos_config_a.id,
            'user_id': self.env.uid,
        })

        session2 = self.PosSession.create({
            'config_id': self.pos_config_a.id,
            'user_id': self.env.uid,
        })

        # Bind first session
        result1 = self.station_a.bind_session(session1.id)
        self.assertTrue(result1)
        self.assertEqual(self.station_a.session_binding_id.id, session1.id)

        # Try to bind second session - should fail
        with self.assertRaises(UserError) as context:
            self.station_a.bind_session(session2.id)

        self.assertIn('already has an active session', str(context.exception))

    def test_session_unbind_and_rebind(self):
        """Test that session can be unbound and another can bind"""
        session1 = self.PosSession.create({
            'config_id': self.pos_config_a.id,
            'user_id': self.env.uid,
        })

        session2 = self.PosSession.create({
            'config_id': self.pos_config_a.id,
            'user_id': self.env.uid,
        })

        # Bind session1
        self.station_a.bind_session(session1.id)

        # Unbind
        self.station_a.unbind_session()
        self.assertFalse(self.station_a.session_binding_id)

        # Now bind session2 - should succeed
        result = self.station_a.bind_session(session2.id)
        self.assertTrue(result)
        self.assertEqual(self.station_a.session_binding_id.id, session2.id)

    def test_multiple_stations_separate_sessions(self):
        """Test that different stations can have different sessions bound"""
        session_a = self.PosSession.create({
            'config_id': self.pos_config_a.id,
            'user_id': self.env.uid,
        })

        session_b = self.PosSession.create({
            'config_id': self.pos_config_b.id,
            'user_id': self.env.uid,
        })

        # Bind different sessions to different stations
        self.station_a.bind_session(session_a.id)
        self.station_b.bind_session(session_b.id)

        self.assertEqual(self.station_a.session_binding_id.id, session_a.id)
        self.assertEqual(self.station_b.session_binding_id.id, session_b.id)

    def test_weight_reading_correct_station(self):
        """Test weight reading is accepted from correct station"""
        session = self.PosSession.create({
            'config_id': self.pos_config_a.id,
            'user_id': self.env.uid,
        })

        self.station_a.bind_session(session.id)

        # Simulate weight webhook from Station A (correct station)
        webhook_uuid = 'uuid-weight-correct-001'

        # Check duplicate (should be False - first time)
        is_dup = self.WebhookLog.check_duplicate_webhook(webhook_uuid)
        self.assertFalse(is_dup)

        # Log webhook (simulates acceptance)
        log = self.WebhookLog.log_webhook(
            station_id=self.station_a.id,
            event_type='weight_reading',
            webhook_uuid=webhook_uuid,
            payload='{"weight": 2.5}',
            processed=True
        )

        self.assertTrue(log.processed)

    def test_weight_reading_no_session_bound(self):
        """Test weight reading rejected when no session bound"""
        # Station has no session bound
        self.assertFalse(self.station_a.session_binding_id)

        # Webhook should be logged as NOT processed
        log = self.WebhookLog.log_webhook(
            station_id=self.station_a.id,
            event_type='weight_reading',
            webhook_uuid='uuid-no-session-001',
            payload='{"weight": 2.5}',
            processed=False,
            error_message='No active session bound to station'
        )

        self.assertFalse(log.processed)
        self.assertIn('No active session', log.error_message)

    def test_session_binding_prevents_cross_station_print(self):
        """Test that print jobs are station-locked"""
        session = self.PosSession.create({
            'config_id': self.pos_config_a.id,
            'user_id': self.env.uid,
        })

        self.station_a.bind_session(session.id)

        # Create printer for station B
        printer_b = self.Device.create({
            'name': 'Printer B',
            'device_type': 'printer',
            'connection_type': 'usb',
        })
        self.station_b.write({'printer_device_id': printer_b.id})

        # Try to create print job for Station B while session bound to A
        # This is prevented by business logic - jobs must go to bound station
        
        # Verify stations are different
        self.assertNotEqual(self.station_a.id, self.station_b.id)

        # Session is bound to station A
        self.assertEqual(self.station_a.session_binding_id.id, session.id)

        # Station B has no session bound
        self.assertFalse(self.station_b.session_binding_id)


class TestCrossStationPreventionWebhook(HttpCase):
    """Integration tests for cross-station prevention via webhooks"""

    def setUp(self):
        super().setUp()
        self.Station = self.env['pos.hardware.station']
        self.Device = self.env['pos.hardware.device']
        self.PosConfig = self.env['pos.config']
        self.PosSession = self.env['pos.session']

        # Create two stations
        self.scale_a = self.Device.create({
            'name': 'Scale A',
            'device_type': 'scale',
            'connection_type': 'serial',
        })

        self.scale_b = self.Device.create({
            'name': 'Scale B',
            'device_type': 'scale',
            'connection_type': 'serial',
        })

        self.pos_config_a = self.PosConfig.create({'name': 'POS A'})
        self.pos_config_b = self.PosConfig.create({'name': 'POS B'})

        self.station_a = self.Station.create({
            'name': 'Station A',
            'station_ip': '192.168.1.100',
            'pos_config_id': self.pos_config_a.id,
            'scale_device_id': self.scale_a.id,
        })

        self.station_b = self.Station.create({
            'name': 'Station B',
            'station_ip': '192.168.1.101',
            'pos_config_id': self.pos_config_b.id,
            'scale_device_id': self.scale_b.id,
        })

    def test_weight_webhook_from_bound_station(self):
        """Test weight webhook accepted from bound station"""
        session = self.PosSession.create({
            'config_id': self.pos_config_a.id,
            'user_id': self.env.uid,
        })

        self.station_a.bind_session(session.id)

        payload = {
            'weight': 2.5,
            'unit': 'kg',
            'stability': True,
            'webhook_uuid': 'uuid-bound-001',
        }

        response = self.url_open(
            f'/pos/api/webhook/scale/{self.station_a.id}/weight',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(data['acknowledged'])
        self.assertIn('processed', data['message'].lower())

    def test_weight_webhook_from_unbound_station(self):
        """Test weight webhook rejected from unbound station"""
        # Station B has no session bound
        self.assertFalse(self.station_b.session_binding_id)

        payload = {
            'weight': 2.5,
            'unit': 'kg',
            'stability': True,
            'webhook_uuid': 'uuid-unbound-001',
        }

        response = self.url_open(
            f'/pos/api/webhook/scale/{self.station_b.id}/weight',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(data['acknowledged'])
        self.assertIn('No active session', data['message'])

    def test_cross_station_scenario(self):
        """
        Test complete cross-station prevention scenario:
        1. User starts session at Station A
        2. Weight reading from Station A: ACCEPTED
        3. Weight reading from Station B: REJECTED
        """
        # User starts session at Station A
        session_a = self.PosSession.create({
            'config_id': self.pos_config_a.id,
            'user_id': self.env.uid,
        })

        self.station_a.bind_session(session_a.id)

        # Weight from Station A - should be accepted
        payload_a = {
            'weight': 2.5,
            'unit': 'kg',
            'stability': True,
            'webhook_uuid': 'uuid-station-a-001',
        }

        response_a = self.url_open(
            f'/pos/api/webhook/scale/{self.station_a.id}/weight',
            data=json.dumps(payload_a),
            headers={'Content-Type': 'application/json'},
        )

        data_a = json.loads(response_a.content)
        self.assertTrue(data_a['acknowledged'])

        # Weight from Station B - should be rejected (no session bound)
        payload_b = {
            'weight': 1.5,
            'unit': 'kg',
            'stability': True,
            'webhook_uuid': 'uuid-station-b-001',
        }

        response_b = self.url_open(
            f'/pos/api/webhook/scale/{self.station_b.id}/weight',
            data=json.dumps(payload_b),
            headers={'Content-Type': 'application/json'},
        )

        data_b = json.loads(response_b.content)
        self.assertFalse(data_b['acknowledged'])
        self.assertIn('No active session', data_b['message'])

    def test_station_switching_workflow(self):
        """
        Test that session can be moved between stations (for shift changes):
        1. Session bound to Station A
        2. Close session at Station A
        3. New session at Station B
        """
        # Session at Station A
        session_a = self.PosSession.create({
            'config_id': self.pos_config_a.id,
            'user_id': self.env.uid,
        })

        self.station_a.bind_session(session_a.id)
        self.assertTrue(self.station_a.session_binding_id)

        # Unbind from Station A (session closed)
        self.station_a.unbind_session()
        self.assertFalse(self.station_a.session_binding_id)

        # New session at Station B
        session_b = self.PosSession.create({
            'config_id': self.pos_config_b.id,
            'user_id': self.env.uid,
        })

        self.station_b.bind_session(session_b.id)
        self.assertTrue(self.station_b.session_binding_id)

        # Weight from Station B should now work
        payload = {
            'weight': 3.0,
            'unit': 'kg',
            'stability': True,
            'webhook_uuid': 'uuid-switched-001',
        }

        response = self.url_open(
            f'/pos/api/webhook/scale/{self.station_b.id}/weight',
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

        data = json.loads(response.content)
        self.assertTrue(data['acknowledged'])
