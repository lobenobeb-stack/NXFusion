import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import queue
import ssl
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from fusioncore import network, network_ui, online
from fusioncore.companion import Companion

ROOT = Path(__file__).resolve().parents[1]
TABLE = '| [Example](0100152000022000/README.md) | `0100152000022000` | 1.4 |'


class Feeds(unittest.TestCase):
    def test_local_lookup(self):
        get = Mock(side_effect=[TABLE, '[{"draft":true,"tag_name":"draft"},{"draft":false,"tag_name":"v1-beta"}]'])
        result = online.lookup('0100152000022000', get)
        self.assertIn('Example · 1.4', result)
        self.assertIn('v1-beta', result)
        self.assertNotIn('draft', result)
        self.assertEqual([c.args for c in get.call_args_list], [(online.PROFILES,), (online.RELEASES,)])

    def test_unavailable(self):
        with self.assertRaises(ValueError):
            online.lookup('bad', None)
        self.assertEqual(online.lookup('', Mock(side_effect=OSError())).count('unavailable'), 2)
        self.assertEqual(online.lookup('', lambda url: 'bad').count('unavailable'), 2)

    def test_unknown_runtime_and_injected_mode(self):
        with tempfile.TemporaryDirectory() as work:
            dest = Path(work) / 'env.txt'
            for mode in ('online', 'lan', 'off', 'lan\nDM_NETWORK=online'):
                with self.assertRaises(ValueError):
                    network.export_game_network(work, dest, mode)
                self.assertFalse(dest.exists())
            with patch.object(network, 'internet_supported', return_value=True):
                with self.assertRaises(ValueError):
                    network.export_game_network(work, dest, 'online', '10.0.0.3')
                network.export_game_network(work, dest, 'online')
                self.assertEqual(dest.read_bytes(), b'DM_NETWORK=online\n')
                with self.assertRaises(FileExistsError):
                    network.export_game_network(work, dest, 'online')


class Session(unittest.TestCase):
    def setUp(self):
        self.events = queue.Queue()
        self.host = Companion('127.0.0.1', self.events)
        self.addCleanup(self.host.worker.join, 4)
        self.addCleanup(self.host.stop)

    def request(self, path='/v1/status', method='GET', token=None, body=None):
        host = self.host
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        conn = http.client.HTTPSConnection(*host.server_address, context=context, timeout=4)
        try:
            conn.connect()
            cert = conn.sock.getpeercert(binary_form=True)
            self.assertEqual(base64.b64encode(hashlib.sha256(cert).digest()).decode(), host.pairing.split()[1])
            conn.request(method, path, headers={'Authorization': 'Bearer '+(token or host.token)}, body=body)
            r = conn.getresponse()
            return r.status, r.read()
        finally:
            conn.close()

    def test_reject(self):
        with self.assertRaises(ValueError):
            Companion('0.0.0.0', self.events)
        self.assertEqual(self.request(token='wrong')[0], 403)
        self.assertEqual(self.request('/v1/build')[0], 404)
        self.assertEqual(self.request('/v1/status?x=y')[0], 404)
        self.assertEqual(self.request('/v1/build', 'POST', body=b'file')[0], 400)
        self.assertTrue(self.events.empty())

    def test_build_and_revoke(self):
        self.assertEqual(self.request('/v1/build', 'POST')[0], 202)
        self.assertEqual(self.events.get(timeout=1), ('phone', self.host))
        self.assertEqual(self.request('/v1/build', 'POST')[0], 409)
        self.host.set_state('working')
        self.assertEqual(json.loads(self.request()[1]), dict(state='working', platform=self.host.platform))
        self.assertTrue(self.events.empty())
        self.host.stop()
        self.host.worker.join(4)
        self.assertFalse(self.host.active())
        self.assertFalse(self.host.worker.is_alive())

    def test_desktop_must_approve(self):
        ui = Mock(companion=self.host, running=False, vars={'Executable': Mock()})
        self.host.request_build()
        with patch.object(sys, 'platform', 'win32'), patch.object(network_ui.messagebox, 'askyesno', return_value=False):
            network_ui.phone_request(ui, self.host)
            ui.start_next_windows.assert_not_called()
            self.assertEqual(self.host.state, 'declined')
        for platform in ['win32', 'darwin']:
            self.host.state = 'awaiting'
            with patch.object(sys, 'platform', platform), patch.object(network_ui.messagebox, 'askyesno', return_value=True):
                network_ui.phone_request(ui, self.host)
        ui.start_next_windows.assert_called_once()
        ui.start_mac077.assert_called_once()

    @unittest.skipUnless(sys.platform == 'darwin', 'Requires Apple frameworks')
    def test_swift_client(self):
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / 'client'
            subprocess.run(['xcrun', 'swiftc', '-swift-version', '5', '-parse-as-library',
                            ROOT/'mobile/NXFusionOnline.swift', ROOT/'mobile/tests/StudioClient.swift',
                            '-o', exe], check=True, timeout=120)
            subprocess.run([exe], input=self.host.pairing+'\n', text=True, check=True, timeout=60)
            self.assertEqual(self.events.get(timeout=1), ('phone', self.host))
            self.assertTrue(self.events.empty())


@unittest.skipIf(sys.platform.startswith('linux') and not os.getenv('DISPLAY'), 'Run under Xvfb')
class StudioNetwork(unittest.TestCase):
    def test_workflow(self):
        from studio import Studio
        from tests.test_studio_appearance import button
        import tkinter as tk
        def entries(node):
            for child in node.winfo_children():
                if isinstance(child, tk.Entry):
                    yield child
                yield from entries(child)
        with tempfile.TemporaryDirectory() as work:
            window = Studio(work)
            try:
                window.show('Network')
                list(entries(window.content))[1].insert(0, '127.0.0.1')
                button(window.content, 'Start pairing').invoke()
                host = window.companion
                self.assertTrue(host.active())
                window.show('Build')
                window.show('Network')
                button(window.content, 'Stop pairing').invoke()
                self.assertFalse(host.active())
                self.assertIsNone(window.companion)
            finally:
                window.destroy()
