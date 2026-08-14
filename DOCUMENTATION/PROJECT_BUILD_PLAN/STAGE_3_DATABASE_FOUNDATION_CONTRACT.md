# STAGE 3 DATABASE FOUNDATION CONTRACT

```text
contract_id: STAGE3_DATABASE_FOUNDATION_CONTRACT
contract_version: 1.4.0
stage: STAGE_3_DATABASE_SYSTEM
source_stage: ETAP_3_DATABASE_FOUNDATION
proposed_substage: STAGE_3_SQLITE_DATABASE_FOUNDATION
substage_origin: CONTROLLER_DEFINED
source_substage_claim: NONE
scope: DESIGN_ONLY
implementation_authorized: false
supersedes: STAGE3_DATABASE_FOUNDATION_CONTRACT v1.3.0
context_package_sha256: cb0b1dd0dedb0a09b0128202e913191695bae82e944e4260de22a99e437114ea
legacy_14b_resolution: CONTINUUM_PROGRAMMING_TEAM_VIA_00A_00B
```

`STAGE_3_SQLITE_DATABASE_FOUNDATION` is a descriptive controller identifier.
It is not present in the source documentation and must be persisted and
explicitly authorized before implementation.

## 1. Binding objective and completion meaning

The binding Stage 3 requires:

```text
DATABASE/connection.py
DATABASE/database_manager.py
DATABASE/models/
DATABASE/migrations/
```

and the result:

```text
SSI has persistent data storage.
```

Stage 3 is complete only when a valid record is committed, every database
object is closed, a new independent manager/connection is opened, and the same
record bytes are read back. Directory creation, an in-memory database, a mock,
or an empty database file is not sufficient.

## 2. Backend decision

Decision proposed for independent review:

```text
backend: SQLite
Python driver identifier: sqlite3
implementation: Python standard-library sqlite3
third-party dependencies: none
database path: DATA/continuum.db
```

This is an explicit PRIMARY_PROGRAMMER design decision, not an inference from
the `.db` suffix or installed module. Justification:

- the binding outcome requires local persistence but not a server;
- stdlib `sqlite3` is available and the observed SQLite runtime is 3.45.1;
- no credentials, service installation, network access, or new dependency is
  required;
- SQLite provides transactions, constraints, schema metadata and reopen proof;
- it is the smallest backend satisfying the binding result.

PostgreSQL or another service backend would introduce credentials, deployment,
network and dependency scope unsupported by the binding minimum. The backend
becomes approved only after `SENIOR_REVIEWER: APPROVED`.

## 3. Exact implementation artifacts

Implementation files:

```text
DATABASE/connection.py
DATABASE/database_manager.py
DATABASE/models/foundation_record.py
DATABASE/migrations/v0001_initial.py
```

The existing `DATABASE/.gitkeep` may remain. No `__init__.py` is required;
Python namespace-package imports are used. The model and migration filenames
are controller-defined implementation details, not source-document names.

No repositories, adapters, query builders, backups, caches, domain models or
API files are created.

## 4. Configuration migration

### `CONFIG/database_config.json`

Approved target content:

```json
{
  "database_system_enabled": true,
  "driver": "sqlite3",
  "database_path": "DATA/continuum.db",
  "stage_note": "SQLite database foundation is enabled for controlled local persistence."
}
```

The key set remains unchanged. The path remains the Stage 2 bootstrap constant.
No host, port, username, password, URI, pragmas or secret fields are added.

### Stage 2 typed boundary

`CORE/configuration_loader.py` is migrated as follows:

```python
@dataclass(frozen=True, slots=True)
class DatabaseConfig:
    database_system_enabled: bool
    driver: str
    database_path: str
    stage_note: str
```

Live validation changes exactly from:

```text
database_system_enabled == false
driver is null
```

to:

```text
database_system_enabled == true
driver == "sqlite3"
```

All other Stage 2 guarantees remain unchanged: exact keys, safe reads,
development-only environment, fixed path, note policy, immutability, secret-key
screening, logging safety, model gate disabled, no environment overrides and no
configuration writes.

The live compatibility invariant formerly named `DISABLED_FUTURE_GATES` is
split into the closed identifiers:

```text
ACTIVE_DATABASE_GATE
DISABLED_MODEL_GATE
```

Stage 2's closed invariant vocabulary and its tests must be updated under this
approved migration. Historical Stage 2 Result Packages, handoffs, contract and
their hashes are never rewritten. They remain truthful evidence that database
activation was deferred during Stage 2.

### Test-history migration

- `TESTS/test_configuration_system.py` evolves to validate the active SQLite
  database configuration and unchanged disabled model configuration.
- `TESTS/test_project_foundation.py::test_future_system_gates_are_disabled`
  must cease asserting the live database gate is false. It is replaced by a
  historical assertion against immutable Stage 0/Stage 2 evidence plus a live
  assertion that only the model gate remains disabled.
- historical Stage 0–2 transition tests remain artifact-based;
- controller adds `TESTS/test_stage3_transition.py` for live state;
- the pre-migration JSON and loader hashes are recorded in the Stage 3 Result
  Package.

Configuration migration and code implementation are one reviewed Stage 3
transaction at process level: if either fails validation, Stage 3 does not
claim PASS and the controlled rollback restores all migrated live files.

### Authorized DATA metadata migration

The current `DATA/` mode is `0775`, which does not satisfy the database
ownership boundary. Stage 3 explicitly authorizes one controller-recorded
metadata migration:

```text
DATA directory owner: effective UID of the build process (unchanged)
DATA directory group: unchanged
DATA directory mode before: 0775
DATA directory mode after: 0700
```

Execution owner is the controller/Execution Engine through the following narrow
API in `DATABASE/connection.py`:

The excerpt is an API signature set, not executable declaration order. The
file defines `CleanupFailure` and `DatabaseError` first as specified in Section
7, then the preparation receipt/error and functions.

```python
@dataclass(frozen=True, slots=True)
class DatabaseStoragePreparationReceipt:
    root_device: int
    root_inode: int
    data_device: int
    data_inode: int
    owner_uid: int
    group_gid: int
    previous_mode: int
    final_mode: int
    mode_changed: bool
    lock_device: int
    lock_inode: int
    lock_created: bool


class DatabasePreparationError(DatabaseError):
    reason_code: str
    cause: BaseException | None
    cleanup_errors: tuple[CleanupFailure, ...]
    def __init__(
        self,
        reason_code: str,
        cause: BaseException | None = None,
        cleanup_errors: tuple[CleanupFailure, ...] = (),
    ) -> None: ...


def prepare_database_storage(
    project_root: Path,
) -> DatabaseStoragePreparationReceipt: ...


def rollback_database_storage(
    project_root: Path,
    receipt: DatabaseStoragePreparationReceipt,
) -> None: ...
```

These functions are public only as a controller execution boundary. Ordinary
`SQLiteConnection.open()`, transactions and `DatabaseManager.initialize()`
must never call them, chmod DATA, create/chmod the lock file, or roll preparation
back.

Preparation order is exact:

1. capability detection;
2. strict trusted-root resolution and root descriptor acquisition;
3. root regular-directory/effective-UID validation and receipt identity;
4. descriptor-relative non-following DATA acquisition while its mode is exactly
   the measured pre-migration `0775` or already-prepared `0700`;
5. DATA type, effective UID, group, link and identity validation;
6. record all pre-mutation receipt values;
7. if `0775`, descriptor `fchmod(0700)`, then full identity/mode revalidation;
8. descriptor-relative non-following stat literal `.continuum-db.lock`; if
   absent, open with `O_RDWR|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK`
   and requested `0600`; if present, open without `O_CREAT` using
   `O_RDWR|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK`; an `EEXIST` race restarts the
   existing-file branch and never truncates/chmods it;
9. validate lock regular type, effective UID, link count 1, size zero and exact
   `0600`; only a newly created lock receives `fchmod(0600)` followed by full
   identity/mode revalidation;
10. acquire bounded exclusive flock by Section 14, re-stat the literal and
    compare device/inode to `fstat`, then capture receipt lock identity;
11. unlock and close the lock fd, close DATA then root descriptors, and return
    the immutable receipt only after every close succeeds.

Preparation holds root and DATA descriptors until all mutation/revalidation is
complete. Its cleanup order is prepared-lock unlink when eligible, DATA-mode
restore when eligible, flock unlock, lock-fd close, DATA-fd close, then
root-fd close. The first
preparation failure remains primary; descriptor-close failures are appended in
the closed tuple. If DATA/root close fails, the function retains no false
receipt and raises `DatabasePreparationError(PREPARATION_FAILED, ...)`; it does
not retry or broaden mutation. The controller must STOP and preserve the
recorded pre-call evidence for manual handling. No SQLite connection or
auxiliary database fd exists during preparation, so preparation-owned lock
rollback is distinct from ordinary initialization artifact cleanup.

If any step after DATA chmod fails, preparation restores the recorded DATA mode
before returning `DatabasePreparationError`. If a newly created lock must be
removed during this same failed preparation call, it is unlinked only after
matching receipt inode/owner/mode/link/size and acquiring nonblocking exclusive
flock. A pre-existing lock is never removed. Cleanup failures are aggregated
using Section 14's closed tuple rules.

Rollback is controller-only and valid only before Stage 3 is accepted. It
requires the exact receipt, reacquires root/DATA/lock by descriptor, validates
all identities, acquires exclusive nonblocking flock, proves no database or
sidecar exists and then:

```text
if lock_created: unlink only the matching persistent lock
if mode_changed: fchmod DATA back to receipt.previous_mode
```

Rollback performs neither action if any proof fails. It is idempotent only when
the receipt indicates the corresponding action was not performed; a second
rollback after mutation raises `DatabasePreparationError(RECEIPT_MISMATCH)`.
No recursive permission change is permitted.

## 5. Minimal persistent model

`DATABASE/models/foundation_record.py` defines exactly:

```python
from dataclasses import dataclass


class FoundationRecordValidationError(ValueError):
    field: str
    reason_code: str

    def __init__(self, field: str, reason_code: str) -> None: ...


@dataclass(frozen=True, slots=True)
class FoundationRecord:
    key: str
    value: bytes

    def __post_init__(self) -> None: ...
```

Validation:

```text
key exact type: str
key ASCII regex: [A-Za-z0-9][A-Za-z0-9._-]{0,127}
value exact type: bytes
value length: 0..1,048,576 bytes inclusive
```

Reason codes:

```text
INVALID_TYPE
INVALID_KEY
VALUE_TOO_LARGE
```

The record is technical proof/storage infrastructure. It is not an Agent,
Task, Memory, Knowledge, Message, Project or Event model and contains no
business semantics. Returned records are detached immutable values.

## 6. Schema v1

Migration `v0001_initial.py` owns the trusted constant `MIGRATION`:

```python
@dataclass(frozen=True, slots=True)
class Migration:
    version: int
    name: str
    statements: tuple[str, ...]
    checksum: str


MIGRATION: Migration
```

Exact manager-owned migration metadata table (trusted bootstrap DDL, excluded
from migration v1 checksum):

```sql
CREATE TABLE continuum_schema_migrations (
    version INTEGER PRIMARY KEY CHECK (version > 0),
    name TEXT NOT NULL UNIQUE,
    checksum TEXT NOT NULL CHECK (length(checksum) = 64),
    applied_at TEXT NOT NULL
)
```

Migration v1 contains exactly one statement, the minimal data table:

```sql
CREATE TABLE foundation_records (
    key TEXT PRIMARY KEY NOT NULL
        CHECK (length(key) BETWEEN 1 AND 128),
    value BLOB NOT NULL
) WITHOUT ROWID
```

