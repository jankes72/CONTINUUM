"""Controller authorization checks for Stage 5 Local API Foundation."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Stage5TransitionTests(unittest.TestCase):
    def test_stage_5_implementation_authorization_is_exact(self) -> None:
        state = json.loads((PROJECT_ROOT / "RUNTIME/current_build_state.json").read_text())
        self.assertEqual("STAGE_5_API_LAYER", state["stage"])
        self.assertEqual("STAGE_5_LOCAL_API_FOUNDATION", state["substage"])
        self.assertEqual("COMPLETE", state["substage_status"])
        self.assertEqual("COMPLETE", state["status"])
        self.assertEqual("DESIGN_STAGE_6_MEMORY_SYSTEM_CONTRACT", state["next_allowed_step"])
        self.assertEqual("STAGE_6_MEMORY_SYSTEM", state["next_stage"])
        self.assertEqual("CONTROLLER_IDENTIFIER_FOR_BINDING_ETAP_6_MEMORY_SYSTEM", state["next_stage_origin"])
        self.assertIs(state["next_stage_implementation_authorized"], False)
        self.assertEqual("1.0.0", state["active_contract_version"])
        self.assertEqual("APPROVED", state["stage_5_contract_status"])
        self.assertEqual(state["stage_5_contract_sha256"], hashlib.sha256((PROJECT_ROOT / state["stage_5_contract"]).read_bytes()).hexdigest())
        self.assertEqual([], state["blockers"])
        self.assertEqual("406c8259f14d2f4bd218ae7bd8ccbb3d8263bd00c65453f41c26509509f970a9", state["validated_result_package_sha256"])
        self.assertEqual("4b73561564b0a064d58d7367137223884b055fda0fda68fffbad7dbd43790e98", state["last_validated_handoff_sha256"])


if __name__ == "__main__": unittest.main()
