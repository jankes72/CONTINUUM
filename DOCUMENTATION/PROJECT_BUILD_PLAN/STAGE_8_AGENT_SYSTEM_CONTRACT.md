# Stage 8 Minimal Agent System Contract v1.0

## Scope

This controller-defined contract implements exactly `AGENT_SYSTEM/agent_core.py`,
`AGENT_SYSTEM/agent_manager.py` and five descriptor files under
`AGENT_SYSTEM/agents/`. It provides internal roles, not model-backed or
autonomous execution.

## Public API

`agent_core.py` exports `AgentRole` with exact values `DIRECTOR`, `PLANNER`,
`RESEARCHER`, `DEVELOPER`, `VALIDATOR`; `AgentStatus` with `AVAILABLE` and
`DISABLED`; frozen/slotted `AgentSnapshot(agent_id, role, name, capabilities,
status)`; and `AgentValidationError`, `AgentNotFoundError`,
`DuplicateAgentError`.

`agent_manager.py` exports `AgentManager`. `register(snapshot)` accepts a
valid AVAILABLE or DISABLED snapshot with unique nonempty `agent_id`; it
returns a fresh immutable snapshot. `get(agent_id)` returns a fresh snapshot;
`agents()` returns registration order; `set_status(agent_id, status)` changes
only status and returns a fresh snapshot. It is protected by one RLock and
does not invoke callbacks.

The five descriptor modules export one `AgentSnapshot` each, with stable IDs
`director`, `planner`, `researcher`, `developer`, and `validator`. Their role
capabilities are descriptive strings only. `default_agents()` in
`agent_manager.py` returns the exact five descriptors in the role order above.

## Boundary

No agent holds a model, callable, task reference, message subscription,
database handle, memory handle, file path, secret or command. Registration
never runs code supplied by a caller. The manager performs no I/O, no dynamic
import and no logging of agent values.

## Required tests

Cover exact five-role registry, unique IDs, snapshot immutability/freshness,
status changes, duplicate/unknown/invalid input failures, ordering, and static
proof that no prohibited subsystem is imported or accessed. Existing full
regression must pass with ResourceWarning fatal.