Migration identity:

```text
version: 1
name: foundation_records
checksum: lowercase SHA-256 of UTF-8 encoding of statements joined by LF
```

`applied_at` is generated by Python from the manager clock seam in the fixed
UTC form `YYYY-MM-DDTHH:MM:SS.ffffffZ` and bound as a SQL parameter.
It is migration metadata only and is never used for ordering.

The manager owns an injectable clock seam. `clock=None` uses exactly
`lambda: datetime.now(timezone.utc)`. An injected value must be callable. It is
called exactly once for CLEAN→v1. The return must have exact type `datetime`,
`tzinfo` must be non-null, and `utcoffset()` must equal `timedelta(0)`; naive or
non-UTC results raise `MigrationError(1, INVALID_CLOCK)`. Formatting is exactly:

```python
value.strftime("%Y-%m-%dT%H:%M:%S.") + f"{value.microsecond:06d}Z"
```

No locale text, SQLite clock, local timezone, truncation or second clock call
is permitted. Clock exceptions are chained but their messages are not exposed.

No future domain tables, foreign keys, seed records, triggers or views are
created.

## 7. Connection public API

`DATABASE/connection.py` defines:

```python
from collections.abc import Iterator
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
import logging
from collections.abc import Callable
from datetime import datetime


@dataclass(frozen=True, slots=True, repr=False)
class CleanupFailure:
    operation: str
    reason_code: str
    cause: BaseException
    def __str__(self) -> str: ...
    def __repr__(self) -> str: ...


class DatabaseError(Exception):
    def __repr__(self) -> str: ...


class DatabaseConfigurationError(DatabaseError):
    reason_code: str
    def __init__(self, reason_code: str) -> None: ...


class UnsafeDatabasePathError(DatabaseError):
    reason_code: str
    def __init__(self, reason_code: str) -> None: ...


class DatabaseConnectionError(DatabaseError):
    reason_code: str
    cause: Exception | None
    cleanup_errors: tuple[CleanupFailure, ...]
    def __init__(
        self,
        reason_code: str,
        cause: Exception | None = None,
        cleanup_errors: tuple[CleanupFailure, ...] = (),
    ) -> None: ...


class DatabaseClosedError(DatabaseError):
    def __init__(self) -> None: ...


class TransactionError(DatabaseError):
    reason_code: str
    cause: BaseException | None
    rollback_error: BaseException | None
    cleanup_errors: tuple[CleanupFailure, ...]
    def __init__(
        self,
        reason_code: str,
        cause: BaseException | None = None,
        rollback_error: BaseException | None = None,
        cleanup_errors: tuple[CleanupFailure, ...] = (),
    ) -> None: ...


class NestedTransactionError(TransactionError):
    def __init__(self) -> None: ...


class DatabaseBusyError(DatabaseError):
    operation: str
    def __init__(self, operation: str) -> None: ...


class DatabaseInitializationError(DatabaseError):
    primary_error: DatabaseError
    cleanup_errors: tuple[CleanupFailure, ...]
    schema_commit_succeeded: bool

    def __init__(
        self,
        primary_error: DatabaseError,
        cleanup_errors: tuple[CleanupFailure, ...],
        schema_commit_succeeded: bool,
    ) -> None: ...


class SQLiteConnection:
    def __init__(
        self,
        project_root: Path,
        database_path: str,
        *,
        logger: logging.Logger | None = None,
    ) -> None: ...

    @property
    def is_open(self) -> bool: ...

    @property
    def database_path(self) -> Path: ...

    def open(self) -> None: ...

    def close(self) -> None: ...

    def health_check(self) -> bool: ...

    def transaction(self) -> AbstractContextManager[None]: ...

    def __enter__(self) -> "SQLiteConnection": ...

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> bool: ...
```

`CleanupFailure.operation` is closed to the following vocabulary, listed in
the only permitted execution/tuple order:

```text
transaction_rollback
sqlite_close
auxiliary_close
database_unlink
journal_unlink
wal_unlink
shm_unlink
prepared_lock_unlink
data_mode_restore
flock_unlock
lock_close
data_close
root_close
```

The operation-to-reason mapping is exact:

```text
transaction_rollback -> ROLLBACK_FAILED
sqlite_close -> CLOSE_FAILED
auxiliary_close -> CLOSE_FAILED
database_unlink/journal_unlink/wal_unlink/shm_unlink -> PARTIAL_ARTIFACT_RETAINED
prepared_lock_unlink/data_mode_restore/data_close/root_close -> PREPARATION_FAILED
flock_unlock/lock_close -> LOCK_RELEASE_FAILED
```

Reason codes are closed to the Section 15 vocabulary. A cleanup pass attempts
each applicable operation at most once, appends at most one tuple entry for an
operation, and preserves actual execution order filtered through the order
above. If an operation is the terminal primary failure, that same failure is
not duplicated in `cleanup_errors`; only later distinct cleanup failures are
appended. The original primary is never replaced. `CleanupFailure.__str__` and
`__repr__` expose exactly `operation` and `reason_code`, never `cause`.
`DatabaseError.__repr__` exposes only its concrete class name and its already
closed public identifiers. Programmatic inspection of `.cause`, `.__cause__`,
`.rollback_error`, `.primary_error` or `CleanupFailure.cause` is a privileged
diagnostic boundary and may reveal backend exception detail; the contract's
non-disclosure guarantee applies to normal messages, `str`, `repr` and logs,
not to callers deliberately traversing those diagnostic objects.

Exact lifecycle:

- construction validates types and the approved literal database path but does
  not create/open a file;
- `open()` from closed opens once; repeated `open()` is an idempotent no-op;
- `close()` with no transaction closes once and clears the backend handle;
  repeated close is an idempotent no-op;
- public `close()` during an active transaction raises
  `TransactionError(ACTIVE_TRANSACTION)` without commit, rollback or close;
- `health_check()` requires open state, executes trusted `SELECT 1`, returns
  exactly `True` on result `1`; backend failure raises
  `DatabaseConnectionError`;
- context entry opens and returns self;
- context exit closes and returns `False`, never suppressing caller exceptions;
- use requiring a backend after close raises `DatabaseClosedError`;
- reopen after close is allowed on the same wrapper and creates a new sqlite3
  connection.

No public `execute`, `cursor`, raw connection, SQL, commit or rollback method is
exposed. Trusted internal execution methods are underscore-private and accept
SQL only from module constants, never caller SQL.

`open()` internally acquires the persistent flock, performs secure file/
SQLite/PRAGMA validation, then unlocks and closes the lock fd before returning
`OPEN_IDLE`. `DatabaseManager.initialize()` uses the private
`_open_for_initialization()` path, which performs the same work but returns an
underscore-private single-use initialization lease retaining the validated
lock fd/flock through schema commit, post-validation and cleanup. The lease is
not exported and cannot be constructed by callers. Every later
`transaction()` independently reopens and validates the same persistent lock
inode, acquires its bounded exclusive flock before `BEGIN IMMEDIATE`, and
retains it through commit or rollback and transaction cleanup. Thus public
open does not leak a flock, while every Stage-3 write and schema classification
is serialized by the same cooperating-process protocol.

All public exception messages are constructed only from closed class/operation/
reason identifiers. `RecordAlreadyExistsError` carries no key attribute and
takes no record key argument. `FoundationRecordValidationError.field` is only
`key` or `value`; it never contains the rejected key/value. No public exception
stores SQL, parameters, paths, configuration values, record data, exception
text or arbitrary object representations.

## 8. Connection settings

The sqlite connection is created exactly with:

```text
timeout: 5.0 seconds
isolation_level: None
check_same_thread: True
uri: False
```

Immediately after connection and before readiness:

```sql
PRAGMA foreign_keys = ON
PRAGMA busy_timeout = 5000
PRAGMA journal_mode = DELETE
PRAGMA synchronous = FULL
PRAGMA trusted_schema = OFF
```

Read-back validation must prove `foreign_keys=1`, `busy_timeout=5000`,
`journal_mode=delete`, `synchronous=2`, and `trusted_schema=0`. Failure closes
the partial connection and raises `DatabaseConnectionError(PRAGMA_REJECTED)`.
There is no retry loop; SQLite's bounded busy timeout is the only wait policy.

## 9. Transactions

All mutations and migrations require `transaction()`.

Entry:

```sql
BEGIN IMMEDIATE
```

Normal context exit:

```text
COMMIT exactly once
```

Exceptional context exit:

```text
ROLLBACK exactly once, then propagate original caller exception unchanged
```

Rules:

- implicit transactions are disabled by `isolation_level=None`;
- transaction entry first acquires the validated persistent lock by the exact
  bounded algorithm in Section 14 and only then issues `BEGIN IMMEDIATE`;
- transaction exit keeps the flock through commit or rollback, then performs
  `flock(LOCK_UN)` and lock-fd close; an unlock/close failure becomes the
  terminal transaction cleanup failure without claiming that committed work
  rolled back;
- nesting on the same connection is forbidden and raises
  `NestedTransactionError(NESTED_TRANSACTION)` before issuing SQL;
- transaction context is single-use;
- commit failure triggers one rollback attempt and raises
  `TransactionError(COMMIT_FAILED, cause, rollback_error)` chained from the
  commit failure;
- begin failure raises `TransactionError(BEGIN_FAILED)`;
- the context manager catches `BaseException` for cleanup, so
  `KeyboardInterrupt`, `SystemExit` and `GeneratorExit` also trigger rollback;
- if rollback succeeds, the original `BaseException` propagates unchanged;
- rollback failure while handling any caller `BaseException` raises
  `TransactionError(ROLLBACK_FAILED, original_exception, rollback_failure)`
  chained from the rollback failure, while retaining both objects;
- a failed rollback is not terminal: it sets both `transaction_active=True` and
  `rollback_uncertain=True`, retains the SQLite handle and exclusive flock, and
  enters `ROLLBACK_UNCERTAIN_POISONED`; every public method except `close()` is
  rejected (read-only `is_open`/`database_path` observations remain available);
  this includes commit-failure followed
  by rollback-failure and rollback-failure while handling any `BaseException`;
- transaction-active/uncertain flags clear only after successful `COMMIT`,
  successful `ROLLBACK`, or successful SQLite `close()`; successful close of
  an uncommitted sqlite3 connection is the final backend guarantee that the
  pending transaction was rolled back;
- public close during an ordinary active transaction remains rejected, but
  `close()` is the sole permitted recovery operation in the poisoned state.

Exact connection/transaction state table:

| Source state | `open()` | `transaction()` | `close()` | context `__exit__` |
|---|---|---|---|---|
| `CLOSED` | open or raise sanitized open error | `DatabaseClosedError` | no-op | close no-op, return `False` |
| `OPEN_IDLE` | no-op | issue `BEGIN IMMEDIATE`, become `OPEN_TX` | close, become `CLOSED` | close, become `CLOSED`, return `False` |
| `OPEN_TX` | no-op | `NestedTransactionError` | `TransactionError(ACTIVE_TRANSACTION)`, unchanged | transaction context owns commit/rollback; outer connection exit is invalid until it completes |
| `ROLLBACK_UNCERTAIN_POISONED` | `TransactionError(ROLLBACK_UNCERTAIN)` | `TransactionError(ROLLBACK_UNCERTAIN)` | execute the cleanup-only retry algorithm below | transaction exit has already returned/raised its preserved terminal error; it is never entered again |
| `CLOSE_FAILED_OPEN` | `DatabaseConnectionError(CLOSE_FAILED_STATE)` | same | retry close | retry close; return `False` only on success |
| `FAILED_CLOSED` | a later explicit `open()` may retry | `DatabaseClosedError` | normalize to `CLOSED` | normalize to `CLOSED`, return `False` |

