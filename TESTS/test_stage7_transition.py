"""Live controller gate checks for completed Stage 7."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Stage7TransitionTests(unittest.TestCase):
    def test_stage_7_completion_and_stage_8_gate(self) -> None:
        state = json.loads((PROJECT_ROOT / "RUNTIME/current_build_state.json").read_text())
        result = PROJECT_ROOT / "DOCUMENTATION/REPORTS/07_STAGE_7_LOCAL_TASK_FOUNDATION_RESULT_PACKAGE.json"
        handoff = PROJECT_ROOT / "DOCUMENTATION/REPORTS/07_STAGE_7_LOCAL_TASK_FOUNDATION_WORKING_HANDOFF.json"
        self.assertEqual("d95302c2616a303186e2565350092f81f6c5bbbde789a59400828ca55c9a0a2b", hashlib.sha256(result.read_bytes()).hexdigest())
        self.assertEqual("16347d4af8546eec8159601fd9947c645062e546bbd6bc03676dab032a150828", hashlib.sha256(handoff.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
