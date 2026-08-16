# Stage 7 Minimal Task System Contract v1.0

## Purpose

This controller-defined contract implements the binding Stage 7 files:
`TASK_SYSTEM/task_manager.py`, `TASK_SYSTEM/scheduler.py`, and
`TASK_SYSTEM/executor.py`. It supplies a local, volatile and serial task
mechanism. It does not implement agents, subprocess execution, persistence,
memory integration, remote work, or autonomous planning.

## Public model

`task_manager.py` exports:

- `TaskPriority` IntEnum: `CRITICAL=0`, `HIGH=1`, `NORMAL=2`, `LOW=3`.
- `TaskStatus` Enum: `CREATED`, `WAITING`, `RUNNING`, `COMPLETED`, `FAILED`,
  `BLOCKED`, `CANCELLED`.
- frozen, slotted `TaskSnapshot` with `task_id`, `title`, `operation`,
  `payload`, `priority`, `status`, `sequence`, `result`, and `error_type`.
- `TaskManager`, a process-local RLock-protected owner of task state.
- `TaskError`, `TaskNotFoundError`, `InvalidTaskTransitionError`, and
  `TaskValidationError`.

The manager is constructed as `TaskManager()`. `create(title, operation,
payload, priority=TaskPriority.NORMAL)` returns a CREATED snapshot. IDs are
`task-000001`, then monotonically increasing within the manager. `title` and
`operation` must be nonempty `str` without leading/trailing whitespace;
`payload` must be a mapping of string keys to recursively immutable
JSON-like scalar/container values. Payloads are defensively frozen.

`enqueue(task_id)` moves CREATED to WAITING. `start(task_id)` moves WAITING to
RUNNING only if no other task is RUNNING. `complete(task_id, result)` moves
RUNNING to COMPLETED; `fail(task_id, error_type)` moves RUNNING to FAILED;
`block(task_id, reason)` moves CREATED or WAITING to BLOCKED; `cancel(task_id)`
moves CREATED, WAITING or BLOCKED to CANCELLED. All other transitions raise
`InvalidTaskTransitionError` without mutation. `get(task_id)` returns a fresh
snapshot and `snapshots()` returns snapshots in creation order.

Results use the same frozen JSON-like value policy as payloads. Error strings
are sanitized type names only; arbitrary exception text is not persisted.

## Scheduling

`scheduler.py` exports `TaskScheduler`. It is constructed with a
`TaskManager`. `next_task()` returns the next WAITING `TaskSnapshot` ordered
by `(priority, sequence)` or `None` when the queue is empty or another task
is RUNNING. It does not mutate state. `claim_next()` selects the same task,
atomically starts it through the manager, and returns the RUNNING snapshot or
`None`. No time-based scheduling, retry, worker pool or background thread is
allowed.

## Execution

`executor.py` exports `TaskExecutor` and `TaskExecutionError`. It is
constructed with a `TaskManager`, `TaskScheduler`, and an optional mapping of
operation names to synchronous callables. `register(operation, handler)`
accepts only valid operation names and callable handlers; a duplicate is a
validation error. It never imports a handler dynamically.

`run_next()` claims one task. If none is available it returns `None`. For a
claimed task it invokes exactly one registered handler with a fresh immutable
payload mapping. A normal return completes the task and returns the completed
snapshot. A raised `Exception` fails the task with the exception's class name
and returns the failed snapshot. `BaseException` is re-raised after the task
is failed with its class name. Missing handlers fail the claimed task with
`UnregisteredOperation` and return the failed snapshot. Reentrant `run_next`
is rejected with `TaskExecutionError`; no background execution exists.

## Safety and observability

No API accepts a shell command, pathname, import path, database handle or
callable encoded inside payload data. The executor's only authority is its
explicit in-memory handler registry. Task data remains in memory for the
object lifetime and is not logged automatically. Exceptions expose safe type
identifiers, never handler exception text or payload values.

## Required tests

Tests must cover ID/validation/immutability, all legal and illegal transitions,
priority then FIFO selection, exactly one RUNNING task, empty scheduling,
registered/unregistered handler behavior, normal failure and BaseException
failure behavior, reentrancy rejection, defensive snapshots, and proof that
no subprocess, filesystem, database, memory or message-system access occurs.
All existing regression tests must remain green with ResourceWarning fatal.

## Scope

Authorized implementation files are exactly the three binding Task System
modules and `TESTS/test_task_system.py`; narrowly adapting live controller
tests during the normal state transition is allowed. Existing systems and
master documentation remain protected. Completion requires tests and the
normal result/handoff/state validation chain.