Only the transaction context that successfully issued `BEGIN IMMEDIATE` may
finish that transaction. After commit or rollback it returns to `OPEN_IDLE`.
`SQLiteConnection.__exit__` never silently terminates an active transaction; if
mis-nested it raises `TransactionError(ACTIVE_TRANSACTION)` and leaves the
transaction context responsible for cleanup.

Transaction cleanup phase bits separately track `begun`, `committed`,
`rolled_back`, `rollback_uncertain`, `sqlite_closed`, `flock_unlocked` and
`lock_fd_closed`. A commit success is never reclassified as rollback. If
transaction unlock or lock-fd close fails, the
connection enters `CLOSE_FAILED_OPEN`; no later mutation is permitted and
`close()` retries only the unresolved lock cleanup, then SQLite close. A
successful rollback/commit/unlock/close is never repeated. The terminal
`TransactionError` retains the original outcome/cause and ordered distinct
`cleanup_errors`.

Exact poisoned `close()` algorithm, under the connection RLock:

1. reject PID/thread violations before state access;
2. if `rollback_uncertain` and SQLite remains open, retry `ROLLBACK` once in
   this cleanup pass;
3. if rollback succeeds, set `rolled_back=True`, clear active/uncertain, and do
   not issue rollback again; attempt SQLite close once while retaining flock;
   close failure enters cleanup-pending but never restores rollback uncertainty;
   close success permits the initialization hook described in step 5, then
   flock unlock and lock-fd close;
4. if rollback fails, retain the first `rollback_error` unchanged and attempt
   SQLite close once while still holding the flock;
5. if SQLite close succeeds, set `sqlite_closed=True`, `rolled_back=True`
   (terminal rollback-by-close), clear active/uncertain, then unlock and close
   the lock fd; never issue rollback or SQLite close again; for an
   initialization lease only, its Section 14 auxiliary-close and eligible
   owned-artifact cleanup hook runs after certainty/SQLite close and before
   flock unlock;
6. if SQLite close fails, retain SQLite handle, active/uncertain flags and
   flock, remain `ROLLBACK_UNCERTAIN_POISONED`, and raise the preserved
   `TransactionError` with one deduplicated `CleanupFailure(sqlite_close,
   CLOSE_FAILED, first_close_cause)`;
7. after transaction certainty, unlock/lock-close failures follow
   `LOCK_RELEASE_UNCONFIRMED`/`LOCK_FD_CLOSE_PENDING`; they cannot restore the
   poisoned transaction flag and cannot cause rollback, commit or SQLite close
   to repeat;
8. transition to `CLOSED` only when SQLite, flock and lock fd are all terminal.

The connection stores immutable poison identity: first classification, first
caller/commit cause and first rollback failure, plus an internal ordered
operation-keyed cleanup history. Each exception boundary materializes a new
`TransactionError` carrying those same primary references and a defensive tuple
snapshot of history; previously raised exception objects are never mutated.
Retrying a failed operation is allowed once per later `close()` pass, but
history is deduplicated by operation across the whole poisoned lifecycle:
existing causes are never replaced, appended twice, or also promoted to
primary. Each unsuccessful `close()` therefore raises the preserved original
classification (`COMMIT_FAILED` or `ROLLBACK_FAILED`) with the current immutable
snapshot. Rejected non-close methods raise a separate sanitized
`TransactionError(ROLLBACK_UNCERTAIN)` gate error chained from, but never
replacing or mutating, the initially stored original error.

## 10. Database manager public API

`DATABASE/database_manager.py` defines:

```python
from pathlib import Path
import logging

from CORE.configuration_loader import DatabaseConfig
from DATABASE.models.foundation_record import FoundationRecord


class DatabaseManagerError(DatabaseError): ...


class DatabaseNotInitializedError(DatabaseManagerError):
    def __init__(self) -> None: ...


class SchemaCompatibilityError(DatabaseManagerError):
    reason_code: str
    cause: Exception | None
    def __init__(
        self,
        reason_code: str,
        cause: Exception | None = None,
    ) -> None: ...


class MigrationError(DatabaseManagerError):
    version: int
    reason_code: str
    cause: Exception | None
    def __init__(
        self,
        version: int,
        reason_code: str,
        cause: Exception | None = None,
    ) -> None: ...


class RecordAlreadyExistsError(DatabaseManagerError):
    def __init__(self) -> None: ...


class DatabaseStorageError(DatabaseManagerError):
    operation: str
    reason_code: str
    cause: Exception | None
    def __init__(
        self,
        operation: str,
        reason_code: str,
        cause: Exception | None = None,
    ) -> None: ...


class DatabaseManager:
    def __init__(
        self,
        project_root: Path,
        config: DatabaseConfig,
        *,
        logger: logging.Logger | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None: ...

    @property
    def is_initialized(self) -> bool: ...

    @property
    def is_open(self) -> bool: ...

    def initialize(self) -> None: ...

    def close(self) -> None: ...

    def schema_version(self) -> int: ...

    def insert_record(self, record: FoundationRecord) -> None: ...

    def get_record(self, key: str) -> FoundationRecord | None: ...

    def __enter__(self) -> "DatabaseManager": ...

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> bool: ...
```

Manager behavior:

- exact `DatabaseConfig` is required;
- config must be enabled, driver exactly `sqlite3`, path exactly
  `DATA/continuum.db`; otherwise `DatabaseConfigurationError`;
- construction has no storage side effect;
- `initialize()` opens connection, validates/applies migrations, then marks
  initialized; repeated successful initialize is idempotent;
- initialization failure leaves manager uninitialized; successful terminal
  cleanup closes it, while a close failure enters
  `INITIALIZATION_CLEANUP_PENDING` under Section 14;
- `close()` closes and clears initialized; repeated close is a no-op after
  success, and from `INITIALIZATION_CLEANUP_PENDING` it is the sole permitted
  retry operation;
- any connection rollback uncertainty, whether during initialize or a later
  insert, immediately makes manager state `ROLLBACK_UNCERTAIN_POISONED`, sets
  `is_initialized=False`, preserves `is_open=True`, and permits only `close()`;
- `is_open` delegates the owned connection state and is `False` after every
  successful initialization cleanup and successful close; if backend close
  fails, manager becomes uninitialized but `is_open` remains `True` and a later
  `close()` retries, making leaked-handle state observable;
- operations before initialize or after close raise
  `DatabaseNotInitializedError`;
- `schema_version()` returns exact integer `1` after initialization;
  it returns the cached successfully validated version and performs no SQL;
- `insert_record()` validates type, uses one explicit transaction and fixed
  parameterized INSERT; duplicate key raises `RecordAlreadyExistsError` after
  rollback;
- `get_record()` validates key with the same model rule, uses fixed
  parameterized SELECT, returns detached `FoundationRecord` or `None`;
- manager context entry initializes and returns self; exit calls close and
  returns `False`; a leaked active transaction makes close raise rather than
  silently committing/rolling back;
- no update, delete, list, arbitrary query or domain CRUD is included.

Exact manager state behavior:

| State | `initialize()` | data/schema operations | `close()` | observations |
|---|---|---|---|---|
| `NEW` | initialize or mapped failure | `NOT_INITIALIZED` | become `CLOSED` | initialized false, open false |
| `INITIALIZED` | no-op | permitted | close connection | initialized true, open true |
| `INITIALIZATION_CLEANUP_PENDING` | `CLOSE_FAILED_STATE` | `CLOSE_FAILED_STATE` | retry Section 14 cleanup from first unresolved close, never repeat successful cleanup | initialized false, open true while any handle remains |
| `ROLLBACK_UNCERTAIN_POISONED` | `ROLLBACK_UNCERTAIN` | `ROLLBACK_UNCERTAIN` | delegate exact poisoned connection cleanup; then finish initialization-owned artifact cleanup if applicable | initialized false, open true until every retained handle closes |
| `CLOSED` | new initialization attempt permitted | `NOT_INITIALIZED` | no-op | initialized false; open false |

`is_open` remains true in cleanup-pending while SQLite, auxiliary or lock fd is
retained. After SQLite is closed but an auxiliary/lock fd remains, it still
returns true because manager resources remain open. It becomes false only when
all owned handles are closed. Successful cleanup steps are recorded as internal
phase bits and are skipped on retry, preventing double rollback, close, unlink,
unlock or stop.

For a manager-owned poisoned transaction, `close()` preserves and propagates
the connection's original `TransactionError`. If initialization also had a
primary error, the existing `DatabaseInitializationError.primary_error` remains
primary and the first rollback failure remains the single
`transaction_rollback` cleanup entry; later close/lock cleanup failures append
once in closed order. Manager flags do not become reusable until the connection
reaches `CLOSED`; a caller must construct/reinitialize explicitly afterward.

## 11. Migration registry and algorithm

The manager imports one explicit immutable registry:

```python
MIGRATIONS: tuple[Migration, ...] = (MIGRATION_V1,)
CURRENT_SCHEMA_VERSION = 1
```

No directory discovery, dynamic import, filename execution or user-provided
migration is allowed.

Stage 3 supports exactly schema v1. It does not implement a general multi-version
runner. Future v2 is deferred to a new reviewed contract.

Initialization classification and migration occur only while holding one
`BEGIN IMMEDIATE` transaction. No schema classification made before that lock
is trusted.

Exact algorithm and phase boundary:

1. Securely acquire the persistent flock, recheck sidecars, and connect the
   SQLite file without schema mutation.
2. Apply and read back connection PRAGMAs.
3. Enter `BEGIN IMMEDIATE` while retaining the flock.
4. Re-read all schema objects and metadata inside this transaction and classify
   from this locked observation only:
   - `CLEAN`: the user-object query returns exactly the empty tuple;
   - `MANAGED`: the metadata table name is present;
   - `UNMANAGED`: any user object exists without the metadata table.
5. `UNMANAGED` raises `UNMANAGED_DATABASE` and rolls back without DDL.
6. `CLEAN` precondition phase requires the exact empty user-object tuple and
   `PRAGMA quick_check` exactly `('ok',)`. Failure occurs before DDL.
7. CLEAN DDL phase creates the metadata table and executes the one v1 migration
   statement; no metadata row has yet been inserted.
8. CLEAN post-DDL structural phase requires exactly both final tables, complete
   canonical DDL equality, exact table/index/foreign-key/table-list tuples, and
   zero metadata rows. A failure maps to schema validation/mismatch and rolls
   back; it is not classified as a metadata-version error.
9. CLEAN metadata phase calls the clock exactly once, validates/formats it,
   inserts exactly the trusted v1 row using parameters, and performs full
   managed-v1 validation.
10. `MANAGED` performs that same full managed-v1 validation directly and makes
    no schema or metadata mutation. Zero/extra rows, any version other than 1,
    or any structural difference is rejected.
11. Commit/no-op transaction completion occurs only after full managed
    validation. Then a read-only full managed-v1 validation runs on the same
    connection while the flock is still held.
12. Release/close the flock and mark initialized only after post-commit
    validation and terminal cleanup succeed. On any earlier failure roll back,
    follow Section 14 cleanup, and remain uninitialized.

The implementation does not use a pre-open file-size observation to classify
schema. A newly created file and an existing empty file are both `CLEAN` only
if the locked SQLite schema observation is empty.

### Exact full-DDL validation

The following trusted query defines user-visible objects:

```sql
SELECT type, name, tbl_name, sql
FROM sqlite_schema
WHERE name NOT LIKE 'sqlite_%'
ORDER BY type, name
```

Allowed final rows are exactly two `table` objects:

```text
continuum_schema_migrations
foundation_records
```

