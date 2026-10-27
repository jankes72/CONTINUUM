# Stage 6 Memory System Contract

```text
contract_id: STAGE6_VOLATILE_MEMORY_FOUNDATION
contract_version: 1.0.0
stage: STAGE_6_MEMORY_SYSTEM
proposed_substage: STAGE_6_VOLATILE_MEMORY_FOUNDATION
substage_origin: CONTROLLER_DEFINED
scope: DESIGN_ONLY
implementation_authorized: false
project_boundary: CONTINUUM_STANDALONE_PROJECT
```

## Binding outcome

Stage 6 requires `MEMORY_SYSTEM/memory_core.py`, `memory_manager.py`,
`retrieval/`, and `consolidation/`, with experience storage, retrieval and
consolidation so that SSI begins to remember.

## Minimal decision

The first foundation is synchronous, in-process and volatile. It stores
validated generic experience records only for the lifetime of a `MemoryCore`
instance. This proves the binding functions without modifying the protected
SQLite schema, configuration or other systems. It does not claim durable,
semantic, vector, AI, agent or cross-project memory.

## Allowed implementation paths

```text
MEMORY_SYSTEM/memory_core.py
MEMORY_SYSTEM/memory_manager.py
MEMORY_SYSTEM/retrieval/search.py
MEMORY_SYSTEM/consolidation/basic.py
```

No database/configuration/API/Message/Core edit, model invocation, persistence,
network, background worker or third-party dependency is authorized.

## Contracts

`MemoryRecord` is frozen/slotted: exact `memory_id` (`mem_[0-9a-f]{32}`),
exact `source` and `kind` labels, UTC `created_at`, and immutable bounded data
payload. Data uses the Stage 5 data rules: exact scalar types, immutable nested
mappings/tuples, depth <=16, nodes <=4096, strings <=8192 and no secret-key
names. The manager assigns no implicit IDs or timestamps.

`MemoryManager.store(record) -> None` rejects duplicates without mutation.
`retrieve(source=None, kind=None) -> tuple[MemoryRecord, ...]` returns a fresh
registration-order snapshot using exact optional filters. `consolidate()`
returns an immutable report with input count, output count and duplicate count;
for v1 it removes only exact duplicate logical records while preserving the
first registration order. It never uses an AI model or rewrites a record.

`MemoryCore` has `CREATED`, `RUNNING`, `CLOSED` states; start is idempotent,
registration is unavailable because this foundation has one owned manager,
and store/retrieve/consolidate are valid only while running. A PID check and
one RLock reject post-fork use and serialize calls. Reentrant memory operations
from a consolidation callback are not present because consolidation has no
callback/plugin API.

## Tests and completion

Tests must cover immutable input, all bounds, secret-key names, duplicate
store, retrieval filters/order/fresh tuple, exact consolidation behavior,
lifecycle/PID/concurrency, no filesystem/database/configuration/API/Message
side effect, and full predecessor regression with ResourceWarnings fatal.

PASS means CONTINUUM modules can store, find and deterministically consolidate
generic experiences within one process. STOP if durable storage, configuration,
model inference, external content, API wiring, a database migration or future
domain semantics become necessary. A later durable-memory contract must review
and migrate Stage 3 explicitly.
