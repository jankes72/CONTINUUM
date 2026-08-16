"""Live controller gate checks for Stage 7 context preparation."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Stage7ContextTests(unittest.TestCase):
    def test_context_and_contract_remain_byte_bound(self) -> None:
        state = json.loads((PROJECT_ROOT / "RUNTIME/current_build_state.json").read_text())
        self.assertEqual("COMPLETE", state["stage_7_context_status"])
        self.assertEqual(state["stage_7_context_sha256"], hashlib.sha256((PROJECT_ROOT / state["stage_7_context_package"]).read_bytes()).hexdigest())
        self.assertEqual("APPROVED", state["stage_7_contract_status"])
        self.assertEqual(state["stage_7_contract_sha256"], hashlib.sha256((PROJECT_ROOT / state["stage_7_contract"]).read_bytes()).hexdigest())
        self.assertEqual([], state["blockers"])


if __name__ == "__main__":
    unittest.main()