No index, trigger, view or additional table is allowed. SQLite internal objects
whose names begin `sqlite_` are ignored only by the query above. Each allowed
row must have non-null SQL.

Stored CREATE SQL is validated against the complete trusted DDL, not fragments.
Canonicalization is exact:

1. value must be ASCII `str`;
2. reject NUL, quotes, bracket/backtick identifiers, `--`, `/*` or `*/`;
3. remove one optional terminal semicolon;
4. collapse only ASCII whitespace `[\t\n\r\f\v ]+` to one space;
5. trim the resulting boundaries;
6. ASCII-casefold;
7. compare the entire result for equality to the equally normalized full
   trusted CREATE statement from Section 6.

No comments, extra clauses, reordered constraints, alternate identifiers or
trailing tokens are accepted. This prevents fragment/comment spoofing.

Trusted introspection and exact expected tuples:

```text
PRAGMA table_info('continuum_schema_migrations')
(0,'version','INTEGER',0,None,1)
(1,'name','TEXT',1,None,0)
(2,'checksum','TEXT',1,None,0)
(3,'applied_at','TEXT',1,None,0)

PRAGMA table_info('foundation_records')
(0,'key','TEXT',1,None,1)
(1,'value','BLOB',1,None,0)

PRAGMA foreign_key_list(<each allowed table>)
empty

PRAGMA index_list('foundation_records')
(0,'sqlite_autoindex_foundation_records_1',1,'pk',0)

PRAGMA index_list('continuum_schema_migrations')
(0,'sqlite_autoindex_continuum_schema_migrations_1',1,'u',0)

PRAGMA table_list
the two user tables must report expected column counts;
foundation_records wr=1, strict=0;
continuum_schema_migrations wr=0, strict=0
```

The structural PRAGMA tuples below are an independent second check after full
canonical DDL equality.

### Metadata validation

Rows are read exactly with:

```sql
SELECT version, name, checksum, applied_at
FROM continuum_schema_migrations
ORDER BY version
```

Exactly one row must exist. Validation order:

1. exact SQLite/Python types: `int, str, str, str` and `bool` rejected;
2. version exactly `1`;
3. version exists in the one-entry trusted registry;
4. exact migration name;
5. lowercase 64-hex checksum and exact trusted checksum;
6. `applied_at` exact ASCII UTC format
   `YYYY-MM-DDTHH:MM:SS.ffffffZ`, parseable as a real date/time.

Final `PRAGMA quick_check` must yield exactly one row `('ok',)`. Any other row,
extra row or backend failure is schema validation failure.

### Deterministic phase/error precedence

First failure wins; later cleanup cannot reclassify it. The closed order is:

```text
COMMON
1. persistent-lock acquisition/busy
2. sidecar recheck under flock
3. transaction begin/busy
4. sqlite_schema query failure
5. locked CLEAN/MANAGED/UNMANAGED classification

CLEAN BRANCH
6. empty-object precondition
7. pre-DDL quick_check
8. metadata CREATE backend failure
9. v1 CREATE backend failure
10. post-DDL complete canonical table/object structure
11. post-DDL exact PRAGMA structures
12. post-DDL metadata row count exactly zero
13. clock validation/formatting
14. metadata insert
15. full managed-v1 validation in the order below

MANAGED BRANCH / CLEAN FINAL VALIDATION
16. exact object set
17. metadata-table canonical DDL and PRAGMA structure
18. metadata row count
19. metadata row exact SQLite/Python types
20. version exactly 1 (`NEWER_SCHEMA` if greater, otherwise
    `UNKNOWN_MIGRATION`)
21. trusted-registry membership
22. exact migration name
23. checksum syntax and trusted checksum
24. applied_at syntax/calendar validity
25. foundation_records canonical DDL and PRAGMA structure
26. unexpected indexes/foreign keys/table flags
27. quick_check

TERMINAL
28. commit
29. post-commit full managed-v1 validation in order 16-27
30. lock release/close
```

Backend failure at a step wins over a value mismatch that cannot be observed
because of that failure. CLEAN post-DDL validation never invokes the one-row
metadata validator before proving the required zero-row intermediate state.

Migration failure rolls back its entire transaction. The version row is
inserted last inside the same transaction, so a partial schema cannot be
recorded as applied. Re-running after a rolled-back failure is deterministic.

Migration/schema reason codes:

```text
UNMANAGED_DATABASE
SCHEMA_OBJECT_MISMATCH
METADATA_SCHEMA_MISMATCH
METADATA_TYPE_MISMATCH
NEWER_SCHEMA
UNKNOWN_MIGRATION
MIGRATION_NAME_MISMATCH
CHECKSUM_MISMATCH
INVALID_APPLIED_AT
MIGRATION_APPLY_FAILED
SCHEMA_VALIDATION_FAILED
QUICK_CHECK_FAILED
```

Migrations are forward-only. Downgrade and backup/restore are outside Stage 3.
Applied migration v1 is immutable. Stage 3 does not add/apply v2; evolution
requires a future contract that defines exact v1→v2 schema and migration.

## 12. Concurrency model

- both constructors require `type(project_root) is type(Path())`; resolve the
  trusted root strictly and sanitize all resolution failures;
- `SQLiteConnection` requires exact `str` database path and accepts a
  `logging.Logger` subclass; `DatabaseManager` requires exact `DatabaseConfig`,
  a logger subclass, and callable clock when supplied;
- each object creates exactly one private `threading.RLock`, then records
  `threading.get_ident()` and `os.getpid()` after validation and before any
  side effect;
- every public method and property first acquires its own RLock, then checks PID,
  then thread ID, then lifecycle/input state. Violation raises
  `DatabaseConnectionError(THREAD_VIOLATION)` before backend access;
- PID mismatch takes precedence and raises
  `DatabaseConnectionError(PROCESS_VIOLATION)`;
- one manager owns exactly one connection;
- manager lock is always acquired before its connection lock; connection never
  calls manager, preventing lock inversion;
- the RLocks protect reentrant state checks but do not grant cross-thread use;
- connections/managers must not be shared across processes;
- after `fork`, PID mismatch raises `DatabaseConnectionError(PROCESS_VIOLATION)`;
- each process must create its own manager after process start;
- concurrent independent Stage-3 processes serialize every write and database
  initialization through the persistent lock inode and bounded kernel flock in
  Section 14, then through `BEGIN IMMEDIATE` and SQLite's busy timeout;
- timeout maps to sanitized `DATABASE_BUSY`; there is no automatic retry;
- the second initializer or writer rechecks sidecars only after acquiring the
  flock and re-reads schema state after `BEGIN IMMEDIATE`; it cannot apply v1
  twice;
- reads use SQLite's normal bounded read semantics and do not acquire the
  exclusive flock; all mutations exposed by this contract do acquire it;
- a same-UID program that bypasses this API and writes SQLite without the
  persistent flock is outside the supported cooperating-process boundary.

No async API, pool, worker or background thread is introduced.

## 13. Core lifecycle decision

`DatabaseManager` does not implement `RuntimeModule` in Stage 3.

Reason: Stage 1 RuntimeContext exposes only bootstrap runtime settings and the
approved Stage 2 loader is intentionally not wired into SystemCore. Adding a
runtime module would require modification of protected Stage 1 Core and would
conflate database foundation with application composition. Stage 3 proves its
own explicit initialize/close lifecycle. Future controller wiring requires a
separate reviewed integration task.

## 14. Secure path and file policy

Only the literal configured path `DATA/continuum.db` is accepted.

### Required POSIX capabilities

Before resolving/opening project input, require:

```text
integer flags: O_RDONLY, O_RDWR, O_CLOEXEC, O_NOFOLLOW, O_DIRECTORY,
               O_NONBLOCK, O_CREAT, O_EXCL
nonzero: O_CLOEXEC, O_NOFOLLOW, O_DIRECTORY, O_NONBLOCK, O_CREAT, O_EXCL
os.open in os.supports_dir_fd
callable: os.open, os.close, os.fstat, os.stat, os.lstat, os.fchmod,
          os.geteuid, os.unlink
os.stat in os.supports_dir_fd
os.stat in os.supports_follow_symlinks
os.unlink in os.supports_dir_fd
module fcntl available
callable fcntl.flock
integer fcntl constants: LOCK_EX, LOCK_NB, LOCK_UN
callable time.monotonic and time.sleep
```

Failure raises `DatabaseConfigurationError(UNSUPPORTED_SAFE_OPEN)` before any
database/DATA mutation. There is no unsafe fallback.

Root/preparation mapping and precedence are closed:

```text
1. unsupported capability -> UNSUPPORTED_SAFE_OPEN
2. Path.resolve RuntimeError / errno ELOOP -> SYMLINK_REJECTED
3. ENOENT -> ROOT_MISSING
4. ENOTDIR -> ROOT_NOT_DIRECTORY
5. EACCES/EPERM -> INVALID_PERMISSIONS
6. root fstat non-directory / wrong UID -> ROOT_NOT_DIRECTORY / INVALID_OWNER
7. DATA ENOENT -> DATA_DIRECTORY_MISSING
8. DATA non-directory/symlink/wrong UID -> NOT_DIRECTORY / SYMLINK_REJECTED /
   INVALID_OWNER
9. DATA mode other than exact 0775 or 0700 -> INVALID_PERMISSIONS
10. receipt identity change -> PATH_RACE_DETECTED
11. lock missing during ordinary open -> STORAGE_NOT_PREPARED
12. lock invalid type/UID/link/mode/size -> corresponding closed safety reason
13. other OSError -> PREPARATION_FAILED or OPEN_FAILED according to operation
```

All `Path.resolve`, OS and flock causes are chained programmatically but their
text/path is excluded from public messages, repr and logs. Preparation occurs
before live configuration activation/database initialization in the controller
task order. Ordinary root acquisition accepts DATA only at exact `0700`.

### Acquisition order and flags

1. Resolve trusted project root under the same trust boundary as Stage 2.
2. Open root with
   `O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_DIRECTORY` and verify directory/owner.
3. Open literal `DATA` relative to root with the same flags and verify directory,
   effective-UID ownership, link identity and controller-migrated exact `0700`.
4. Inspect `continuum.db`, `continuum.db-journal`, `continuum.db-wal` and
   `continuum.db-shm` with descriptor-relative `os.stat(...,
   follow_symlinks=False)` before SQLite access. A sidecar observed before
   flock is only an ambiguous observation: it may belong to a currently live
   cooperating writer and is not yet called stale or deleted.
5. If `continuum.db` exists, acquire it non-mutatingly with flags
   `O_RDWR|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK` without `O_CREAT` and without chmod.
   Fully validate regular type, UID, link count and exact `0600` before opening
   the pre-created persistent lock or performing filesystem/database mutation.
6. Open the required pre-created persistent literal `.continuum-db.lock`
   relative to DATA with `O_RDWR|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK` and no create,
   truncate or chmod flags. Missing lock maps to `STORAGE_NOT_PREPARED`.
   Validate regular file, effective UID, link count 1, exact `0600` and size
   exactly zero before locking. The lock file is never written or unlinked by
   ordinary database operation.
7. Acquire a kernel advisory lock with `fcntl.flock(fd, LOCK_EX|LOCK_NB)`.
   Try immediately, then after each `EACCES/EAGAIN` wait `0.010` seconds capped
   to the remaining deadline. Deadline is `time.monotonic()` at first attempt
   plus exactly `5.0` seconds. `EINTR` retries without sleeping but still checks
   deadline. On deadline raise `DatabaseBusyError(current_operation)`, where
   current operation is the invoking closed public operation (`open`,
   `initialize`, `begin` or `insert_record`). Other errors
   map to `DatabaseConnectionError(LOCK_FAILED)`. The fd remains open and the
   inode is revalidated after flock by comparing `fstat(lock_fd)` with
   descriptor-relative non-following stat of literal `.continuum-db.lock`;
   mismatch maps to `PATH_RACE_DETECTED` before database creation/connect.
