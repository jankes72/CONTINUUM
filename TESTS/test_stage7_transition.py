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
        self.assertEqual(("STAGE_7_TASK_SYSTEM", "STAGE_7_LOCAL_TASK_FOUNDATION", "COMPLETE", "COMPLETE"), (state["stage"], state["substage"], state["status"], state["substage_status"]))
        self.assertEqual(state["validated_result_package_sha256"], hashlib.sha256((PROJECT_ROOT / state["validated_result_package"]).read_bytes()).hexdigest())
        self.assertEqual(state["last_validated_handoff_sha256"], hashlib.sha256((PROJECT_ROOT / state["last_validated_handoff"]).read_bytes()).hexdigest())
        self.assertEqual("STAGE_8_AGENT_SYSTEM", state["next_stage"])
        self.assertIs(state["next_stage_implementation_authorized"], False)
        self.assertEqual("PREPARE_STAGE_8_CONTEXT_PACKAGE", state["next_allowed_step"])
        self.assertEqual(["STAGE_8_NEXT_SUBSTAGE_IDENTIFIER"], state["unknowns"])


if __name__ == "__main__":
    unittest.main()
