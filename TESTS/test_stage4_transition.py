"""Controller authorization checks for the Stage 4 Message System substage."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Stage4ControllerTransitionTests(unittest.TestCase):
    def test_stage_4_contract_and_implementation_gate_are_exact(self) -> None:
        state = json.loads((PROJECT_ROOT / "RUNTIME/current_build_state.json").read_text(encoding="utf-8"))
        self.assertEqual("STAGE_4_MESSAGE_SYSTEM", state["stage"])
        self.assertEqual("STAGE_4_IN_PROCESS_MESSAGE_BUS", state["substage"])
        self.assertEqual("CONTROLLER_DEFINED", state["substage_origin"])
        self.assertEqual("COMPLETE", state["status"])
        self.assertEqual("COMPLETE", state["substage_status"])
        self.assertEqual("PREPARE_STAGE_5_CONTEXT_PACKAGE", state["next_allowed_step"])
        self.assertEqual("STAGE_5_API_LAYER", state["next_stage"])
        self.assertEqual("CONTROLLER_IDENTIFIER_FOR_BINDING_ETAP_5_API_LAYER", state["next_stage_origin"])
        self.assertIsNone(state["next_substage"])
        self.assertEqual("UNKNOWN", state["next_substage_status"])
        self.assertIs(state["next_stage_implementation_authorized"], False)
        self.assertEqual("1.1.0", state["active_contract_version"])
        self.assertEqual(state["active_contract"], state["stage_4_contract"])
        self.assertEqual("APPROVED", state["stage_4_contract_status"])
        self.assertEqual(
            "b453cb1ea0e619dbfa0bff740cd6291d12214f288de48d8ff0729a0323f31cc3",
            state["stage_4_contract_sha256"],
        )
        self.assertEqual(
            state["stage_4_contract_sha256"],
            hashlib.sha256((PROJECT_ROOT / state["stage_4_contract"]).read_bytes()).hexdigest(),
        )
        self.assertEqual("DOCUMENTATION/REPORTS/04_STAGE_4_IN_PROCESS_MESSAGE_BUS_RESULT_PACKAGE.json", state["validated_result_package"])
        self.assertEqual("abb98027ef8a516841df6ede26f6b4cfba22052c1ccc3edbed38be6e84f3357b", state["validated_result_package_sha256"])
        self.assertEqual("DOCUMENTATION/REPORTS/04_STAGE_4_MESSAGE_SYSTEM_COMPLETION_WORKING_HANDOFF.json", state["last_validated_handoff"])
        self.assertEqual("3385b85022a35bdabfae4b73f5881e717817147b4a018ea871727a7a5ed48c26", state["last_validated_handoff_sha256"])
        self.assertEqual([], state["blockers"])
        self.assertEqual(["STAGE_5_NEXT_SUBSTAGE_IDENTIFIER"], state["unknowns"])


if __name__ == "__main__":
    unittest.main()