8. Under the held flock, re-stat all sidecars and database entry. An existing
   database must still match the already validated auxiliary descriptor. If it
   was absent, it must still be absent before creation. A sidecar still present
   after the bounded exclusive flock has been acquired is stale/unresolved
   within the cooperating-process model and maps to `RECOVERY_REQUIRED` before
   `sqlite3.connect`; all bytes remain untouched. If another cooperating writer
   is live, its flock prevents reaching this classification and the caller
   waits or receives `DATABASE_BUSY` instead.
9. New database acquisition flags:
   `O_RDWR|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK`, requested mode
   `0600`; only this newly created descriptor receives `fchmod(0600)`.
10. `fstat` must prove regular file, effective UID, link count 1 and exact mode
   `0600`. Directory/FIFO/socket/device/symlink/hardlink fails before
   `sqlite3.connect`. `O_NONBLOCK` prevents a malicious FIFO open from blocking.
11. Capture `(st_dev, st_ino)` from the auxiliary descriptor and compare it to
   descriptor-relative non-following stat of literal `continuum.db` immediately
   before connect.
12. Connect SQLite to the resolved literal approved pathname.
13. Immediately query `PRAGMA database_list`; it must contain exactly main with
    the expected canonical pathname and no attached database. Re-stat literal
    `continuum.db` without following symlinks and compare device/inode to the
    retained auxiliary descriptor.
14. Close the auxiliary database fd immediately after the successful
    post-connect path/identity comparison. It is not retained during PRAGMAs or
    transactions.
15. Only after auxiliary close may PRAGMAs, `BEGIN IMMEDIATE`, recovery or schema
    mutation occur.

For an existing file, there is no `chmod`, truncate, create, unlink, PRAGMA or
SQLite connection before all directory/file ownership, type, mode, link count,
sidecar and pre-connect identity checks succeed. For a new file, the only
pre-validation mutations are its exclusive creation and new-file-only fchmod.

### Honest inode/race boundary

Python's sqlite3 API does not expose `fstat` for SQLite's internal main-file
descriptor. `PRAGMA database_list` proves SQLite's reported pathname, not its
internal inode. Therefore the algorithm does not claim direct inode equality
with SQLite's private descriptor. It proves that the trusted auxiliary inode is
bound to the approved directory entry immediately before and after connect,
while DATA is owner-only `0700` and initialization is serialized by a validated
persistent inode plus kernel `flock`.

A privileged or same-UID actor capable of racing DATA remains outside this
local trust boundary. Any observed pathname/identity change fails closed.

### Auxiliary descriptor / SQLite lifecycle

| Phase | Persistent lock fd/flock | Auxiliary db fd | sqlite connection | Permitted mutation |
|---|---|---|---|---|
| before acquisition | absent | absent | absent | none |
| existing file preliminary validation | absent | open/owned identity | absent | none |
| flock acquisition | required existing file open, validated, locked | existing fd or absent-new-db branch | absent | none |
| file validated/created | open+locked | open/owned identity | absent | new-db create/fchmod only |
| SQLite connected, pre-check | open+locked | retained open | open | none |
| post-connect identity accepted | open+locked | close immediately | open | none |
| PRAGMA/schema initialization | open+locked | absent | open | PRAGMAs/transaction |
| manager initialized | unlock then close; persistent file remains | absent | open | manager transactions |
| initialization rollback uncertain | retained open+locked | absent or retained if its earlier close failed | open with active/uncertain flag | rollback retry or SQLite close only; no unlink/unlock |
| initialization failure, cleanup retryable | retained open+locked | close before artifact deletion if still open | rollback then close | no unlink until all close gates pass |
| initialization failure, cleanup terminal | unlock then close | absent | absent | eligible owned-artifact cleanup already complete |
| manager close | absent | absent | close exactly once | SQLite rollback only through transaction owner |

Close order on initialization failure is transaction rollback, SQLite
connection, auxiliary fd if still open, eligible owned-artifact cleanup,
`flock(LOCK_UN)`, then lock fd. A descriptor successfully closed is never
closed again. A failed close retains its handle/state for the explicit retry
rules below; therefore “attempt exactly once” means once per cleanup pass, not
discarding a possibly-live handle. Kernel lock release on process crash follows
fd/process teardown; the persistent lock file is created only by controller
preparation and never unlinked during ordinary database operation.

### Partial-created database and sidecar ownership

The initializer records whether the database was created by this attempt and
records pre-existing sidecar absence while holding its kernel flock.

On failure before successful initialization, unlink eligibility is conjunctive.
The main file or an attempt-owned sidecar may be unlinked only when all of the
following are true:

1. initialization is terminally failed and will not continue;
2. `schema_commit_succeeded` is false;
3. no transaction is active/uncertain, and an owned transaction either never
   began, rollback returned successfully, or successful SQLite close supplied
   the terminal rollback guarantee;
4. SQLite close returned successfully and the implementation has cleared the
   backend handle;
5. auxiliary-database-fd close returned successfully and that fd is absent;
6. this attempt still holds the same validated exclusive flock;
7. the artifact was created by this attempt, did not pre-exist, has an allowed
   literal name, and its non-following device/inode/type/effective-UID/link/mode
   still match the recorded owned identity.

Failure of any gate prohibits all unlink of the main file and sidecars in that
cleanup pass. A pre-existing database or sidecar, mismatched inode, symlink,
special file, unknown artifact and controller-prepared lock are never deleted
by ordinary operation. Eligible deletion order is main database, journal, WAL,
SHM; absent artifacts are successful no-ops and do not create tuple entries.
Unlink failure records the exact operation, retains remaining artifacts, and
continues only with lock release/close. Cleanup uncertainty records
`PARTIAL_ARTIFACT_RETAINED` and STOPs automatic initialization.

If SQLite close fails during failed initialization, no artifact is unlinked,
the SQLite handle and lock fd/flock are retained, and the manager enters exact
state `INITIALIZATION_CLEANUP_PENDING` with `is_initialized=False` and
`is_open=True`. Every operation except `close()` raises
`DatabaseConnectionError(CLOSE_FAILED_STATE)`. If rollback was already certain,
`close()` retries SQLite close only. When close succeeds it closes any
still-owned auxiliary fd, reevaluates the seven gates, performs eligible
artifact cleanup, unlocks/closes the lock, and transitions to `CLOSED`. Another
close failure keeps the same state and flock. A process crash causes kernel
descriptor/flock release but leaves artifacts for the next manual recovery
decision; it never implies successful rollback cleanup.

If auxiliary-fd close fails after SQLite close, no artifact is unlinked. The
auxiliary fd and flock are retained in `INITIALIZATION_CLEANUP_PENDING` and
`close()` retries that fd close before reevaluating eligibility. If rollback
failed, initialization instead enters `ROLLBACK_UNCERTAIN_POISONED`: it retains
the active/uncertain transaction flag, SQLite handle and flock and runs the
Section 9 poisoned `close()` order. Automatic unlink remains prohibited until
a retry rollback succeeds or SQLite close succeeds and therefore guarantees
rollback. A successful terminal rollback-by-close may then satisfy gates 3-4;
a failed close retains poison and flock. Once transaction certainty and all
handle closes succeed, eligible cleanup may run under the still-held flock,
then the flock is released and manager becomes `CLOSED`. Any ineligible or
uncertain artifact is retained for manual inspection.

Stage 3 uses DELETE journal mode and prohibits WAL. A clean committed/rolled
back close must leave no Stage-3-created journal. Tests never target production
`DATA/continuum.db`; all creation/cleanup occurs in isolated project fixtures.

Journal/recovery decision:

```text
automatic recovery: NOT IMPLEMENTED
sidecar before flock: LIVE_OR_STALE_AMBIGUOUS; acquire/wait for flock
sidecar still present after flock: RECOVERY_REQUIRED and manual STOP
```

Every Stage-3 write owns the same flock, so a live cooperating writer prevents
the observer from acquiring it. The manager does not connect SQLite when a
sidecar remains after flock, because connect could perform recovery mutation
before Stage 3 proves recovery intent. It logs only the closed reason code. A
future recovery/backup contract must inspect and recover such state. Stage 3
never deletes pre-existing sidecars. A noncooperating same-UID SQLite writer is
outside scope; observed backend busy/corruption still maps closed and never
authorizes deletion.

### Terminal initialization result and cleanup aggregation

`schema_commit_succeeded` changes to `True` only after SQLite `COMMIT` returns
successfully. Once true, initialization cleanup never deletes the main database
or any schema artifact, even if post-commit validation or lock release fails.

On primary failure, one cleanup pass uses this fixed order:

```text
1. rollback, only if this initializer owns an active uncommitted transaction
2. sqlite connection close
3. auxiliary database fd close, if not already closed
4. owned new-file/sidecar cleanup, only when all seven unlink gates pass
5. fcntl.flock(lock_fd, LOCK_UN), only if this attempt acquired it
6. lock fd close
```

A rollback failure immediately marks the transaction uncertain/poisoned before
step 2. Step 2 is nevertheless attempted once in the same initialization
cleanup pass while flock remains held. Successful SQLite close is the terminal
rollback guarantee, clears poison, and allows later gates; failed close retains
the poisoned handle/flock for public `close()` retry. No unlock/lock-close or
unlink step may run while uncertainty remains.

Every applicable operation is attempted at most once in that pass. Failures are
deduplicated by operation and appended as immutable `CleanupFailure` objects in
the closed order defined in Section 7. The first primary is never replaced or
duplicated. Later safe cleanup steps continue except that a SQLite or auxiliary
close failure suppresses all unlinks and retains flock/fd for `close()` retry;
it is not safe to continue to lock release in that pass. The public result is
exactly one
`DatabaseInitializationError(primary_error, tuple(cleanup_failures),
schema_commit_succeeded)` chained from the primary error's cause when present,
otherwise from the primary error. If there is no prior primary error but unlock
or close fails after successful schema initialization, the primary is
`DatabaseConnectionError(LOCK_RELEASE_FAILED)` and
`schema_commit_succeeded=True`; committed schema is never deleted. If explicit
unlock fails, lock-fd close is attempted once because a successful close is the
kernel release mechanism. If lock-fd close fails, the fd/state is retained and
the state is exactly `LOCK_RELEASE_UNCONFIRMED`; it conservatively treats the
flock as held, permits only `close()`, and retries unlock then fd close once in
each later cleanup pass. No rollback/unlink is claimed. If explicit unlock
succeeded but fd close failed, the state is `LOCK_FD_CLOSE_PENDING`: no flock
is claimed held, the fd remains observable, and `close()` retries fd close only.
Successful fd close is the terminal kernel guarantee that any remaining flock
is released. Preparation cleanup uses the same primary/dedup rule and its
preparation-only operations at the end of the closed vocabulary.

When the initialization primary is already a `TransactionError` whose
`rollback_error` records the first failed rollback (including commit-fail plus
rollback-fail), that failure is not duplicated as a `transaction_rollback`
cleanup entry. Retry rollback failures remain covered by the stored rollback
field/closed reason and are not appended again. When a non-transaction primary
first encounters rollback failure during initialization cleanup, exactly one
`transaction_rollback/ROLLBACK_FAILED` entry records that first cause; later
retry causes never replace or duplicate it. SQLite/auxiliary/lock cleanup
failures then append once in the global order.

