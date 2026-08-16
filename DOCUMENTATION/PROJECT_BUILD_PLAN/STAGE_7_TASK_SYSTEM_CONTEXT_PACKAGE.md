# Stage 7 — Task System Context Package

## Authority and current gate

The binding build order defines Stage 7 as **TASK SYSTEM**. Its goal is
`Dodanie mechanizmu wykonywania działań.` Its required implementation paths
are `TASK_SYSTEM/task_manager.py`, `TASK_SYSTEM/scheduler.py`, and
`TASK_SYSTEM/executor.py`; its expected outcome is `SSI potrafi zarządzać
pracą.`

Stage 6 is complete. The controller state authorizes this Context Package
only. No Stage 7 substage identifier, contract, or implementation authority
exists yet.

## Observed workspace baseline

- `TASK_SYSTEM/` contains only `.gitkeep`.
- Core, controlled configuration, SQLite data storage, the in-process message
  bus, the local API foundation, and volatile memory are already implemented.
- The current full regression is 202 tests passing with ResourceWarning fatal.
- `main.py` is status-only. It must not be turned into a task runner in this
  stage without an explicit contract amendment.

## Binding scope

The minimal Stage 7 surface is exactly these files:

1. `task_manager.py` — task registration, state ownership and history.
2. `scheduler.py` — deterministic selection of the next eligible task.
3. `executor.py` — bounded local dispatch of an already registered action.

The task specification supplies priorities (`CRITICAL`, `HIGH`, `NORMAL`,
`LOW`) and lifecycle vocabulary. The queue specification requires one active
task at a time. The Stage 7 contract must reconcile the overlapping status
names before code exists and select one closed lifecycle table.

## Required safety boundary

Stage 7 must not implement a shell, subprocess runner, filesystem mutation
engine, agent factory, model invocation, remote worker, dynamic plugin loader,
or autonomous task creation. Those capabilities belong to later systems or
need their own reviewed authority.

The first implementation must be synchronous and in-process. It may invoke
only explicitly registered Python callables, with a fixed task identity and
an immutable input payload. It must not deserialize executable data or accept
an arbitrary command string.

## Dependencies and deferred integrations

`TASK_SYSTEM` owns work ordering and local execution state. It must not
directly write to `DATABASE`, manage memory, create agents, or define global
message/API protocols. The broader documents describe future integration with
Director, agents, persistent history, memory and execution operations; these
are deferred because the binding order places Agent System after Stage 7 and
the current stage names only the three Task System files.

SQLite, Memory System, Message System and API may be regression-tested as
unchanged boundaries but are not production dependencies of the minimal task
foundation unless a reviewed contract explicitly introduces one.

## Open decisions required before implementation

The binding documentation does not define the public API, task data model,
status transition matrix, cancellation semantics, callable registration rules,
priority tie-breaker, exception policy, result representation, clock policy,
queue capacity, reentrancy behavior, or persistence policy.

The next authorized deliverable is a controller-defined minimal Task System
contract. It must define those items exactly and include tests for ordering,
lifecycle legality, exactly-one-active-task, failure containment, callback
allowlisting, immutability, logging redaction and no-side-effect boundaries.

## PASS / STOP conditions

PASS for Context preparation means the binding paths, scope, dependencies,
known gaps and implementation boundary above are recorded truthfully.

STOP before implementation if the contract requires an agent, shell command,
database schema/migration, background worker, persistence, memory writes,
configuration migration, API/message protocol change, or a new source path.
Those are material scope decisions and need explicit controller authorization.
