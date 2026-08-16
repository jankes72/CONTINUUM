"""Live controller transition checks for the completed Stage 6 foundation."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Stage6TransitionTests(unittest.TestCase):
    def test_stage_6_completion_and_stage_7_gate_are_exact(self) -> None:
        state = json.loads((PROJECT_ROOT / "RUNTIME/current_build_state.json").read_text())
        self.assertEqual("STAGE_6_MEMORY_SYSTEM", state["stage"])
        self.assertEqual("STAGE_6_VOLATILE_MEMORY_FOUNDATION", state["substage"])
        self.assertEqual("COMPLETE", state["status"])
        self.assertEqual("COMPLETE", state["substage_status"])
        self.assertEqual("DOCUMENTATION/REPORTS/06_STAGE_6_VOLATILE_MEMORY_FOUNDATION_RESULT_PACKAGE.json", state["validated_result_package"])
        self.assertEqual("6274f51d8c126f6c9fc50b80cbac8191a24e4907320e057acb4feb5acf13d44f", state["validated_result_package_sha256"])
        self.assertEqual("DOCUMENTATION/REPORTS/06_STAGE_6_VOLATILE_MEMORY_FOUNDATION_WORKING_HANDOFF.json", state["last_validated_handoff"])
        self.assertEqual("a60c7a716e7b11b12a793197cd4c01c9616d149404a9ab61477237b2176a6e46", state["last_validated_handoff_sha256"])
        self.assertEqual(state["validated_result_package_sha256"], hashlib.sha256((PROJECT_ROOT / state["validated_result_package"]).read_bytes()).hexdigest())
        self.assertEqual(state["last_validated_handoff_sha256"], hashlib.sha256((PROJECT_ROOT / state["last_validated_handoff"]).read_bytes()).hexdigest())
        self.assertEqual("STAGE_7_TASK_SYSTEM", state["next_stage"])
        self.assertEqual("CONTROLLER_IDENTIFIER_FOR_BINDING_ETAP_7_TASK_SYSTEM", state["next_stage_origin"])
        self.assertIsNone(state["next_substage"])
        self.assertEqual("UNKNOWN", state["next_substage_status"])
        self.assertIs(state["next_stage_implementation_authorized"], False)
        self.assertEqual("PREPARE_STAGE_7_CONTEXT_PACKAGE", state["next_allowed_step"])
        self.assertEqual([], state["blockers"])
        self.assertEqual(["STAGE_7_NEXT_SUBSTAGE_IDENTIFIER"], state["unknowns"])


if __name__ == "__main__":
    unittest.main()