Production database creation is not performed by tests. Tests use a complete
isolated project fixture beneath `tempfile.TemporaryDirectory`.

## 15. Error vocabulary and mapping

Closed reason codes:

```text
INVALID_CONFIGURATION
UNSUPPORTED_SAFE_OPEN
ROOT_MISSING
ROOT_NOT_DIRECTORY
DATA_DIRECTORY_MISSING
NOT_DIRECTORY
STORAGE_NOT_PREPARED
RECEIPT_MISMATCH
PREPARATION_FAILED
UNSAFE_PATH
SYMLINK_REJECTED
NOT_REGULAR_FILE
INVALID_OWNER
INVALID_PERMISSIONS
HARDLINK_REJECTED
PATH_RACE_DETECTED
RECOVERY_REQUIRED
PARTIAL_ARTIFACT_RETAINED
OPEN_FAILED
CLOSE_FAILED
CLOSE_FAILED_STATE
LOCK_FAILED
LOCK_RELEASE_FAILED
PRAGMA_REJECTED
HEALTH_CHECK_FAILED
DATABASE_CORRUPT
CLOSED
ACTIVE_TRANSACTION
THREAD_VIOLATION
PROCESS_VIOLATION
DATABASE_BUSY
BEGIN_FAILED
NESTED_TRANSACTION
COMMIT_FAILED
ROLLBACK_FAILED
ROLLBACK_UNCERTAIN
UNMANAGED_DATABASE
SCHEMA_OBJECT_MISMATCH
METADATA_SCHEMA_MISMATCH
METADATA_TYPE_MISMATCH
NEWER_SCHEMA
UNKNOWN_MIGRATION
MIGRATION_NAME_MISMATCH
CHECKSUM_MISMATCH
INVALID_APPLIED_AT
INVALID_CLOCK
MIGRATION_APPLY_FAILED
SCHEMA_VALIDATION_FAILED
QUICK_CHECK_FAILED
NOT_INITIALIZED
INVALID_RECORD
DUPLICATE_RECORD
READ_FAILED
WRITE_FAILED
INTEGRITY_FAILED
CORRUPT_RECORD
```

Closed public `operation` values are exactly:

```text
prepare_storage
rollback_storage
open
health_check
begin
commit
rollback
initialize
insert_record
get_record
close
```

Closed model validation fields are exactly `key` and `value`. Migration
versions are trusted registry integers only. No identifier is derived from a
record key, SQL, path, SQLite message or configuration value.

Mapping:

- `sqlite3.IntegrityError` duplicate primary key →
  `RecordAlreadyExistsError()` with no key attribute/message content;
- other `sqlite3.IntegrityError` →
  `DatabaseStorageError(operation, INTEGRITY_FAILED)`;
- busy/locked operational error code → `DATABASE_BUSY`;
- other open errors → `DatabaseConnectionError(OPEN_FAILED)`;
- mutation/read operational errors → `DatabaseStorageError` with
  `WRITE_FAILED`/`READ_FAILED`;
- migration backend errors → `MigrationError(version,
  MIGRATION_APPLY_FAILED)`.

All `OSError` mapping uses exception type/`errno`, never localized text:

```text
ENOENT existing-file lookup -> OPEN_FAILED (unless new-file branch)
ELOOP -> SYMLINK_REJECTED
ENOTDIR, EISDIR, ENXIO -> NOT_REGULAR_FILE
EEXIST during controller preparation's exclusive lock creation -> reopen the
now-existing literal, validate it, then attempt flock; ordinary open never
uses O_CREAT for the lock
EACCES, EPERM -> INVALID_PERMISSIONS
other acquisition OSError -> OPEN_FAILED
sqlite SQLITE_BUSY/SQLITE_LOCKED -> DATABASE_BUSY
```

Schema errors use the deterministic precedence in Section 11. Transaction
errors take precedence over schema inspection errors because schema inspection
cannot begin without the lock.

### Exhaustive public operation mapping

All invalid exact input types raise `TypeError` before any state/backend access,
except validly typed but disallowed config/path/model values, which use the
sanitized domain errors below.

| Public operation | Invalid state/input | SQLite/OS result | Public outcome |
|---|---|---|---|
| `prepare_database_storage()` | wrong root type | n/a | `TypeError` |
| `prepare_database_storage()` | root/DATA/capability/lock failure | OS/flock | `DatabasePreparationError(exact Section 14 reason, cause, cleanup)` |
| `rollback_database_storage()` | wrong root/receipt type | n/a | `TypeError` |
| `rollback_database_storage()` | identity/state proof fails | OS/flock | `DatabasePreparationError(RECEIPT_MISMATCH or exact safety reason, cause, cleanup)`; no mutation |
| `FoundationRecord(...)` | bad key/value type | n/a | `FoundationRecordValidationError(field, INVALID_TYPE)` |
| `FoundationRecord(...)` | key syntax/value size | n/a | `INVALID_KEY` / `VALUE_TOO_LARGE` |
| connection constructor | wrong root/path/logger | n/a | `TypeError` |
| connection constructor | nonliteral/unsafe path | n/a | `DatabaseConfigurationError(INVALID_CONFIGURATION)` / `UnsafeDatabasePathError(UNSAFE_PATH)` |
| connection `is_open`/`database_path` | PID/thread violation | n/a | PROCESS before THREAD violation |
| connection `is_open`/`database_path` | valid owner | n/a | current bool / approved resolved Path, no backend call |
| `open()` | PID/thread violation | n/a | PROCESS before THREAD violation |
| `open()` | already open/tx | n/a | no-op |
| `open()` | capability/path/metadata failure | OS mapping | exact Section 14/15 error |
| `open()` | SQLite busy/locked | SQLite code/name | `DatabaseBusyError(open)` |
| `open()` | corrupt/not-a-database during PRAGMA | SQLite code/name | `DatabaseConnectionError(DATABASE_CORRUPT, cause, cleanup)` |
| `open()` | other sqlite error | SQLite | `DatabaseConnectionError(OPEN_FAILED, cause, cleanup)` |
| `close()` | closed | n/a | no-op |
| `close()` | active tx | n/a | `TransactionError(ACTIVE_TRANSACTION)`, unchanged |
| `close()` | sqlite close failure | SQLite | `DatabaseConnectionError(CLOSE_FAILED, cause)`; state `CLOSE_FAILED_OPEN`, `is_open=True` |
| any non-close operation | `CLOSE_FAILED_OPEN` | n/a | `DatabaseConnectionError(CLOSE_FAILED_STATE)` |
| `health_check()` | closed | n/a | `DatabaseClosedError()` |
| `health_check()` | busy/locked | SQLite | `DatabaseBusyError(health_check)` |
| `health_check()` | corrupt/not-a-database | SQLite | `DatabaseConnectionError(DATABASE_CORRUPT)` |
| `health_check()` | unexpected row | n/a | `DatabaseConnectionError(HEALTH_CHECK_FAILED)` |
| `health_check()` | other sqlite | SQLite | `DatabaseConnectionError(HEALTH_CHECK_FAILED, cause)` |
| `transaction()` enter | closed | n/a | `DatabaseClosedError()` |
| `transaction()` enter | active tx | n/a | `NestedTransactionError()` |
| begin | busy/locked | SQLite | `DatabaseBusyError(begin)` |
| begin | other sqlite | SQLite | `TransactionError(BEGIN_FAILED, cause)` |
| commit | busy/locked | SQLite | rollback attempt then `TransactionError(COMMIT_FAILED, cause, rollback_error)` |
| commit | other sqlite | SQLite | same commit mapping |
| exception/BaseException exit | rollback succeeds | n/a | propagate original unchanged |
| rollback | sqlite failure | SQLite | `TransactionError(ROLLBACK_FAILED, original, rollback_failure)` |
| any method except `close()` | rollback-uncertain poisoned | n/a | separate `TransactionError(ROLLBACK_UNCERTAIN, stored_original_error)` chained from stored original; stored fields unchanged; read-only state properties remain observable |
| poisoned `close()` rollback retry | succeeds | SQLite | clear uncertainty; SQLite close and terminal cleanup in exact Section 9 order |
| poisoned `close()` rollback retry | fails, SQLite close succeeds | SQLite | close guarantees rollback; clear uncertainty, preserve first rollback failure, finish cleanup/close |
| poisoned `close()` rollback retry | fails, SQLite close fails | SQLite | retain SQLite handle+flock+poison; preserved `TransactionError` with one deduplicated `sqlite_close/CLOSE_FAILED` cleanup entry |
| transaction terminal lock cleanup | unlock/close failure | OS | `TransactionError(LOCK_RELEASE_FAILED, original outcome cause, rollback_error, ordered cleanup_errors)`; `CLOSE_FAILED_OPEN` |
| manager constructor | wrong root/config/logger/clock type | n/a | `TypeError` |
| manager constructor | disabled/wrong driver/path | n/a | `DatabaseConfigurationError(INVALID_CONFIGURATION)` |
| manager `is_initialized`/`is_open` | PID/thread violation | n/a | PROCESS before THREAD violation |
| manager `is_initialized`/`is_open` | valid owner | n/a | current booleans; `is_open` delegates connection when present |
| `initialize()` | already initialized | n/a | no-op |
| `initialize()` | connection/lock/schema/migration failure | mapped primary | `DatabaseInitializationError(primary, cleanup_errors, committed_flag)` |
| `initialize()` | clock raises/invalid | n/a | primary `MigrationError(1, INVALID_CLOCK, cause)` wrapped as above |
| `initialize()` | manager cleanup pending | n/a | `DatabaseConnectionError(CLOSE_FAILED_STATE)` |
| `initialize()` | manager rollback-uncertain poisoned | n/a | separate `TransactionError(ROLLBACK_UNCERTAIN)` gate error; stored `DatabaseInitializationError` remains unchanged when initialization owns the primary |
| schema query during initialize | busy/locked | SQLite | primary `DatabaseBusyError(initialize)` wrapped |
| schema query during initialize | corrupt/not-a-database | SQLite | primary `SchemaCompatibilityError(DATABASE_CORRUPT, cause)` wrapped |
| schema/metadata row mismatch | validated data | n/a | primary exact Section 11 `SchemaCompatibilityError` wrapped |
| migration statement/metadata insert | integrity/other sqlite | SQLite | primary `MigrationError(1, MIGRATION_APPLY_FAILED, cause)` wrapped |
| `close()` manager | closed | n/a | no-op; flags false |
| `close()` manager | owned connection close fails | SQLite | `DatabaseConnectionError(CLOSE_FAILED)`; initialized false, `is_open=True`, close retry allowed |
| manager operation except close | cleanup pending | n/a | `DatabaseConnectionError(CLOSE_FAILED_STATE)` |
| manager method except close | rollback-uncertain poisoned | n/a | separate `TransactionError(ROLLBACK_UNCERTAIN)` gate error; stored original transaction/initialization error and state unchanged |
| `schema_version()` | not initialized | n/a | `DatabaseNotInitializedError()` |
| `schema_version()` | initialized | n/a | cached exact integer `1`, no SQL |
| `insert_record()` | wrong type | n/a | `TypeError` |
| `insert_record()` | not initialized | n/a | `DatabaseNotInitializedError()` before record access |
| `insert_record()` | duplicate | IntegrityError code | `RecordAlreadyExistsError()` |
| `insert_record()` | other constraint | IntegrityError | `DatabaseStorageError(insert_record, INTEGRITY_FAILED, cause)` |
| `insert_record()` | busy/locked | SQLite | `DatabaseBusyError(insert_record)` |
| `insert_record()` | corrupt/not-a-database | SQLite | `DatabaseStorageError(insert_record, DATABASE_CORRUPT, cause)` |
| `insert_record()` | other sqlite | SQLite | `DatabaseStorageError(insert_record, WRITE_FAILED, cause)` |
| `get_record()` | not initialized | n/a | `DatabaseNotInitializedError()` before key validation |
| `get_record()` | non-str/bad key syntax | n/a | `TypeError` / sanitized `FoundationRecordValidationError(key, INVALID_KEY)` |
| `get_record()` | no row | n/a | `None` |
| `get_record()` | corrupt row type/value | row validation | `DatabaseStorageError(get_record, CORRUPT_RECORD)` |
| `get_record()` | busy/locked | SQLite | `DatabaseBusyError(get_record)` |
| `get_record()` | corrupt database | SQLite | `DatabaseStorageError(get_record, DATABASE_CORRUPT, cause)` |
| `get_record()` | other sqlite | SQLite | `DatabaseStorageError(get_record, READ_FAILED, cause)` |
| manager/connection `__enter__` | initialize/open error | mapped | propagate mapped error |
| manager/connection `__exit__` | no active tx | close mapping | return `False` after successful close |

