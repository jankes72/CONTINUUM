"""Immutable historical evidence checks for the completed Stage 0 transition."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULT_PATH = (
    PROJECT_ROOT
    / "DOCUMENTATION/REPORTS/00_STAGE_0_ACCEPTANCE_RESULT_PACKAGE.json"
)
HANDOFF_PATH = (
    PROJECT_ROOT / "DOCUMENTATION/REPORTS/00_STAGE_0_WORKING_HANDOFF.json"
)
RESULT_HASH = "4eedc360e532cacb6ce577a61e674c92ca1a1e7b207863ce4bcf8805482b2a57"
HANDOFF_HASH = "fecc135b9815541472e283620adec47c14b8730f2147cce22a4532c9e8c5ca1e"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Stage0HistoricalTransitionTests(unittest.TestCase):
    """Protect Stage 0 truth without constraining live future stages."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.result = load(RESULT_PATH)
        cls.handoff = load(HANDOFF_PATH)

    def test_immutable_artifact_hashes(self) -> None:
        self.assertEqual(RESULT_HASH, sha256(RESULT_PATH))
        self.assertEqual(HANDOFF_HASH, sha256(HANDOFF_PATH))

    def test_stage_0_identity_and_acceptance(self) -> None:
        self.assertEqual("STAGE_0_PROJECT_FOUNDATION", self.result["stage"])
        self.assertEqual("PASS", self.result["acceptance_decision"])
        self.assertEqual("STAGE_0_PROJECT_FOUNDATION", self.handoff["stage"])
        self.assertEqual("COMPLETE", self.handoff["status"])

    def test_handoff_binds_result_package(self) -> None:
        reference = self.handoff["result_package"]
        self.assertEqual(RESULT_HASH, reference["sha256"])
        self.assertEqual("PASS", reference["validation"])

    def test_historical_next_step_was_non_authorizing(self) -> None:
        for artifact in (self.result, self.handoff):
            self.assertEqual("STAGE_1_CORE_FOUNDATION", artifact["next_stage"])
            self.assertIsNone(artifact["next_substage"])
            self.assertEqual("UNKNOWN", artifact["next_substage_status"])
            self.assertIs(artifact["next_stage_implementation_authorized"], False)
            self.assertEqual(
                "PREPARE_STAGE_1_CONTEXT_PACKAGE",
                artifact["next_allowed_step"],
            )

    def test_core_absence_and_restriction_are_historical_facts(self) -> None:
        self.assertIn(
            "VERIFY_STAGE_1_CORE_NOT_IMPLEMENTED",
            self.result["operations_completed"],
        )
        self.assertIn(
            "Do not implement CORE under this transition.",
            self.handoff["restrictions"],
        )


if __name__ == "__main__":
    unittest.main()
