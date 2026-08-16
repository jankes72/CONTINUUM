"""Historical integrity checks for the completed Stage 6 foundation."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Stage6TransitionTests(unittest.TestCase):
    def test_stage_6_result_and_handoff_remain_byte_bound(self) -> None:
        state = json.loads((PROJECT_ROOT / "RUNTIME/current_build_state.json").read_text())
        result = PROJECT_ROOT / "DOCUMENTATION/REPORTS/06_STAGE_6_VOLATILE_MEMORY_FOUNDATION_RESULT_PACKAGE.json"
        handoff = PROJECT_ROOT / "DOCUMENTATION/REPORTS/06_STAGE_6_VOLATILE_MEMORY_FOUNDATION_WORKING_HANDOFF.json"
        self.assertEqual("6274f51d8c126f6c9fc50b80cbac8191a24e4907320e057acb4feb5acf13d44f", hashlib.sha256(result.read_bytes()).hexdigest())
        self.assertEqual("a60c7a716e7b11b12a793197cd4c01c9616d149404a9ab61477237b2176a6e46", hashlib.sha256(handoff.read_bytes()).hexdigest())
        self.assertEqual([], state["blockers"])


if __name__ == "__main__":
    unittest.main()