SQLite classification uses `sqlite_errorcode`/`sqlite_errorname` and known
stdlib constants, never message text. `SQLITE_BUSY` and `SQLITE_LOCKED` families
map to busy; `SQLITE_CORRUPT` and `SQLITE_NOTADB` families map to
`DATABASE_CORRUPT`; constraint subclasses use `sqlite3.IntegrityError`; all
others follow the operation row above. Original SQLite exceptions are chained.

Logging emits the operation's closed failure event/reason only after the public
exception is selected. It never logs cleanup causes, original exception text,
record data or key. If cleanup also fails, the terminal exception retains the
primary error plus ordered `CleanupFailure` objects in actual cleanup order;
cleanup never replaces the primary classification.

Original exceptions are retained in privileged diagnostic attributes and
chaining. Public exception messages, contract-defined `str`/`repr`, and logs
contain only closed operation/reason identifiers. No raw SQL, parameters,
record keys/values, path, or original exception string/repr is emitted through
those normal presentation channels. A caller deliberately reading `.cause`,
`.__cause__` or a cleanup cause may see backend detail and must treat it as
sensitive diagnostic data.

## 16. SQL and data safety

- all record values use DB-API `?` parameters;
- keys/values are never interpolated into SQL;
- identifiers and migration SQL come only from immutable source constants;
- no caller-controlled SQL surface exists;
- `FoundationRecord` validation happens before transaction entry;
- SQLite constraints provide a second validation boundary;
- bytes are stored/retrieved as BLOB with exact byte equality;
- text factory remains the sqlite3 default for trusted metadata;
- extension loading is never enabled;
- no `ATTACH`, URI, virtual table, user-defined function or callback is used;
- `PRAGMA query_only` is not used because manager requires writes;
- full encryption, authorization and audit systems remain future scope and are
  not claimed.

## 17. Logging contract

Default logger:

```text
continuum.database
```

Injected logger accepts `logging.Logger` subclasses. Code uses normal logging
methods and never configures root, handlers or levels.

Closed events:

```text
database.open_begin
database.open_success
database.open_failed
database.storage_prepare_begin
database.storage_prepare_success
database.storage_prepare_failed
database.storage_rollback
database.close
database.transaction_begin
database.transaction_commit
database.transaction_rollback
database.migration_begin
database.migration_applied
database.migration_failed
database.schema_validated
database.record_inserted
database.record_read
database.operation_failed
```

Allowed structured fields:

```text
event
operation
reason_code
migration_version
schema_version
duration_ms
```

Forbidden log content:

- absolute/relative database path;
- configuration objects;
- SQL text;
- record key or value;
- query parameters;
- exception string/repr;
- environment, credentials or secrets;
- thread/process identifiers.

## 18. Persistence proof

The mandatory black-box proof uses two independent instances:

```text
fixture project + active config
→ manager A initialize
→ insert FoundationRecord("persistence-proof", fixed bytes)
→ manager A close
→ assert A connection closed
→ construct new manager B from newly loaded configuration
→ manager B initialize
→ read same key and compare exact immutable record/value bytes
→ verify schema_version == 1
→ manager B close
→ assert no open handle/transaction/sidecar
```

The test must not retain or reuse manager A's sqlite connection. A subprocess
variant additionally opens the database in a fresh Python process and reads the
record, proving process-independent committed persistence.

## 19. Test matrix

New tests:

```text
TESTS/test_database_connection.py
TESTS/test_database_manager.py
TESTS/test_database_migrations.py
TESTS/test_database_persistence.py
TESTS/test_stage3_transition.py        controller-owned
```

Configuration migration:

1. active true/sqlite3 config loads into new typed `DatabaseConfig`;
2. false, null, other driver, changed path and extra keys fail closed;
3. model gate remains false/null;
4. all Stage 2 safe-open/parser/note/path guarantees still pass;
5. historical Stage 0–2 artifact hashes remain unchanged;
6. historical former disabled-gate evidence remains truthful;
7. live tests no longer assert the database is deferred.
8. immutable Stage 2 artifacts remain pinned to these current hashes:

```text
STAGE_2_CONTROLLED_CONFIGURATION_CONTRACT.md
  c2168141f93e4231f219b0b08a1ce7851c8eaa292d7b9ac5201bcc516481a810
02_STAGE_2_COMPLETION_RESULT_PACKAGE.json
  19e73495d9782840707c48f1f0d0f9c7b973bc623c7c3ff4c6b22026f6389d70
02_STAGE_2_COMPLETION_WORKING_HANDOFF.json
  496b0fc81d4ce8ca847fa56fa24b99d4afea7fcce6a0509d2781ca5c9b226c7b
```

9. the Stage 3 pre-migration baseline pins:

```text
CONFIG/database_config.json
  cc2ce6d4ba106c6453c6213c70fed284a5a2fb3b00f79279820f016cfbc18beb
CORE/configuration_loader.py
  9412a80a4ef22b689f0318db341c514641e490292871510f1215e6f07d97f9f7
TESTS/test_configuration_system.py
  82992d288628a8e23ea8086a74cc0cd0f227237ec0b782406df0854cb5febaab
TESTS/test_project_foundation.py
  185324f605a3563d900ae2a30565b1164dca482a97fbd42316ea4c492c6b20ec
DATA metadata
  type=directory owner_uid=1000 group_gid=1000 mode=0775
```

The hashes in item 9 are historical pre-migration evidence, not post-migration
expectations. A separate live Stage 3 test asserts the new active configuration,
new loader contract and DATA mode `0700`. Historical files must never import or
assert mutable live config state.

Connection and security:

10. construction has no side effect;
11. controller-only `prepare_database_storage()` performs controlled DATA
    `0775 -> 0700`, persistent-lock preparation, immutable receipt and exact
    API rollback; ordinary open/initialize never chmod DATA or create lock;
12. secure new file creation mode/owner/link count;
13. existing valid file receives no chmod/mutation before full validation;
14. symlink, directory, FIFO, socket, device, hardlink rejected without block;
15. exact POSIX capability and flag/dir_fd tests; missing capability fails first;
16. DATA symlink/unsafe ownership/writable-by-others rejected;
17. controller preparation lock creation plus ordinary reopen, inode validation,
    bounded flock contention, explicit unlock/close and crash-release proof;
18. sidecar observed before flock is not classified stale; live cooperating
    writer produces wait/busy, while persistence after acquired flock causes
    recovery-required and leaves bytes untouched;
19. simulated before/after-connect replacement race rejected with honest
    pathname/inode assertions only;
20. exact auxiliary-fd/SQLite lifecycle and close order on every failure;
21. partial-created DB/sidecars cleaned only when owned; mismatch retained and
    reported;
22. exact PRAGMA database_list and PRAGMAs validated;
23. open/open and close/close idempotence;
24. reopen after close and observable manager `is_open`;
25. use after close;
26. health check;
27. context manager and BaseException behavior;
28. no raw connection/cursor/execute public API;
29. no path, SQL, key, data or original-exception leakage in normal error
    messages, contract `str`/`repr` or logs; privileged cause access is explicit;
30. root logger and handlers unchanged.

Transactions:

31. normal commit survives reopen;
32. `Exception`, `KeyboardInterrupt`, `SystemExit` and `GeneratorExit` rollback;
33. successful rollback propagates original BaseException unchanged;
34. nested transaction rejected before SQL;
35. public close during transaction raises ACTIVE_TRANSACTION without mutation;
36. full connection state table including mis-nested connection exit;
37. begin failure; commit failure plus successful rollback; commit failure plus
    rollback failure; and caller-BaseException rollback failure all exercise
    the exact poisoned cleanup-only lifecycle and public rejection table;
38. the first caller/commit primary, first rollback error and ordered cleanup
    errors remain separately accessible, immutable, deduplicated and unchanged
    across repeated failing `close()` passes;
39. active/uncertain flags and flock are retained after rollback failure;
    within poisoned recovery, rollback-retry success or SQLite-close success
    are the only certainty paths, while rollback-retry plus SQLite-close failure
    retains poison; successful phases are never repeated and terminal close is
    proven;
40. parameterization defeats injection-shaped key/value input.

Migrations:

41. clean v1 initialization;
42. classification and re-read occur after `BEGIN IMMEDIATE` only;
43. exact allowed sqlite_schema object set and structural PRAGMA tuples;
44. metadata types, contiguous versions, name, checksum, applied_at validation;
45. deterministic schema error precedence;
46. repeat initialize/reopen does not reapply;
47. explicit registry order;
48. zero/extra metadata rows, unknown/non-1 and newer schema;
49. empty file accepted as locked CLEAN; unmanaged objects rejected;
50. migration statement failure atomicity and no version row on rollback;
51. concurrent independent initialization re-reads under lock and does not
    double apply;
52. quick_check and post-commit validation;
53. no dynamic migration discovery.

Manager/model/persistence:

54. every valid/invalid key boundary;
55. zero-byte and 1 MiB values accepted; larger rejected;
56. frozen/slotted detached record;
57. insert/read/none result;
58. duplicate error has no key attribute/message leakage;
59. operation before init/after close;
60. initialize and close idempotence;
61. failure leaves `is_initialized=False`; `is_open=False` after successful
    cleanup, while injected close failure leaves observable `is_open=True` and
    permits close retry;
62. close/reopen proof with distinct manager;
63. subprocess persistence proof;
64. database bytes change only through explicit operations;
65. no production `DATA/continuum.db` created by tests.

Concurrency/lifecycle/regression:

66. same-thread enforcement;
67. cross-thread and post-fork rejection;
68. independent process busy timeout mapping;
69. no async/pool/background worker;
70. no future-domain imports/tables/files;
71. `RuntimeSettings` and `SystemCore` regression;
72. `main.py --status` regression;
73. build-control state unchanged by database operations;
74. full existing suite and post-controller-update suite.

All waits are bounded. Tests must close managers/descriptors in `finally` and
must not rely on garbage collection.

Additional mandatory v1.4 tests:

75. persistent lock inode survives sequential initializers and is never
    unlinked by normal operation;
76. a subprocess holds flock, a second process times out at the bounded
    monotonic deadline, then succeeds after holder crash/exit without lock-file
    deletion;
77. `EINTR`, `EACCES/EAGAIN`, timeout, other flock error, explicit unlock error
    and fd-close error mappings;
78. auxiliary database fd is closed immediately after post-connect identity
    validation and before the first PRAGMA/BEGIN, proven by ordered mocks;
79. independent-process initialization re-reads schema only after both flock
    and `BEGIN IMMEDIATE`;
80. CLEAN applies exact v1; MANAGED accepts exact v1 only; zero/extra/other
    metadata rows and future v2 are rejected without mutation;
