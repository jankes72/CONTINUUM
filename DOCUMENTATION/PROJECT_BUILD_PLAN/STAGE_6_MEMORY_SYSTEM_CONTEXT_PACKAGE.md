# Stage 6 Memory System — Context Package

## Controlled position

CONTINUUM is a standalone project. Stage 5 is complete; the only permitted
next action is this context preparation. No Memory System code, database
migration, configuration migration, API exposure or integration with an
external SSC project is authorized by this document.

## Binding scope

The authoritative build order defines ETAP 6 as:

```text
goal: Dodanie pamięci systemowej.
paths:
  MEMORY_SYSTEM/memory_core.py
  MEMORY_SYSTEM/memory_manager.py
  MEMORY_SYSTEM/retrieval/
  MEMORY_SYSTEM/consolidation/
functions: zapis doświadczeń, wyszukiwanie, konsolidacja
outcome: SSI zaczyna pamiętać.
```

## Existing facts and boundaries

- `MEMORY_SYSTEM/` currently has only `.gitkeep`.
- The existing SQLite schema contains only Stage 3 foundation records and
  rejects unknown objects; it is not a memory repository.
- Adding durable memory requires a reviewed Stage 3 schema migration and must
  preserve the production proof record.
- Controlled configuration has no memory settings; adding any requires a
  reviewed Stage 2 migration.
- Local API and Message System are in-process, volatile, and do not authorize
  automatic memory capture or arbitrary persistence.
- Agent, Task, Knowledge, Model, Security and Evolution systems are future
  stages and must not be invented as Memory System dependencies.

## Decisions required before implementation

1. Decide durable versus volatile memory and, if durable, the exact Stage 3
   schema migration and rollback rules.
2. Define a minimal non-domain memory record, identity, timestamps, content
   bounds, classification and retention semantics.
3. Define write, retrieval and consolidation APIs, validation, ordering,
   deduplication, consistency, concurrency and error behavior.
4. Define whether consolidation is synchronous/local or deferred; no AI model
   may be assumed.
5. Define privacy/security/redaction boundaries before accepting content.
6. Define logging, audit, test matrix, protected files and acceptance proof.

## STOP conditions

Stop design or implementation if it would modify Stage 0–5 evidence, make an
unreviewed database/configuration migration, persist secrets, use an AI model,
activate future systems, or infer a Memory substage identifier from narrative
documentation.

## Next action

A reviewed Stage 6 Memory Foundation contract must choose the smallest safe
memory boundary and explicitly authorize a controller-defined substage before
any source write.
