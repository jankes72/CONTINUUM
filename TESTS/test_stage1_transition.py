"""Immutable historical evidence checks for the completed Stage 1."""

from __future__ import annotations

import json
import hashlib
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULT_PATH = PROJECT_ROOT / "DOCUMENTATION/REPORTS/01_STAGE_1_COMPLETION_RESULT_PACKAGE_V2.json"
HANDOFF_PATH = PROJECT_ROOT / "DOCUMENTATION/REPORTS/01_STAGE_1_COMPLETION_WORKING_HANDOFF_V2.json"
RESULT_HASH = "98fd5cfad41199e89781742ad09bb0a3072452b2e6cbf8f508b3d486aba5c440"
HANDOFF_HASH = "61d6d96a631a7792f5f9c0f1ed50b66d04b03c89bf278407afea8fb7066bafc2"


class Stage1HistoricalTransitionTests(unittest.TestCase):
    def test_stage_1_v2_chain_is_immutable_and_complete(self) -> None:
        result = json.loads(RESULT_PATH.read_text(encoding="utf-8"))
        handoff = json.loads(HANDOFF_PATH.read_text(encoding="utf-8"))
        self.assertEqual(RESULT_HASH, hashlib.sha256(RESULT_PATH.read_bytes()).hexdigest())
        self.assertEqual(HANDOFF_HASH, hashlib.sha256(HANDOFF_PATH.read_bytes()).hexdigest())
        self.assertEqual("STAGE_1_CORE_FOUNDATION", handoff["stage"])
        self.assertEqual("COMPLETE", handoff["status"])
        self.assertEqual(RESULT_HASH, handoff["completion_result"]["sha256"])
        self.assertEqual("APPROVED", handoff["completion_result"]["validation"])
        self.assertEqual("STAGE_1_CORE_FOUNDATION", result["stage"])

    def test_historical_stage_2_gate_was_non_authorizing(self) -> None:
        handoff = json.loads(HANDOFF_PATH.read_text(encoding="utf-8"))
        self.assertEqual("STAGE_2_CONFIGURATION_SYSTEM", handoff["next_stage"])
        self.assertIsNone(handoff["next_substage"])
        self.assertEqual("UNKNOWN", handoff["next_substage_status"])
        self.assertIs(handoff["next_stage_implementation_authorized"], False)
        self.assertEqual("PREPARE_STAGE_2_CONTEXT_PACKAGE", handoff["next_allowed_step"])


if __name__ == "__main__":
    unittest.main()
