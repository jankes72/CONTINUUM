# Stage 9 Minimal Knowledge System Contract v1.0

Implement exactly `knowledge_graph.py`, `rule_engine.py` and
`inference_engine.py` as an in-memory deterministic knowledge foundation.
Facts are frozen triples of nonempty strings. The graph owns de-duplicated
facts and returns sorted immutable snapshots. Rules contain nonempty premise
triples and one conclusion triple. The rule engine registers unique rules and
uses no dynamic code. The inference engine repeatedly applies matching rules
in registration order until no new fact is produced, with a configurable
positive derivation limit. It returns only newly derived facts.

There is no persistence, model, agent, task, workflow, message, API, command,
filesystem or network interaction. Tests must cover validation, immutability,
deduplication, multi-step inference, cycles, limit behavior and full regression.
