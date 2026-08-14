# 00B Minimal Context Package — Stage 3 Database Foundation

```text
prepared_by: ANT_GENERAL
operation: READ_ONLY_DISCOVERY
binding_source: DOCUMENTATION_PROJECT_STRUCTURE/07_BUILD_ORDER_PLAN.md ETAP 3 — DATABASE FOUNDATION
legacy_14b_resolution: CONTINUUM_PROGRAMMING_TEAM_VIA_00A_00B
implementation_authorized: false
```

## Project position

- Current validated stage: `STAGE_2_CONFIGURATION_SYSTEM`
- Status: `COMPLETE`
- Validated handoff: `02_STAGE_2_COMPLETION_WORKING_HANDOFF.json`
- Next stage: `STAGE_3_DATABASE_SYSTEM`
- Source stage represented: binding `ETAP 3 — DATABASE FOUNDATION`
- Next substage: `UNKNOWN`
- Next allowed step: `PREPARE_STAGE_3_CONTEXT_PACKAGE`
- Stage 3 implementation authorized: `false`
- Context discovery result: `COMPLETE`
- Files modified: none

The controller identifier `STAGE_3_DATABASE_SYSTEM` maps to the binding Database Foundation stage but does not create a source-document substage.

## Documentation and code examined

Execution/navigation:

- `AI_READING_ORDER.md`
- master `README.md`
- `SYSTEM_DOCUMENTATION_MAP.md`
- `00A_PROGRAMMING_TEAM_EXECUTION_RUNTIME.md`
- `00B_PROGRAMMING_TEAM_PROMPT_SYSTEM.md`

Current baseline:

- `RUNTIME/current_build_state.json`
- Stage 2 completion handoff and result references
- Stage 2 context package
- `STAGE_2_CONTROLLED_CONFIGURATION_CONTRACT.md`
- `CORE/configuration_loader.py`
- current `CONFIG/*.json`
- current `CORE/*`
- `main.py`
- `requirements.txt`
- existing tests
- current `DATABASE/` and `DATA/`

Binding/project structure:

- `DOCUMENTATION_PROJECT_STRUCTURE/07_BUILD_ORDER_PLAN.md`
- `05_MODULE_LOCATION_MAP.md`
- `06_MODULE_DEPENDENCY_MAP.md`
- relevant naming and structure rules

Database and data architecture:

- Database documentation index
- Database architecture overview
- Data model specification
- Memory database design
- Agent data model
- Task data model
- Knowledge database design
- Project data model
- Communication data model
- Database security rules
- Database backup and recovery
- Data Access Code Structure
- Database Environment Setup
- Database API Specification

Validation and safety:

- code implementation rules
- build validation plan
- testing implementation plan
- exception, logging and test architecture
- configuration and secret-management boundaries

## Exact binding Stage 3 scope

The binding `07_BUILD_ORDER_PLAN.md` states:

Goal:

> Create the data layer.

Required structure:

```text
DATABASE/
├── connection.py
├── database_manager.py
├── models/
└── migrations/
```

Outcome:

> SSI has persistent data storage.

This is the complete exact binding statement. It does not specify:

- database backend,
- driver,
- table or collection schema,
- model filenames,
- migration filenames or format,
- connection class/function names,
- manager methods,
- CRUD signatures,
- transaction semantics,
- concurrency policy,
- initialization lifecycle,
- schema version representation,
- backup implementation,
- API integration details,
- Stage 3 substage identifier.

## Existing workspace facts

- `DATABASE/` contains only `.gitkeep`.
- `DATA/` contains only `.gitkeep`.
- No database file exists.
- No database connection, manager, models or migrations exist.
- No database dependency is declared.
- Python’s standard-library `sqlite3` module is available in the current environment.
- Current reported SQLite runtime version is `3.45.1`.
- Availability is evidence only; it does not authorize SQLite as the backend.
- Existing regression baseline: `105/105 PASS`.

## Critical Stage 2 compatibility conflict

The approved Stage 2 contract deliberately represents the database as deferred:

```json
{
  "database_system_enabled": false,
  "driver": null,
  "database_path": "DATA/continuum.db"
}
```

The Stage 2 loader enforces:

- `database_system_enabled` must be exactly `false`,
- `driver` must be exactly `null`,
- `database_path` must be exactly `DATA/continuum.db`,
- database target is validated but never created or opened,
- future database gate remains disabled.

Its typed boundary currently declares:

