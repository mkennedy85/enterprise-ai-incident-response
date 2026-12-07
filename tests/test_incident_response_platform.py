import json
import unittest
from pathlib import Path

from incident_response_platform.evidence import LocalEvidence
from incident_response_platform.orchestrator import InvestigationOrchestrator


class SemesterProjectTests(unittest.TestCase):
    def setUp(self):
        self.evidence = LocalEvidence()
        self.orchestrator = InvestigationOrchestrator(self.evidence)

    def test_incident_corpus_has_twelve_complete_incidents(self):
        incidents = self.evidence.incidents()
        self.assertEqual(len(incidents), 12)
        for incident in incidents:
            records = self.evidence.fetch(incident["id"])
            self.assertEqual({r["kind"] for r in records}, {"metric", "trace", "change", "runbook"})

    def test_all_modes_return_a_supported_result(self):
        for mode in ("keyword", "single", "multi"):
            result = self.orchestrator.investigate("INC-004", mode)
            self.assertEqual(result["status"], "supported")
            self.assertTrue(result["cause"])
            self.assertGreaterEqual(len(result["evidence"]), 1)

    def test_multi_agent_uses_specialized_agents_and_citations(self):
        result = self.orchestrator.investigate("INC-004", "multi")
        self.assertEqual(result["agent_trace"], ["telemetry-agent", "change-agent", "runbook-agent"])
        self.assertTrue(result["verification"]["supported"])
        self.assertGreaterEqual(len(result["verification"]["citation_ids"]), 2)

    def test_unknown_incident_does_not_run_investigation(self):
        result = self.orchestrator.investigate("INC-999", "multi")
        self.assertEqual(result["status"], "unknown")
        self.assertNotIn("cause", result)

    def test_local_evidence_has_no_write_operations(self):
        self.assertFalse(any(name.startswith(("write", "delete", "restart", "rollback")) for name in dir(self.evidence)))


if __name__ == "__main__":
    unittest.main()
