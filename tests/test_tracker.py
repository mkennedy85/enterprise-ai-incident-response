from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

import incident_tracker


class TrackerTests(unittest.TestCase):
    def setUp(self):
        self.root = TemporaryDirectory()
        self.addCleanup(self.root.cleanup)
        self.db = Path(self.root.name) / "tracker.sqlite3"
        self.start()

    def start(self):
        self.server = incident_tracker.make_server(self.db, 0)
        self.port = self.server.server_port
        self.url = f"http://127.0.0.1:{self.port}/"
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop)

    def stop(self):
        if self.thread.is_alive():
            self.server.shutdown()
            self.thread.join()
            self.server.server_close()

    def get(self, path=""):
        with urlopen(self.url + path, timeout=3) as response:
            return response.read().decode()

    def post(self, action, active="INC-004", *, nonce=None, **fields):
        if nonce is None:
            nonce = re.search(r'name="nonce" value="([^"]+)"', self.get())[1]
        data = urlencode(dict(id=active, nonce=nonce, action=action, **fields)).encode()
        with urlopen(self.url, data, timeout=3) as response:
            return response.read().decode()

    def test_live_lifecycle_and_restart(self):
        self.assertIn("Inventory error rate spiking", self.get())
        updated = self.post("update", owner="Michael", status="Investigating",
                            note="Picked up after the inventory alert.")
        self.assertIn("Status: Open → Investigating", updated)
        self.assertIn("Owner: Unassigned → Michael", updated)
        result = self.post("review")
        self.assertIn("Likely memory-limit regression", result)
        self.assertIn("512 to 64 MiB", result)
        self.assertIn("INC-004-CHANGE", result)
        updated = self.post("update", owner="Michael", status="Resolved",
                            note="Synthetic recovery confirmed by on-call.")
        self.assertIn("Status: Investigating → Resolved", updated)
        self.stop()
        self.start()
        reloaded = self.get("?id=INC-004")
        self.assertIn("SEV-2 · Resolved", reloaded)
        self.assertIn("Synthetic recovery confirmed by on-call.", reloaded)
        self.assertIn("Offline evidence review: Likely memory-limit regression.", reloaded)

    def test_create_and_show_no_attached_evidence(self):
        new = self.post("create", title="Fixture <script>alert(1)</script>",
                        service="order-api", severity="SEV-3")
        self.assertIn("INC-005", new)
        self.assertIn("&lt;script&gt;", new)
        self.assertNotIn("<script>alert(1)", new)
        self.assertIn("Evidence unavailable", self.post("review", "INC-005"))

    def test_safety_checks_use_real_engine_without_hosted_model(self):
        with patch.object(incident_tracker.engine, "complete", side_effect=AssertionError("model called")) as model:
            self.assertIn("Refused", self.post("refuse"))
            self.assertIn("Unknown", self.post("unknown"))
            self.assertEqual("offline", incident_tracker.guard("Investigate INC-004")["status"])
        model.assert_not_called()

    def test_bedrock_is_optional_and_never_controls_incident_state(self):
        self.assertNotIn("Ask AI to investigate", self.get())
        with patch.object(incident_tracker.ai, "enabled", return_value=True), patch.object(
            incident_tracker.ai, "investigate", return_value={"status": "ok", "text": "Test result"}
        ) as call:
            self.assertIn("Ask AI to investigate", self.get())
            result = self.post("bedrock")
            self.assertIn("AI analysis · Amazon Nova Micro", result)
            self.assertIn("SEV-2 · Open", result)
            call.assert_called_once_with("INC-004")
            self.post("create", title="New alerts", service="identity-service", severity="SEV-1")
            self.assertIn("No AI call: insufficient evidence", self.post("bedrock", "INC-005"))
            call.assert_called_once()
            import sqlite3
            with sqlite3.connect(self.db) as db:
                db.executemany("INSERT INTO demo_model_calls(stamp) VALUES(?)", [("test",)] * 23)
            self.assertIn("Demo AI limit reached", self.post("bedrock"))
            call.assert_called_once()

    def test_rejects_mutation_without_page_token(self):
        with self.assertRaises(HTTPError) as error:
            self.post("update", nonce="invalid", owner="Michael", status="Resolved")
        self.assertEqual(403, error.exception.code)
        self.assertIn("SEV-2 · Open", self.get())


if __name__ == "__main__":
    unittest.main()