```python
class DatabaseConfig:
    database_system_enabled: bool
    driver: None
    database_path: str
    stage_note: str
```

Therefore a truthful active Stage 3 database cannot be introduced through the controlled configuration system without an approved compatibility migration involving at least:

- `CONFIG/database_config.json`,
- `CORE/configuration_loader.py`,
- the typed `DatabaseConfig`,
- schema validation,
- cross-file invariants,
- configuration tests,
- Stage 2 historical/live test separation.

The existing `database_path` suffix and installed `sqlite3` module do not prove that SQLite is selected. `00B` explicitly uses “probably SQLite” as an example of prohibited inference when backend evidence is missing.

## Configuration migration requirements

Before database implementation, a reviewed contract must decide:

- selected backend and driver identifier,
- whether `database_system_enabled` becomes `true` during Stage 3,
- exact new database configuration schema,
- whether database path remains `DATA/continuum.db`,
- whether credentials are needed,
- development-only behavior,
- backward compatibility for existing configuration loading,
- historical preservation of the Stage 2 completion evidence,
- how live tests evolve without rewriting historical facts.

Migration must remain fail-closed and all-or-nothing. It must not weaken model-system deferral or unrelated Stage 2 guarantees.

## Supporting architecture versus Stage 3 minimum

Supporting architecture describes:

- connection handling,
- database adapters,
- repositories,
- data mappers,
- query builders,
- transactions,
- migrations,
- backup,
- cache,
- security,
- broad CRUD API,
- agent, task, memory, knowledge, project and message entities.

Most named business entities belong to later stages:

- Message System: Stage 4
- API: Stage 5
- Memory: Stage 6
- Task: Stage 7
- Agent: Stage 8
- Knowledge: Stage 9

Creating complete agent/task/memory/knowledge/message models during Stage 3 would prematurely implement later-stage domain contracts.

The binding `models/` directory must exist, but its minimum contents are unknown. The same applies to `migrations/`.

`backups/`, repositories, adapters, cache and query-builder directories appear in supporting architecture, but are not binding Stage 3 files and must not be added automatically.

## Architecture and dependency boundaries

Database Foundation is a low-level service.

Permitted conceptual dependency direction:

```text
controlled configuration
        ↓
database connection / manager
        ↓
storage
```

Future consumers may use Database through controlled services/APIs, but Database must not depend on:

- Agent System,
- Task System,
- Memory System,
- Knowledge System,
- Message System,
- Workflow Engine,
- Evolution Engine.

Business modules must not gain direct raw-database access.

Stage 5 owns the official API layer. Stage 3 should define an internal narrow interface that can later be wrapped, without implementing the future API system.

## Interfaces requiring a programmer decision

No exact authoritative API exists for `connection.py` or `database_manager.py`.

The Stage 3 contract must decide at least:

Connection:

- construction inputs,
- open/connect behavior,
- close behavior,
- context-manager support,
- ownership of connections,
- repeated open/close semantics,
- transaction boundaries,
- commit and rollback rules,
- health/readiness check,
- timeout and retry policy,
- thread/process policy.

Manager:

- schema initialization,
- migration execution,
- schema-version reporting,
- minimum persistent write/read operation,
- whether raw SQL/query access is private,
- lifecycle compatibility with `RuntimeModule`,
- return types,
- idempotency,
- close/shutdown behavior.

Models:

- the smallest entity proving persistent storage,
- identifiers and types,
- immutable/mutable representation,
- validation,
- mapping to storage,
- version metadata.

Migrations:

- naming and ordering,
- schema version storage,
- atomicity,
- repeat execution behavior,
- checksum or immutability policy,
- forward-only versus rollback support,
- failure recovery.

These cannot be safely invented by `ANT_GENERAL`.

## Backend decision

Backend: `UNKNOWN`.

Possible evidence supporting consideration of SQLite:

- configured path ends in `.db`,
- Python standard library provides `sqlite3`,
- supporting architecture lists SQLite as one possible adapter,
- no third-party dependency would be needed.

This is insufficient to select it automatically. `PRIMARY_PROGRAMMER` must propose the backend and `SENIOR_REVIEWER` must approve it.

If a third-party backend is chosen, the contract must additionally define:

- exact package and pinned version,
- installation/reproducibility,
- service setup,
- credential handling,
- connection failure behavior,
- test environment,
- security review.

## Persistent-storage completion meaning

The binding outcome requires real persistence, not only:

- directory presence,
- an in-memory mock,
- connection-object construction,
- configuration validation,
- a placeholder database file.

