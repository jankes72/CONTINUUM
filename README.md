# SSI_SELF_DEVELOPMENT_ENGINE

CONTINUUM is an autonomous AI-assisted software development environment. This
repository is the implementation workspace; its authoritative specification is
maintained in the SSI V5 MASTER documentation repository.

Docelowo CONTINUUM będzie hybrydowym systemem AI do tworzenia kompletnych
projektów. Małe modele lokalne mają działać jak „mrówki”: czytać dokumentację,
analizować pliki i wykonywać zadania pomocnicze. Główne projektowanie,
programowanie i generowanie kodu mają realizować duże modele dostępne online,
tak aby ograniczyć lub wyeliminować koszty API.

## Current build state

- Version: `0.1.0`
- Stage: `STAGE_7_TASK_SYSTEM`
- Substage: `STAGE_7_LOCAL_TASK_FOUNDATION` (controller-defined)
- Status: `COMPLETE`
- Substage status: `COMPLETE`
- Next stage: `STAGE_8_AGENT_SYSTEM`
- Next substage: `UNKNOWN`
- Next allowed step: prepare the Stage 8 Agent System Context Package
- Stage 8 implementation authorized: no

Stage 0 is complete. The reviewed
[Minimal Core Contract](DOCUMENTATION/PROJECT_BUILD_PLAN/STAGE_1_MINIMAL_CORE_CONTRACT.md)
has been implemented, repaired and independently validated. Stage 1 is complete.
The [Stage 2 Context Package](DOCUMENTATION/PROJECT_BUILD_PLAN/STAGE_2_CONFIGURATION_CONTEXT_PACKAGE.md)
is complete. The reviewed
[Stage 2 Controlled Configuration Contract](DOCUMENTATION/PROJECT_BUILD_PLAN/STAGE_2_CONTROLLED_CONFIGURATION_CONTRACT.md)
v1.3 has been implemented and independently validated. It adds one read-only
loader under `CORE/`; `CONFIG/` remains data-only and future systems remain
disabled. The controlled-configuration substage and its completion chain are
validated. Stage 2 is complete. The Stage 3 Context Package was prepared and
completed. It and the reviewed
[Database Foundation Contract](DOCUMENTATION/PROJECT_BUILD_PLAN/STAGE_3_DATABASE_FOUNDATION_CONTRACT.md)
v1.4 have produced a validated SQLite persistence foundation, controlled
configuration/storage migration and persistent close/reopen proof. Stage 3 is
complete. The Stage 4 Message System Context Package and reviewed
[Message System Contract](DOCUMENTATION/PROJECT_BUILD_PLAN/STAGE_4_MESSAGE_SYSTEM_CONTRACT.md)
v1.1 have been implemented and validated. Stage 4 is complete: modules can
communicate synchronously within one process using request/response and events.
Stage 5 API test-completion repair is complete and its V2 validation chain is
active. Earlier Stage 5 result and handoff records remain audit history. The
Stage 6 Memory System Context Package and reviewed contract have produced a
validated volatile local-memory foundation: normalized immutable records,
safe bounded retrieval and deterministic consolidation. Stage 6 is complete.
The Stage 7 Task System is complete: it provides a bounded local task queue,
deterministic priority scheduling and allowlisted in-process execution without
shell commands or agents. Only preparation of the Stage 8 Agent System Context
Package is authorized.

## Requirements

- Python 3.11 or newer

No third-party runtime dependency is required at Stage 0.

## Verify the foundation

```bash
python3 main.py --status
python3 -m unittest discover -s TESTS -p 'test_*.py' -v
```

Quick local API check:

```bash
python3 -m unittest TESTS.test_api_core TESTS.test_api_router TESTS.test_api_interfaces TESTS.test_api_integration -v
```

## Project layout

The uppercase top-level directories are architectural boundaries defined by the
specification. Python files inside them use `snake_case.py` naming.

- `CONFIG/` — controlled system, model, database, and runtime settings
- `CORE/` — lifecycle and runtime foundation (Stage 1)
- `MESSAGE_SYSTEM/`, `API/` — future communication contracts
- `DATABASE/`, `MEMORY_SYSTEM/`, `KNOWLEDGE_SYSTEM/` — persistence and knowledge
- `TASK_SYSTEM/`, `AGENT_SYSTEM/`, `WORKFLOW_ENGINE/` — autonomous work execution
- `MODEL_SYSTEM/`, `SECURITY/`, `EVOLUTION_ENGINE/` — model, safety, and evolution
- `DATA/`, `LOGS/`, `RUNTIME/` — mutable operational state
- `DOCUMENTATION/` — implementation documentation and build reports
- `TESTS/` — automated validation
- `TOOLS/`, `RUN/` — development and operational entry points

Acceptance evidence:

- [Stage 0 Acceptance Result Package](DOCUMENTATION/REPORTS/00_STAGE_0_ACCEPTANCE_RESULT_PACKAGE.json)
- [Stage 0 Working Handoff](DOCUMENTATION/REPORTS/00_STAGE_0_WORKING_HANDOFF.json)
- [Stage 0 Transition Validation Receipt](DOCUMENTATION/REPORTS/00_STAGE_0_TRANSITION_VALIDATION_RECEIPT.json)

The earlier [blocked validation record](DOCUMENTATION/REPORTS/00_STAGE_0_RETROSPECTIVE_VALIDATION_BLOCKED.md)
and its [Result Package](DOCUMENTATION/REPORTS/00_STAGE_0_RETROSPECTIVE_RESULT_PACKAGE.json)
remain unchanged audit history. Their blocking conclusion is superseded only by
the new acceptance record.
