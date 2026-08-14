"""Immutable historical evidence checks for completed Stage 2."""

from __future__ import annotations

import json
import hashlib
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULT_PATH = PROJECT_ROOT / "DOCUMENTATION/REPORTS/02_STAGE_2_COMPLETION_RESULT_PACKAGE.json"
HANDOFF_PATH = PROJECT_ROOT / "DOCUMENTATION/REPORTS/02_STAGE_2_COMPLETION_WORKING_HANDOFF.json"
RESULT_HASH = "19e73495d9782840707c48f1f0d0f9c7b973bc623c7c3ff4c6b22026f6389d70"
HANDOFF_HASH = "496b0fc81d4ce8ca847fa56fa24b99d4afea7fcce6a0509d2781ca5c9b226c7b"


class Stage2ControllerTransitionTests(unittest.TestCase):
    def test_stage_2_completion_chain_is_immutable(self) -> None:
        result = json.loads(RESULT_PATH.read_text(encoding="utf-8"))
        handoff = json.loads(HANDOFF_PATH.read_text(encoding="utf-8"))
        self.assertEqual(RESULT_HASH, hashlib.sha256(RESULT_PATH.read_bytes()).hexdigest())
        self.assertEqual(HANDOFF_HASH, hashlib.sha256(HANDOFF_PATH.read_bytes()).hexdigest())
        self.assertEqual("STAGE_2_CONFIGURATION_SYSTEM", result["stage"])
        self.assertEqual("COMPLETE", result["stage_status"])
        self.assertEqual(RESULT_HASH, handoff["completion_result_package"]["sha256"])
        self.assertEqual("PASS", handoff["completion_result_package"]["validation"])

    def test_historical_stage_3_gate_was_non_authorizing(self) -> None:
        handoff = json.loads(HANDOFF_PATH.read_text(encoding="utf-8"))
        transition = handoff["transition"]
        self.assertEqual("STAGE_3_DATABASE_SYSTEM", transition["next_stage"])
        self.assertIsNone(transition["next_substage"])
        self.assertEqual("UNKNOWN", transition["next_substage_status"])
        self.assertIs(transition["next_stage_implementation_authorized"], False)
        self.assertEqual("PREPARE_STAGE_3_CONTEXT_PACKAGE", transition["next_allowed_step"])


if __name__ == "__main__":
    unittest.main()