A defensible persistence test should demonstrate:

```text
initialize schema
→ write valid minimal record in a transaction
→ close all database objects
→ reopen independently
→ read the same committed record
```

Exact record/schema remains a programmer decision.

## Ordering

No authoritative intra-stage order is defined.

A technically defensible proposed dependency order for review is:

```text
backend and configuration-migration decision
→ minimal model/schema decision
→ migration contract
→ connection contract
→ database manager contract
→ isolated persistence tests
→ Core/config compatibility regression
```

This is a recommendation, not a source-defined substage order.

## Transaction and integrity requirements

Supporting architecture requires:

- validation before writes,
- explicit transaction boundaries,
- commit only after successful operation,
- rollback on failure,
- relationship/schema consistency,
- versioned migrations,
- deterministic initialization,
- recoverability.

A reviewed minimum should decide:

- whether implicit transactions are forbidden,
- nested transaction behavior,
- connection isolation level,
- foreign-key enforcement if relational,
- busy/lock handling,
- partial migration prevention,
- migration journal ownership,
- behavior after a failed migration,
- cleanup when connection creation partially fails.

## Security requirements

Minimum Stage 3 safety should include:

- least privilege,
- no production credentials in repository files,
- no database secrets in code, tests or logs,
- storage confined beneath the approved project data boundary,
- rejection of unsafe/symlinked database targets,
- no path traversal or arbitrary caller-selected production path unless explicitly contracted,
- parameterized operations if an SQL backend is selected,
- no interpolation of untrusted values into queries,
- no public arbitrary-query execution surface,
- validation before persistence,
- controlled deletion,
- file permissions defined for a file backend,
- fail-closed startup when configuration/schema is invalid,
- audit-compatible events without implementing the future full Audit System.

Stage 12 owns the full Security System. Stage 3 must implement local database safety but not claim complete authorization, encryption or audit infrastructure.

## Logging rules

Database logs may record:

- operation category,
- connection lifecycle,
- transaction result,
- migration identifier from a closed trusted vocabulary,
- schema version,
- duration,
- sanitized error category.

They must not record:

- credentials,
- connection secrets,
- complete configuration,
- raw record payloads,
- query parameters,
- sensitive row contents,
- arbitrary exception string/repr,
- uncontrolled absolute paths,
- full SQL containing user data.

The exact structured event vocabulary remains unknown.

## Error requirements

Supporting documents identify categories such as:

- connection error,
- validation error,
- storage error,
- migration error.

The contract should define a closed sanitized hierarchy and distinguish:

- invalid configuration,
- unsafe storage target,
- connection/open failure,
- schema incompatibility,
- migration failure,
- transaction failure,
- constraint/integrity failure,
- read/write failure,
- closed/not-initialized manager use.

Errors must preserve causes through chaining where safe but must not expose data, SQL parameters, credentials or environment contents.

Exact exception class names and reason codes are unknown.

## Migration and recovery requirements

Stage 3 binding requires `migrations/`, but not a complete backup system.

Minimum migration behavior should be reviewed for:

- known initial schema version,
- deterministic ordered application,
- execution exactly once,
- atomic application,
- repeat-run idempotence,
- rejection of unknown/newer schema,
- rollback on migration failure,
- no partial version advancement,
- validation after migration.

Full backups, retention, disaster recovery and restoration tooling are broad supporting capabilities and are not automatically required for the first Stage 3 task.

## Test requirements

Future Stage 3 tests should use isolated temporary storage and must not pollute `DATA/continuum.db` during unit tests.

Required categories after contract approval:

Configuration migration:

- valid active database configuration,
- disabled/invalid/mismatched configuration,
- exact driver handling,
- safe target confinement,
- Stage 2 model configuration remains disabled,
- Stage 2 historical records remain unchanged.

Connection:

- successful open/close,
- double-close and use-after-close semantics,
- open failure,
- cleanup after failure,
- context-manager behavior if approved,
- transaction commit,
- rollback on exception,
- no leaked handles.

Migrations:

- clean initial migration,
- repeat initialization,
- ordering,
- version tracking,
- failure atomicity,
- corrupted/incompatible schema,
- unknown newer schema,
- concurrent initialization if supported.

Manager/model:

- valid write/read,
- validation rejection,
- duplicate/integrity failure,
- persistence across close/reopen,
- controlled update/delete if included,
- immutable or detached return behavior,
- no raw backend leakage.

Security/logging:

