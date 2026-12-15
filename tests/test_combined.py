import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

import combined_demo


class CombinedDemoTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.http = combined_demo.make_server(Path(self.temp.name) / 'test.sqlite3', 0)
        self.thread = Thread(target=self.http.serve_forever, kwargs={'poll_interval': .01})
        self.thread.start()
        self.addCleanup(self.stop)
        self.url = f'http://127.0.0.1:{self.http.server_port}'

    def stop(self):
        self.http.shutdown()
        self.thread.join()
        self.http.server_close()

    def get(self, path, data=None):
        with urlopen(self.url + path, data, timeout=4) as response:
            return response.read().decode(), response.geturl()

    def post(self, case, action, **extra):
        page, _ = self.get('/tracker?id=' + case)
        nonce = re.search(r'name="nonce" value="([^"]+)"', page)[1]
        return self.get('/tracker', urlencode(dict(id=case, action=action, nonce=nonce, **extra)).encode())

    def test_hub_and_navigation(self):
        page, _ = self.get('/')
        self.assertIn('/tracker?id=INC-004', page)
        self.assertIn('/investigation?id=INC-012', page)
        self.assertNotIn("Open the live Bedrock tracker", page)
        tracker, _ = self.get('/tracker')
        self.assertIn('href="/"', tracker)
        self.assertIn('action="/tracker"', tracker)

    def test_known_collision_remains_separate(self):
        tracker, _ = self.get('/tracker?id=INC-006')
        trace, _ = self.get('/investigation?id=INC-006&mode=multi&run=1')
        self.assertIn('Sign-in availability drops across regions', tracker)
        self.assertIn('No source evidence attached.', tracker)
        self.assertIn('payment provider rate limiting', trace)

    def test_three_modes_and_trace(self):
        for mode in ('multi','single','keyword'):
            result, _ = self.get(f'/investigation?id=INC-012&mode={mode}&run=1')
            self.assertIn('queue backlog caused stale responses', result)
            self.assertEqual('runbook-agent' in result, mode == 'multi')
            self.assertEqual('INC-012-RUNBOOK' in result, mode != 'keyword')

    def test_tracker_update_refusal_and_offline_evidence(self):
        page, url = self.post('INC-004', 'update', owner='Demo owner', status='Investigating', note='Verified signal')
        self.assertTrue(url.endswith('/tracker?id=INC-004'))
        self.assertIn('Verified signal', page)
        result, _ = self.post('INC-004', 'review')
        self.assertIn('Likely memory-limit regression', result)
        result, _ = self.post('INC-004', 'refuse')
        self.assertIn('Refused', result)

    def test_no_remote_model_even_if_env_is_configured(self):
        with patch.dict(os.environ, {'BEDROCK_DEMO_URL': 'setting', 'BEDROCK_DEMO_SECRET': 'setting'}):
            page, _ = self.get('/tracker')
            self.assertNotIn('Ask AI to investigate', page)
            with self.assertRaises(HTTPError) as ctx:
                self.post('INC-004', 'bedrock')
            ctx.exception.close()
            self.assertEqual(ctx.exception.code, 400)
