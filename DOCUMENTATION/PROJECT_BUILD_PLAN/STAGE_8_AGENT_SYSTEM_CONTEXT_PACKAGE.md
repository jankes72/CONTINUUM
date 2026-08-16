# Stage 8 — Agent System Context Package

## Binding scope

The binding build plan defines Stage 8 as **AGENT SYSTEM**. Its goal is
`Dodanie autonomicznych wykonawców.` Required paths are
`AGENT_SYSTEM/agent_core.py`, `AGENT_SYSTEM/agent_manager.py`, and
`AGENT_SYSTEM/agents/`. Required named roles are Director, Planner, Research,
Developer and Validator Agent. The stated outcome is `SSI posiada wewnętrzne
role wykonawcze.`

## Current baseline

Stage 7 is complete and provides a local serial Task System. `AGENT_SYSTEM/`
currently contains only `.gitkeep`. The project has a local message bus,
controlled configuration, a database foundation and volatile memory, but none
of those may be silently made an Agent System dependency.

## Minimal safe interpretation

The smallest Stage 8 implementation may define immutable role descriptors,
their lifecycle/availability and a bounded registry/manager. It must provide
the five named internal roles. This meets the binding outcome without claiming
that agents reason autonomously or execute arbitrary operations.

`agent_core.py` should own role identity, safe capability labels and state;
`agent_manager.py` should own registration and lookup; `agents/` should hold
the five concrete role descriptors only.

## Deferred work

Model invocation belongs to Stage 10. Shell/filesystem execution belongs to a
separately authorized execution boundary. Direct database writes are forbidden
by the directory/dependency maps. Persistent agent memory, task dispatch,
message-bus subscriptions, API exposure, remote agents, dynamic plugin loading
and self-created tasks are not binding Stage 8 work.

The architecture documents describe future integrations; they do not override
the ordered binding plan. Stage 8 must not introduce direct dependencies on
DATABASE, MEMORY_SYSTEM, TASK_SYSTEM, MESSAGE_SYSTEM, API or MODEL_SYSTEM
until an approved contract expressly defines the narrow interface and its
tests.

## Required design decisions

Before implementation, the Stage 8 contract must close: exact role names and
identifiers; immutable descriptor API; lifecycle transitions; duplicate and
unknown-role behavior; manager concurrency and ordering; whether a role can
be invoked at all; error/logging policy; and testable proof that no task,
message, model, database, memory, subprocess or filesystem operation occurs.

No Stage 8 substage identifier is sourced by the binding documentation. A
controller-defined identifier may be created only by the reviewed contract.

## PASS / STOP

PASS for this context is a truthful account of binding paths, five roles,
workspace baseline, dependencies and deferred systems. STOP before code if the
design requires a model, an executable command, persistence/migration,
inter-module integration or a new source path not named by the binding plan.
