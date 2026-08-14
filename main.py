"""SSI_SELF_DEVELOPMENT_ENGINE bootstrap entry point.

Purpose: expose a safe status command until the Core runtime is implemented.
Version: 0.1.0
Dependencies: Python standard library only.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent
BUILD_STATE_PATH = PROJECT_ROOT / "RUNTIME" / "current_build_state.json"


def load_build_state(path: Path = BUILD_STATE_PATH) -> dict[str, Any]:
    """Load and minimally validate the persisted project build state."""
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise RuntimeError(f"Build state file is missing: {path}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Build state is invalid JSON: {path}") from error

    required_fields = {"project", "version", "stage", "status", "next_stage"}
    missing_fields = required_fields.difference(state)
    if missing_fields:
        missing = ", ".join(sorted(missing_fields))
        raise RuntimeError(f"Build state is missing fields: {missing}")
    return state


def format_status(state: dict[str, Any]) -> str:
    """Create a stable human-readable representation of the build state."""
    return "\n".join(
        (
            f"Project: {state['project']}",
            f"Version: {state['version']}",
            f"Stage: {state['stage']}",
            f"Status: {state['status']}",
            f"Next stage: {state['next_stage']}",
        )
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the Stage 0 command-line interface."""
    parser = argparse.ArgumentParser(description="CONTINUUM bootstrap interface")
    parser.add_argument(
        "--status",
        action="store_true",
        help="show the current controlled build state",
    )
    return parser


def main() -> int:
    """Run the bootstrap interface without starting unimplemented services."""
    parser = build_parser()
    arguments = parser.parse_args()
    if not arguments.status:
        parser.print_help()
        return 0

    try:
        print(format_status(load_build_state()))
    except RuntimeError as error:
        parser.exit(status=1, message=f"error: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
