# Stage 1 Minimal Core Contract

```text
contract_id: STAGE1_MINIMAL_CORE_CONTRACT
contract_version: 1.2.0
stage: STAGE_1_CORE_FOUNDATION
substage: STAGE_1_MINIMAL_CORE_RUNTIME
substage_origin: CONTROLLER_DEFINED
review_decision: APPROVED
```

This controller-owned contract implements the binding Stage 1 scope from
`DOCUMENTATION_PROJECT_STRUCTURE/07_BUILD_ORDER_PLAN.md`. The substage name is
descriptive and is not claimed to originate in the master specification.

## Scope

Implementation is limited to:

- `CORE/lifecycle.py`
- `CORE/state_manager.py`
- `CORE/runtime.py`
- `CORE/system_core.py`
- Core tests and the controlled evolution of live-state Stage 0 tests

`main.py`, `CONFIG/`, master specifications, Stage 0 reports, and all future
subsystems are protected. Completing this contract does not complete all of
Stage 1.

## Lifecycle contract

`LifecycleState` contains `CREATED`, `INITIALIZING`, `READY`, `RUNNING`,
`PAUSED`, `STOPPING`, `STOPPED`, and `ERROR`.

Allowed transitions:

| Source | Targets |
|---|---|
| CREATED | INITIALIZING, STOPPING |
| INITIALIZING | READY, ERROR |
| READY | RUNNING, STOPPING, ERROR |
| RUNNING | PAUSED, STOPPING, ERROR |
| PAUSED | RUNNING, STOPPING, ERROR |
| STOPPING | STOPPED, ERROR |
| ERROR | STOPPING |
| STOPPED | none |

`LifecycleManager` exposes `state`, `generation`, `can_transition()`,
`transition()`, and atomic `observe() -> LifecycleObservation`. Generation
starts at zero and increments once per successful transition. Same-state and
other invalid transitions raise `InvalidLifecycleTransition` without mutation.
All lifecycle operations use one `RLock`.

## Operational state contract

`StateManager` owns module state and `last_error`; it never reads or writes
`RUNTIME/current_build_state.json`. Operational state is memory-only.

`RuntimeSnapshot` is frozen and contains lifecycle, an immutable copied module
mapping, last error, and a composite generation. The composite generation is
the atomic lifecycle generation plus the private StateManager mutation
generation. Effective module/error mutations increment once; no-ops do not.
Snapshots use a fresh `dict` wrapped by `MappingProxyType`.

Lock order is fixed:

```text
Runtime -> StateManager -> LifecycleManager
```

## Bootstrap settings boundary

`RuntimeSettings.from_bootstrap_json(Path)` accepts exactly the four current
keys: `mode`, `allow_unimplemented_services`, `state_path`, and `log_level`.
It requires bootstrap mode, future services disabled, the current build-control
path, and a standard logging level. The state path is exposed only as inert
`build_control_state_path`; Core never opens it. Unknown keys, missing keys,
wrong types, invalid JSON, or invalid values raise `RuntimeSettingsError`.

There are no environment overrides, merge, cache, reload, persistence, writes,
or schema framework. This reader does not implement the Stage 2 Configuration
System.

## Module and runtime contract

`RuntimeModule` is a synchronous protocol with one cached `name` and cached
`initialize(context)`, `start()`, and `stop()` callables. Runtime materializes
the input iterable once and validates every module before registering any.
Registration must not use runtime `isinstance(..., RuntimeModule)`, preventing
double access to data properties. Names and descriptors are read once; failures
are wrapped in `ModuleRegistrationError` without object representations.

Initialization and start run in registration order. Cleanup runs in reverse
registration order. Runtime tracks initialized, started, cleanup-pending, and
successfully-stopped names. Successful cleanup discards the name from all active
and pending sets and adds it to successfully stopped. Failed cleanup retains
active membership, adds cleanup-pending, and is the only category retried from
`ERROR`. A successfully stopped module is never stopped twice.

High-level behavior:

- `initialize()` is a no-op in READY/RUNNING/PAUSED.
- `start()` auto-initializes from CREATED and is a no-op in RUNNING.
- `shutdown()` works from CREATED/READY/RUNNING/PAUSED/ERROR and is a no-op in
  STOPPED.
- in-progress and otherwise invalid operations raise `RuntimeOperationError`.
- startup failures preserve the primary cause and aggregate cleanup failures.
- shutdown is best-effort and aggregates failures in reverse execution order.
- restart after STOPPED requires a new Runtime instance.

An optional injected `LifecycleManager` must be an exact manager in
CREATED/generation zero. It is a controlled composition/test seam used to
exercise defensive PAUSED behavior; production Runtime owns lifecycle
transitions.

## Facade and logging

`SystemCore` is a thin facade over Runtime. Its bootstrap factory resolves
`CONFIG/runtime_config.json` relative to the project rather than the current
working directory. It does not translate Runtime exceptions or create global
state.

Core uses standard-library logging only. It may set the injected runtime
logger's level but never calls `basicConfig`, mutates the root logger, installs
handlers, or logs complete config/context, secrets, object representations, or
arbitrary exception representations.

## Required validation

Tests must cover the complete transition matrix, atomic observations,
generation/no-op semantics, immutable snapshots, bounded concurrency/deadlock
checks, exact settings validation, exact-once module descriptor access,
constructor atomicity, ordering, every failure position, cleanup aggregation,
ERROR retry/no-double-stop, PAUSED test seam, facade delegation, logging safety,
no build-state writes, and full regression.

Stage 0 tests must retain historical truth by pinning the immutable Stage 0
Result Package and Handoff instead of asserting that live Core files never
exist. Live controller-state assertions belong to `test_stage1_transition.py`.

## PASS and STOP

PASS requires the four exact Core files, all targeted and regression tests,
unchanged build-control bytes during Core execution, no future imports/services,
independent review, and real Result Package evidence.

STOP if implementation requires changes to master documents, `CONFIG/`,
`main.py`, future systems, Stage 0 audit artifacts, persistence, discovery,
async orchestration, or operational access to build-control state.
