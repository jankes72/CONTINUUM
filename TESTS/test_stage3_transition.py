"""Historical evidence checks for the completed Stage 3 transition."""

from __future__ import annotations

import hashlib
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Stage3HistoricalTransitionTests(unittest.TestCase):
    def test_stage_3_completion_chain_is_immutable_evidence(self) -> None:
        expected_hashes = {
            "DOCUMENTATION/REPORTS/03_STAGE_3_COMPLETION_RESULT_PACKAGE.json": (
                "24991f5fc7d6daa48bc5415fd5d9846f33e0b8596d840891f553e6e08709803b"
            ),
            "DOCUMENTATION/REPORTS/03_STAGE_3_COMPLETION_WORKING_HANDOFF.json": (
                "05408dd43e9db9d0af58cd6381c71f502d52c271088044d957cd25b1a6ac7d07"
            ),
            "DOCUMENTATION/REPORTS/03_STAGE_3_FINALIZATION_VALIDATION_RECEIPT.json": (
                "f10fa36188af9ea7241dff6b226249d740338abd7e6caad55d72650cb590381c"
            ),
        }
        for relative_path, expected_hash in expected_hashes.items():
            self.assertEqual(
                expected_hash,
                hashlib.sha256((PROJECT_ROOT / relative_path).read_bytes()).hexdigest(),
            )


if __name__ == "__main__":
    unittest.main()