- query injection resistance for an SQL backend,
- unsafe path/symlink rejection,
- no secret/data/query-parameter leakage,
- no root logger mutation,
- deterministic sanitized errors.

Integration/regression:

- configuration loader compatibility,
- `SystemCore` start/shutdown,
- optional RuntimeModule lifecycle only if approved,
- `main.py --status`,
- build-control bytes unchanged,
- no future subsystem imports or activation,
- full existing test suite.

Read-only regression executed:

```text
python3 -m unittest discover -s TESTS -p 'test_*.py' -v
```

Result: `105/105 PASS`.

## PASS criteria

Stage 3 should pass only when:

- all four binding artifacts exist:
  - `DATABASE/connection.py`,
  - `DATABASE/database_manager.py`,
  - `DATABASE/models/`,
  - `DATABASE/migrations/`;
- backend and driver are explicitly approved;
- configuration truthfully represents the active database;
- the configuration migration is reviewed and tested;
- schema and migration behavior are explicit and deterministic;
- committed data survives independent close/reopen;
- failures roll back without partial state;
- database path/storage remains confined;
- no secrets or record contents leak;
- no future business-domain system is implemented prematurely;
- targeted database tests pass;
- all `105` existing regression tests, or their historically truthful approved successors, pass;
- protected hashes/artifacts remain unchanged;
- independent review is `APPROVED`;
- real Result Package evidence records commands, exit codes and hashes.

## STOP conditions

Stop if:

- Stage 3 implementation remains unauthorized,
- a source substage identifier must be invented,
- backend remains undecided,
- configuration migration is not reviewed,
- implementation attempts to use the current disabled/null database config as if active,
- a full agent/task/memory/knowledge/message schema is assumed,
- API, Message, Security, Backup or other future systems become prerequisites,
- credentials or secrets must enter the repository,
- storage cannot be confined safely,
- migration atomicity cannot be defined or tested,
- persistent close/reopen verification cannot run,
- master documentation or validated Stage 0–2 audit artifacts require modification,
- implementation would mutate current controller state during context preparation.

## Prospective allowed scope after contract approval

Potentially allowed:

```text
DATABASE/connection.py
DATABASE/database_manager.py
DATABASE/models/
DATABASE/migrations/
database-focused tests
approved database configuration migration
approved Stage 2 loader compatibility migration
Stage 3 contract/result/handoff artifacts
controller-owned transition tests/state updates
```

The exact contents of directories and exact migration files require contract approval.

## Protected scope

Until explicit authorization:

- all current files,
- `RUNTIME/current_build_state.json`,
- current `CONFIG/*.json`,
- `CORE/configuration_loader.py`,
- original Stage 1 Core files,
- `main.py`,
- `VERSION`,
- validated Stage 0–2 reports and handoffs,
- master specifications,
- `DATA/continuum.db`,
- future module implementations,
- user/local secrets and environment data.

Even after authorization, Stage 0–2 validated historical artifacts remain immutable.

## Missing and unknown

- source Stage 3 substage identifier,
- database backend,
- driver,
- connection API,
- manager API,
- database configuration v2 schema,
- enablement transition semantics,
- credential requirements,
- minimum persistent entity,
- table/collection schema,
- model filenames,
- migration filenames and format,
- initial schema version,
- migration transaction/rollback policy,
- concurrency/thread/process model,
- lifecycle integration with Core,
- exact logging event vocabulary,
- exact exception hierarchy,
- file-permission policy,
- whether repositories/adapters are included,
- backup scope,
- Stage 3 completion command,
- rollback strategy for a created production database file.

## Smallest defensible next task

Do not assign a source substage identifier.

The smallest next task is decision-only work for `PRIMARY_PROGRAMMER`:

> Define a minimal Stage 3 Database Foundation Contract that explicitly selects the backend and driver; defines the approved migration of `database_config.json` and the Stage 2 typed loader; defines the smallest persistent model/schema; specifies `connection.py`, `database_manager.py`, `models/` and `migrations/` interfaces and dependency order; establishes transaction, migration, concurrency, lifecycle, path-confinement, security, logging and error semantics; and defines isolated close/reopen persistence tests, compatibility regression, PASS, STOP and rollback criteria.

Required flow:

```text
PRIMARY_PROGRAMMER contract proposal
→ SENIOR_REVIEWER
→ controller decision and authorization
→ implementation
```

A programmer decision is required. Legacy Ollama/Llama 14B executor references resolve to the current Programming Team under 00A/00B. Literal 14B interpretation remains only for the actual technical fallback model.
