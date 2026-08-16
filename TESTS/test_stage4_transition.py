"""Historical integrity checks for the completed Stage 4 transition."""

from __future__ import annotations

import hashlib
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Stage4HistoricalTransitionTests(unittest.TestCase):
    def test_stage_4_completion_artifacts_are_immutable(self) -> None:
        expected = {
            "DOCUMENTATION/REPORTS/04_STAGE_4_IN_PROCESS_MESSAGE_BUS_RESULT_PACKAGE.json": "abb98027ef8a516841df6ede26f6b4cfba22052c1ccc3edbed38be6e84f3357b",
            "DOCUMENTATION/REPORTS/04_STAGE_4_MESSAGE_SYSTEM_COMPLETION_WORKING_HANDOFF.json": "3385b85022a35bdabfae4b73f5881e717817147b4a018ea871727a7a5ed48c26",
        }
        for path, digest in expected.items():
            self.assertEqual(digest, hashlib.sha256((PROJECT_ROOT / path).read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
