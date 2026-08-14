"""State-independent checks for the physical Stage 0 foundation."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

REQUIRED_DIRECTORIES = {
    "CONFIG", "CORE", "MESSAGE_SYSTEM", "AGENT_SYSTEM", "TASK_SYSTEM",
    "MEMORY_SYSTEM", "KNOWLEDGE_SYSTEM", "DATABASE", "API",
    "WORKFLOW_ENGINE", "MODEL_SYSTEM", "SECURITY", "EVOLUTION_ENGINE",
    "LOGS", "DATA", "DOCUMENTATION", "TESTS", "TOOLS", "RUN", "RUNTIME",
}

REQUIRED_ROOT_FILES = {
    ".gitignore", "README.md", "VERSION", "main.py", "requirements.txt",
}

DOCUMENTATION_FOUNDATION_PATHS = {
    "README.md",
    "DOCUMENTATION/AI_DOCUMENTATION_SYSTEM",
    "DOCUMENTATION/AI_DOCUMENTATION_SYSTEM/.gitkeep",
    "DOCUMENTATION/PROJECT_BUILD_PLAN",
    "DOCUMENTATION/PROJECT_BUILD_PLAN/.gitkeep",
    "DOCUMENTATION/SYSTEM_SPECIFICATIONS",
    "DOCUMENTATION/SYSTEM_SPECIFICATIONS/.gitkeep",
    "DOCUMENTATION/REPORTS",
    "DOCUMENTATION/REPORTS/00_STAGE_0_FOUNDATION_REPORT.md",
}

EXPECTED_CONFIG_FILES = {
    "database_config.json",
    "model_config.json",
    "runtime_config.json",
    "system_config.json",
}

HISTORICAL_HASHES = {
    "DOCUMENTATION/REPORTS/00_STAGE_0_RETROSPECTIVE_VALIDATION_BLOCKED.md":
        "55a59731d0c772355deea346f3b191173d38019cdeefb3440fe3c57deff2e85c",
    "DOCUMENTATION/REPORTS/00_STAGE_0_RETROSPECTIVE_RESULT_PACKAGE.json":
        "d616bca4695663185cfefd217637abb314a27f38f0fec697bb2d4365bc2846ae",
    "DOCUMENTATION/PROJECT_BUILD_PLAN/STAGE_2_CONTROLLED_CONFIGURATION_CONTRACT.md":
        "c2168141f93e4231f219b0b08a1ce7851c8eaa292d7b9ac5201bcc516481a810",
    "DOCUMENTATION/REPORTS/02_STAGE_2_COMPLETION_RESULT_PACKAGE.json":
        "19e73495d9782840707c48f1f0d0f9c7b973bc623c7c3ff4c6b22026f6389d70",
    "DOCUMENTATION/REPORTS/02_STAGE_2_COMPLETION_WORKING_HANDOFF.json":
        "496b0fc81d4ce8ca847fa56fa24b99d4afea7fcce6a0509d2781ca5c9b226c7b",
}

STAGE_0_ACCEPTANCE_RESULT_HASH = (
    "4eedc360e532cacb6ce577a61e674c92ca1a1e7b207863ce4bcf8805482b2a57"
)


def sha256(path: Path) -> str:
    """Return the SHA-256 digest for an audit artifact."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ProjectFoundationTests(unittest.TestCase):
    """Verify Stage 0 without depending on transition state."""

    def test_required_directories_exist(self) -> None:
        missing = sorted(
            name for name in REQUIRED_DIRECTORIES
            if not (PROJECT_ROOT / name).is_dir()
        )
        self.assertEqual([], missing)

    def test_required_root_files_exist(self) -> None:
        for name in sorted(REQUIRED_ROOT_FILES):
            with self.subTest(path=name):
                self.assertTrue((PROJECT_ROOT / name).is_file())

    def test_repository_foundation_is_narrowly_present(self) -> None:
        result = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=PROJECT_ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("true", result.stdout.strip())

    def test_documentation_foundation_paths_exist(self) -> None:
        for relative in sorted(DOCUMENTATION_FOUNDATION_PATHS):
            with self.subTest(path=relative):
                self.assertTrue((PROJECT_ROOT / relative).exists())

    def test_exact_configuration_file_set(self) -> None:
        actual = {
            path.name for path in (PROJECT_ROOT / "CONFIG").iterdir()
            if path.is_file()
        }
        self.assertEqual(EXPECTED_CONFIG_FILES, actual)

    def test_configuration_files_are_json_objects(self) -> None:
        for filename in sorted(EXPECTED_CONFIG_FILES):
            with self.subTest(path=filename):
                value = json.loads(
                    (PROJECT_ROOT / "CONFIG" / filename).read_text(
                        encoding="utf-8"
                    )
                )
                self.assertIsInstance(value, dict)

    def test_live_model_gate_remains_disabled_and_database_is_active(self) -> None:
        database = json.loads(
            (PROJECT_ROOT / "CONFIG/database_config.json").read_text(
                encoding="utf-8"
            )
        )
        model = json.loads(
            (PROJECT_ROOT / "CONFIG/model_config.json").read_text(
                encoding="utf-8"
            )
        )
        runtime = json.loads(
            (PROJECT_ROOT / "CONFIG/runtime_config.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertIs(database["database_system_enabled"], True)
        self.assertEqual("sqlite3", database["driver"])
        self.assertIs(model["model_system_enabled"], False)
        self.assertIsNone(model["default_model"])
        self.assertEqual("bootstrap", runtime["mode"])
        self.assertIs(runtime["allow_unimplemented_services"], False)

    def test_stage_0_record_proves_core_was_absent_at_acceptance(self) -> None:
        result_path = (
            PROJECT_ROOT
            / "DOCUMENTATION/REPORTS/00_STAGE_0_ACCEPTANCE_RESULT_PACKAGE.json"
        )
        self.assertEqual(STAGE_0_ACCEPTANCE_RESULT_HASH, sha256(result_path))
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertIn(
            "VERIFY_STAGE_1_CORE_NOT_IMPLEMENTED",
            result["operations_completed"],
        )
        accepted = {
            item["path"]: item["sha256"]
            for item in result["accepted_stable_artifacts"]
        }
        self.assertEqual(
            "01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b",
            accepted["CORE/.gitkeep"],
        )

    def test_version_matches_system_configuration(self) -> None:
        version = (PROJECT_ROOT / "VERSION").read_text(
            encoding="utf-8"
        ).strip()
        system = json.loads(
            (PROJECT_ROOT / "CONFIG/system_config.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(version, system["version"])

    def test_bootstrap_status_command_is_operational(self) -> None:
        result = subprocess.run(
            [sys.executable, "main.py", "--status"],
            cwd=PROJECT_ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Project: SSI_SELF_DEVELOPMENT_ENGINE", result.stdout)
        self.assertIn("Version: 0.1.0", result.stdout)
        self.assertIn("Stage: ", result.stdout)
        self.assertIn("Status: ", result.stdout)
        self.assertIn("Next stage: ", result.stdout)

    def test_historical_audit_files_are_byte_preserved(self) -> None:
        for relative, expected_hash in HISTORICAL_HASHES.items():
            with self.subTest(path=relative):
                self.assertEqual(expected_hash, sha256(PROJECT_ROOT / relative))


if __name__ == "__main__":
    unittest.main()