81. full canonical DDL equality rejects comments, suffixes, reordered/extra
    clauses, quotes and fragment spoofing while accepting SQLite's exact stored
    form;
82. every row of the exhaustive public-operation mapping is exercised,
    including SQLite extended error codes and corrupt row types;
83. reason/operation/log vocabularies remain closed and no record key leaks via
    normal exception attributes, messages, contract `str`/`repr` or logs;
    diagnostic cause traversal is explicitly outside that presentation claim;
84. constructor precedence, RLock ordering, root normalization, PID-before-
    thread checks and property checks;
85. pre-migration DATA `0775` acquisition, identity-preserving descriptor chmod
    to `0700`, and exact rollback without recursion;
86. pre-flock sidecar/live-writer ambiguity, writer-held flock wait/busy, and
    post-flock persistent journal/WAL/SHM manual `RECOVERY_REQUIRED`; no SQLite
    connect/mutation and exact byte preservation;
87. primary initialization failure plus every cleanup failure combination,
    ordered aggregation and continued best-effort cleanup;
88. committed-schema plus post-commit/lock cleanup failure retains database,
    sets `schema_commit_succeeded=True`, and does not claim rollback;
89. default aware-UTC clock, injected exact timestamp, naive/non-UTC/wrong-type/
    raising clock, one-call guarantee and six-digit microseconds;
90. persistent lock rollback removes it only under controller rollback when the
    pre-stage baseline proves absence, inode matches, it is unlocked, and no
    database process remains.
91. SQLite-close failure and auxiliary-close failure during initialization
    prohibit every unlink, retain retryable state and exact flock ownership,
    and a later `close()` retries in order without double-close/double-stop.
92. rollback failure makes artifacts ineligible while uncertainty remains;
    successful rollback retry or successful SQLite close is required before
    reevaluating unlink gates, while committed schema is never deleted.
93. cleanup tuple operation vocabulary, exact ordering, per-pass deduplication,
    primary nonreplacement/nonduplication and sanitized `str`/`repr`; deliberate
    cause traversal is tested only as privileged diagnostic access.
94. CLEAN precondition, post-DDL zero-row structure, metadata insertion and full
    managed validation are independently fault-injected with exact precedence.
95. controller preparation root/DATA/lock acquisition maps every closed failure
    in order, returns the exact receipt, supports already-prepared idempotency,
    and rollback rejects stale/foreign receipts without mutation.

## 20. Dependency DAG and implementation order

```text
approved Stage 3 contract
        ↓
baseline receipts/hashes + controller authorization
        ↓
DATABASE/migrations/v0001_initial.py
        ↓
DATABASE/models/foundation_record.py
        ↓
DATABASE/connection.py including preparation API
        ↓
isolated preparation/path/connection tests
        ↓
controller calls preparation API and persists receipt
        ↓
database_config.json + Stage 2 DatabaseConfig/validator migration
        ↓
DATABASE/database_manager.py
        ↓
isolated transaction/migration/persistence tests
        ↓
configuration/Core/full regression
        ↓
Result Package → validation → controller handoff/state
```

`connection.py` depends only on stdlib. The manager depends on connection,
FoundationRecord, trusted migration and the Stage 2 `DatabaseConfig` type.
Database code must not depend on future domain systems or API/MESSAGE layers.

## 21. Allowed and protected files

Implementation-allowed:

```text
CONFIG/database_config.json
CORE/configuration_loader.py
DATABASE/connection.py
DATABASE/database_manager.py
DATABASE/models/foundation_record.py
DATABASE/migrations/v0001_initial.py
TESTS/test_configuration_system.py
TESTS/test_project_foundation.py
TESTS/test_database_connection.py
TESTS/test_database_manager.py
TESTS/test_database_migrations.py
TESTS/test_database_persistence.py
DATA directory mode metadata only: 0775 -> 0700
DATA/.continuum-db.lock as a persistent runtime artifact created only by the
authorized controller preparation API, never by ordinary initialization and
never by tests against production DATA
```

Controller-owned:

```text
DOCUMENTATION/PROJECT_BUILD_PLAN/STAGE_3_DATABASE_FOUNDATION_CONTRACT.md
RUNTIME/current_build_state.json
README.md current-state section
TESTS/test_stage3_transition.py
Stage 3 Result Packages and Working Handoffs
```

Protected:

```text
CONFIG/system_config.json
CONFIG/model_config.json
CONFIG/runtime_config.json
CORE/lifecycle.py
CORE/state_manager.py
CORE/runtime.py
CORE/system_core.py
main.py
VERSION
requirements.txt
all validated Stage 0–2 reports/handoffs/contracts
master documentation
DATA/continuum.db during automated tests
MESSAGE_SYSTEM/*
API/*
MEMORY_SYSTEM/*
TASK_SYSTEM/*
AGENT_SYSTEM/*
KNOWLEDGE_SYSTEM/*
MODEL_SYSTEM/*
WORKFLOW_ENGINE/*
SECURITY/*
EVOLUTION_ENGINE/*
```

## 22. Implementation tasks

1. Controller persists the controller-defined substage and explicit
   implementation authorization.
2. Persist independently approved contract v1.4.
3. Record hashes/content/modes for every migrated/protected file.
4. Activate Stage 3 controller transition test.
5. Implement and test trusted migration v1 and FoundationRecord in isolation.
6. Implement `SQLiteConnection` plus the controller-only preparation API.
7. Run isolated preparation/path/connection tests; do not touch production
   DATA in those tests.
8. Controller calls and verifies the authorized preparation API against the
   production project, then persists its receipt, DATA metadata and lock identity.
9. Perform configuration and Stage 2 typed-loader migration.
10. Run configuration/metadata-targeted tests before database creation.
11. Implement and test DatabaseManager.
12. Run isolated close/reopen and subprocess persistence proof.
13. Run security/concurrency/failure tests.
14. Run complete regression and `main.py --status`.
15. Verify protected hashes and absence of production database/sidecars.
16. Create execution Result Package with real hashes/exit codes.
17. Independent validation.
18. Controller marks the substage complete and gates further work.
19. Run full post-update regression.
20. Create Working Handoff.
21. Assess complete Stage 3 requirements separately; substage completion does
    not automatically authorize Stage 4.

## 23. PASS criteria

PASS requires:

- explicit SQLite/sqlite3 approval;
- truthful active database configuration and migrated typed loader;
- all four binding artifacts and exact minimum files exist;
- schema version 1 is created/validated through an atomic trusted migration;
- FoundationRecord is validated, immutable and non-domain;
- parameterized insertion and exact-byte read work;
- explicit commit/rollback/nesting semantics pass;
- rollback-uncertain poison retains SQLite/flock, allows only cleanup close, and
  clears only on proven rollback or successful SQLite close;
- CLEAN→v1 atomicity, exact managed-v1 validation and checksum integrity pass;
- secure confined file creation/open and `0o600` policy pass;
- authorized DATA directory mode is exactly `0700`, with recorded reversible
  metadata migration;
- thread/process rules and bounded busy behavior pass;
- persistent validated flock serialization, bounded acquisition and crash
  release pass;
- close/reopen and fresh-process persistence proofs pass;
- no production database is created by tests;
- no secret, path, SQL, key, value or parameter leakage through public
  messages, contract `str`/`repr` or logs; diagnostic cause objects remain the
  explicitly privileged boundary;
- no API/MESSAGE/future-domain implementation or schema;
- Stage 2 historical evidence remains immutable and live tests evolve
  truthfully;
- original Core/SystemCore/main behavior remains compatible;
- targeted and full regression suites pass before and after controller update;
- independent reviewer approves;
- Result Package records actual operations, modes, hashes, tests and exit codes.

## 24. STOP criteria

STOP if:

- backend/config migration/substage is not independently approved and
  controller-authorized;
- DATA ownership/permissions cannot meet the contract without an unapproved
  migration;
- secure file validation or persistence proof cannot run;
- configuration migration would weaken unrelated Stage 2 guarantees;
- SQLite version lacks required pragmas/transaction behavior;
- schema needs a future Agent/Task/Memory/Knowledge/Message/Project entity;
- arbitrary SQL, credentials, network service, third-party dependency,
  encryption, backup or API layer becomes necessary;
- master documentation or validated Stage 0–2 audit artifacts require edits;
- tests would create/overwrite the production `DATA/continuum.db`;
- migration cannot be atomic or leaves partial version state;
- rollback uncertainty cannot retain its handle/flock and reject non-cleanup
  methods exactly as contracted;
- reviewer returns anything other than `APPROVED`.

## 25. Rollback

Before implementation, controller records exact bytes/hashes and modes of:

```text
CONFIG/database_config.json
CORE/configuration_loader.py
TESTS/test_configuration_system.py
TESTS/test_project_foundation.py
DATA directory lstat identity/owner/group/mode
presence/absence and metadata of DATA/.continuum-db.lock and SQLite sidecars
```

Implementation rollback:

1. close all database objects and owned auxiliary descriptors;
2. verify no test process/handle remains;
3. remove a Stage 3-created production database/sidecar only under the exact
   ownership/identity algorithm in Section 14 and only when pre-existence was
   recorded false; otherwise retain and STOP;
4. restore the four migrated live configuration/test files from recorded exact
   content/modes;
5. while the reviewed Stage 3 API still exists, controller calls
   `rollback_database_storage(project_root, receipt)` exactly
   once; that API alone performs the Section 4 identity-checked lock removal
   and DATA-mode restoration in its defined order;
6. if the preparation rollback API rejects the receipt or reports cleanup
   failure, retain DATA/lock state and STOP; no caller duplicates chmod/unlink;
7. only after preparation rollback success, remove the new Stage 3 source/test
   files; pre-existing lock/sidecar artifacts are never removed;
8. controller state/report rollback follows its separate transition record;
9. rerun Stage 2 regression and verify pinned historical hashes.

Never use `git reset --hard`, rewrite historical artifacts, delete an
unverified/pre-existing database, or treat rollback as a downgrade migration.
Test fixture databases are removed with their isolated temporary directories.

## 26. Unknowns and deferred work

Intentionally deferred:

- Core RuntimeModule composition;
- domain repositories/models;
- official Stage 5 API;
- Message/event integration;
- async/pooling;
- dynamic migration discovery;
- downgrade migrations;
- backup/restore and disaster recovery;
- encryption and full authorization/audit;
- production deployment policy.

These are not Stage 3 PASS gaps.

## 27. Review request

```text
REVIEW_TARGET: STAGE3_DATABASE_FOUNDATION_CONTRACT v1.4.0
RESOLVED_REVIEW_FINDINGS: v1.3_F1-F9 v1.4_F1_ROLLBACK_UNCERTAIN_LIFECYCLE
DESIGN_DECISION: SQLITE_STDLIB_FOUNDATION_WITH_ACTIVE_CONFIG_MIGRATION
BACKEND: SQLite
DRIVER: sqlite3
PROPOSED_SUBSTAGE: STAGE_3_SQLITE_DATABASE_FOUNDATION
SUBSTAGE_PROVENANCE: CONTROLLER_DEFINED
IMPLEMENTATION_FILES: connection.py database_manager.py foundation_record.py v0001_initial.py
PERSISTENCE_PROOF: DISTINCT_CLOSE_REOPEN_AND_SUBPROCESS_READ
FUTURE_DOMAIN_SCOPE: PROHIBITED
DESIGN_STATUS: PASS
IMPLEMENTATION_STATUS: NOT_STARTED
IMPLEMENTATION_AUTHORIZED: NO
NEXT_ALLOWED_ACTION: SENIOR_REVIEWER_DECISION
```
