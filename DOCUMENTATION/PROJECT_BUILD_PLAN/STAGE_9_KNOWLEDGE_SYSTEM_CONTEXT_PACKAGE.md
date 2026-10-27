# Stage 9 — Knowledge System Context Package

The binding plan defines Stage 9 as `KNOWLEDGE SYSTEM`: goal `Dodanie warstwy
rozumienia.`, paths `knowledge_graph.py`, `inference_engine.py`,
`rule_engine.py`, and outcome `SSI potrafi budować wiedzę.`

The workspace currently has no Knowledge System implementation. The minimal
foundation must be an in-memory, deterministic representation layer: typed
facts/relations in a graph, explicit forward chaining over manually registered
rules, and no model, agent, task, workflow, message, API, filesystem or
database action. Knowledge may not control agents or execute tasks.

The next contract must define the fact/rule schema, value immutability, graph
identity, rule ordering, duplicate/cycle termination, inference limits,
exception policy, and tests. No external knowledge source, semantic embedding,
dynamic code/rule loading, persistence, or autonomous decision/action is
authorized by this context.
