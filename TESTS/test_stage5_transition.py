"""Historical integrity checks for the completed Stage 5 repair chain."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Stage5TransitionTests(unittest.TestCase):
    def test_stage_5_repair_chain_remains_byte_bound(self) -> None:
        state = json.loads((PROJECT_ROOT / "RUNTIME/current_build_state.json").read_text())
        result = PROJECT_ROOT / "DOCUMENTATION/REPORTS/05_STAGE_5_LOCAL_API_FOUNDATION_V2_RESULT_PACKAGE.json"
        handoff = PROJECT_ROOT / "DOCUMENTATION/REPORTS/05_STAGE_5_LOCAL_API_FOUNDATION_V2_WORKING_HANDOFF.json"
        self.assertEqual("APPROVED", state["stage_5_contract_status"])
        self.assertEqual(state["stage_5_contract_sha256"], hashlib.sha256((PROJECT_ROOT / state["stage_5_contract"]).read_bytes()).hexdigest())
        self.assertEqual([], state["blockers"])
        self.assertEqual("406c8259f14d2f4bd218ae7bd8ccbb3d8263bd00c65453f41c26509509f970a9", hashlib.sha256(result.read_bytes()).hexdigest())
        self.assertEqual("4b73561564b0a064d58d7367137223884b055fda0fda68fffbad7dbd43790e98", hashlib.sha256(handoff.read_bytes()).hexdigest())


if __name__ == "__main__": unittest.main()
