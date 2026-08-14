# Stage 4 Message System — Minimal Context Package

## Provenance

- Role: `ANT_GENERAL`
- Mode: `READ_ONLY_DISCOVERY`
- Binding source: `DOCUMENTATION_PROJECT_STRUCTURE/07_BUILD_ORDER_PLAN.md`, `ETAP 4 — MESSAGE SYSTEM`
- Controller position: Stage 3 complete; only `PREPARE_STAGE_4_CONTEXT_PACKAGE` is allowed
- Legacy resolution: references to a single Ollama/Llama 14B executor are interpreted through `00A_PROGRAMMING_TEAM_EXECUTION_RUNTIME.md` and `00B_PROGRAMMING_TEAM_PROMPT_SYSTEM.md` as Programming Team roles. A literal local 14B model is only a technical fallback.
- This package records evidence and open decisions. It does not authorize implementation, change project state, or assign a source substage identifier.

## 1. Current controlled position

`RUNTIME/current_build_state.json` establishes:

- current stage: `STAGE_3_DATABASE_SYSTEM`;
- current substage: `STAGE_3_SQLITE_DATABASE_FOUNDATION`, origin `CONTROLLER_DEFINED`;
- stage and substage status: `COMPLETE`;
- validated result: `DOCUMENTATION/REPORTS/03_STAGE_3_COMPLETION_RESULT_PACKAGE.json`, PASS, SHA-256 `24991f5fc7d6daa48bc5415fd5d9846f33e0b8596d840891f553e6e08709803b`;
- validated handoff: `DOCUMENTATION/REPORTS/03_STAGE_3_COMPLETION_WORKING_HANDOFF.json`, SHA-256 `05408dd43e9db9d0af58cd6381c71f502d52c271088044d957cd25b1a6ac7d07`;
- next stage: `STAGE_4_MESSAGE_SYSTEM`, a controller identifier mapped to binding ETAP 4;
- next substage: `null`, status `UNKNOWN`;
- implementation authorization: `false`;
- next allowed step: `PREPARE_STAGE_4_CONTEXT_PACKAGE`;
- explicit unknown: `STAGE_4_NEXT_SUBSTAGE_IDENTIFIER`;
- blockers: none.

The Stage 3 finalization receipt independently records PASS and limits Stage 4 to `CONTEXT_ONLY`. Therefore no Message System source file, test, configuration, database schema, report, handoff, README, or controller-state change is authorized by the present task.

## 2. Documents and files inspected

### Governing and binding sources

- source `AI_READING_ORDER.md`;
- source `PROJECT_BUILD_PLAN/00A_PROGRAMMING_TEAM_EXECUTION_RUNTIME.md`;
- source `PROJECT_BUILD_PLAN/00B_PROGRAMMING_TEAM_PROMPT_SYSTEM.md`;
- source `DOCUMENTATION_PROJECT_STRUCTURE/07_BUILD_ORDER_PLAN.md`, exact ETAP 4 section;
- workspace `RUNTIME/current_build_state.json`;
- workspace Stage 3 completion result, working handoff, and finalization validation receipt;
- workspace Stage 3 database context and controlled contract.

### Message-domain sources

- `MESSAGE_SYSTEM_SPECIFICATION/00_MESSAGE_SYSTEM_INDEX.md`;
- Message System documents 01–14 covering overview, architecture, object, format, type, header, payload, context, routing, queue, priority, lifecycle, request/response, and event;
- documents 17–25 covering errors, validation, security, authentication, encryption, versioning, compatibility, logging, and history storage.

### Boundary sources

- Project Structure: root map, folder responsibilities, module locations, dependency map;
- Code Architecture: module internals, interfaces, execution flow, exceptions, logging, tests, and quality rules;
- Build Plan: component dependencies, implementation rules, validation plan, testing plan;
- Security: architecture, data protection, secret management, audit logging;
- Database: communication data model;
- workspace `CORE/`, `CONFIG/`, `DATABASE/`, `TESTS/`, `requirements.txt`, `README.md`, and the empty `MESSAGE_SYSTEM/` directory.

The layered reading rule was applied: current task and state first, then the exact binding, then only related specifications and current implementation boundaries.

## 3. Exact binding for ETAP 4

The authoritative build-order section says:

- goal: `Zbudowanie układu komunikacyjnego.`
- created files:
  - `MESSAGE_SYSTEM/message_core.py`
  - `MESSAGE_SYSTEM/router.py`
  - `MESSAGE_SYSTEM/queue.py`
  - `MESSAGE_SYSTEM/validator.py`
- functions:
  - module communication;
  - events;
  - request/response;
- outcome: `Moduły mogą się komunikować.`

This is the complete binding Stage 4 obligation found in the source. The binding does not define a source substage identifier, public class/function names, wire schema, persistence, delivery guarantee, concurrency model, queue capacity, retry policy, event subscription API, configuration file, database migration, or runtime registration. Those items must not be invented by context discovery.

Deeper documentation proposes richer layouts such as `routing/message_router.py`, `queue/`, `validation/`, factories, payload packages, history, delivery, subscriptions, and analytics. These are architectural direction, not permission to replace or broaden the binding four-file Stage 4 scope.

## 4. Existing workspace facts

- `MESSAGE_SYSTEM/` currently contains only `.gitkeep`; there is no message implementation or message test.
- `requirements.txt` declares no third-party runtime dependencies. Python standard-library implementation remains possible, but dependency choice is a programmer decision.
- Core is a synchronous lifecycle runtime. `RuntimeModule` requires `name`, `initialize(context) -> None`, `start() -> None`, and `stop() -> None`; registration is allowed only in the CREATED state.
- `Runtime` uses an `RLock`, validates exact hook behavior, preserves deterministic cleanup, and emits structured records without reconfiguring the root logger.
- `SystemCore` accepts injected runtime modules, but it does not automatically discover or register Message System.
- `RuntimeSettings.from_bootstrap_json()` accepts exactly the existing bootstrap keys. `runtime_config.json` has no message settings.
- `ConfigurationLoader` controls exactly `system_config.json`, `model_config.json`, `database_config.json`, and `VERSION`; `ConfigurationBundle` has no message section. Adding message configuration is a Stage 2 contract migration, not an incidental Stage 4 edit.
- Database Stage 3 is SQLite schema version 1 with exactly `continuum_schema_migrations` and `foundation_records`. `DatabaseManager` intentionally rejects unknown schema objects and exposes only foundation-record insert/get operations.
- Database ownership is pinned to the creating process and thread and protected by its own lock/cleanup rules. It is not a generic concurrent message store.
- The validated production database contains the Stage 3 exact-bytes proof. Existing database and lock artifacts are protected predecessor evidence.
- Stage 5 API Layer is not built. Stage 4 cannot depend on its future contracts.
- Agent, Task, Memory, Knowledge, Security implementation, monitoring, and evolution systems are future stages. Message tests must initially use local handlers/test doubles unless a later authorized contract says otherwise.
- Discovery baseline: `python3 -W error::ResourceWarning -m unittest discover -s TESTS -p 'test_*.py'` ran 175 tests; 175 passed; exit code 0.

## 5. Source-level message concepts, with authority limits

The Message System specifications consistently describe an envelope moving through validation, routing, queueing, delivery/processing, response, and optional history. They provide useful candidate vocabulary but not one internally consistent executable contract.

### Candidate message categories

The common set is `COMMAND`, `REQUEST`, `RESPONSE`, `EVENT`, `NOTIFICATION`, and `ERROR`. `SYSTEM` or `SYSTEM MESSAGE` appears in some documents but not all type lists. Whether `SYSTEM` is a seventh type or a routing/security classification is UNKNOWN.

### Candidate envelope fields

Repeated fields include:

- `message_id`;
- type, variously named `type`, `message_type`, or a domain type value;
- protocol `version` or `message_version`;
- `sender` and `receiver`;
- `timestamp`;
- `priority`;
- `routing_key` or a larger `routing` object;
- `correlation_id` / request identifier;
- `payload`;
- optional context, security, status, parent/trace, delivery, and authorization data.

No single canonical field set, naming convention, JSON encoding, timestamp precision, identifier grammar, or payload schema is binding. Examples often use future module identities and must not be copied as current dependencies.

### Request/response semantics

The sources require a response to be associated with its request, normally through a request/correlation identifier. They discuss synchronous, asynchronous, timeout, retry, error, and streamed responses, but do not choose which modes Stage 4 must implement. The binding requires request/response functionality, not every documented future mode.

### Event semantics

Events describe facts and are routed to subscribers rather than a single service. Source examples include event IDs, type/name, source, timestamp, and data. However subscription ownership, subscribe/unsubscribe lifecycle, snapshot behavior during publication, duplicate subscriptions, subscriber exceptions, and broadcast result semantics are undefined. The four binding files do not include a separate event bus or subscription manager.

### Routing semantics

The sources mention direct receiver routing, routing keys, queue routes, broadcast/event delivery, retry, and dead-letter handling. The current system has no endpoint registry. A minimal Stage 4 design therefore needs an explicitly reviewed registration/handler boundary; it cannot assume future agents or API services exist.

### Queue and priority semantics

The specifications describe FIFO behavior and priorities `CRITICAL`, `HIGH`, `NORMAL`, `LOW`, and `BACKGROUND`. They also mention consumers, retries, dead-letter queues, locks, persistence, stop/start behavior, and load management. They do not resolve FIFO within equal priority, fairness/starvation, stable tie-breaking, capacity, overflow, blocking behavior, acknowledgement, or durable recovery.

### Lifecycle semantics

The documentation contains incompatible state vocabularies, including:

- `CREATED -> QUEUED -> SENT -> DELIVERED -> PROCESSED`;
- `CREATED -> QUEUED -> PROCESSING -> COMPLETED -> ARCHIVED`;
- failure branches using `FAILED`, `RETRY` or `RETRYING`, and `DEAD_LETTER`.

There is no single authoritative transition machine. Stage 4 must not encode all variants without a programmer contract and review.

## 6. Required architectural boundaries

Any later Stage 4 contract should preserve these defensible boundaries:

- `message_core.py`: message-domain values and only the core coordination needed by the binding; no business-module behavior.
- `validator.py`: deterministic message validation; no route side effects, persistence, or silent schema mutation.
- `queue.py`: ordering and queue state only; no handler business logic and no unreviewed database ownership.
- `router.py`: endpoint/subscriber selection and controlled handoff; no direct knowledge of future Agent/Task/Memory/Knowledge internals.
- Message System transports information; it does not become API Layer, Database, Security System, task scheduler, memory, or logging infrastructure.
- Public seams should be explicit and testable, while implementation details stay private.
- Core lifecycle integration, if required, must occur through the existing `RuntimeModule` contract and dependency injection. Automatic edits to Core bootstrap or `main.py` are outside the binding unless separately authorized.
- Stage 4 cannot require Stage 5 API. It should expose only the smallest internal interface needed to prove module communication.

The exact public names, return types, exception taxonomy, and object ownership remain programmer decisions.

## 7. Dependencies and defensible implementation order

Hard predecessor dependencies already available are Core, controlled configuration, and database foundation. Only Core is necessarily needed to demonstrate in-process module communication; database persistence and new configuration are optional and currently migration-sensitive.

A smallest defensible logical order, not a source substage numbering scheme, is:

1. decide and record the minimal Stage 4 protocol contract;
2. define canonical message value semantics and error vocabulary;
3. implement pure validation against that contract;
4. implement the selected bounded/in-memory queue semantics;
5. implement endpoint and event routing plus request/response correlation;
6. verify unit behavior, multi-component communication, failures, security boundaries, and full regression;
7. only after independent PASS, create the controlled result/handoff and request transition.

Steps 2–7 are not authorized until step 1 is decided and the controller authorizes implementation.

## 8. Persistence, configuration, and Core decisions

### Persistence

The source documentation alternates between transient and persistent queues/history. ETAP 4 does not require durable messages. Current database schema cannot accept message tables: its exact-object validation would reject them. Storing serialized messages as arbitrary `foundation_records` would evade the database domain contract and is not defensible.

If durable queue/history is selected, a reviewed Stage 3 schema migration is required, including a new schema version, migration checksum, updated exact schema validation, compatibility/reopen tests, rollback/failure behavior, and preservation of the production proof record. This is a material cross-stage migration and should be separately authorized.

### Configuration

No message configuration input exists. Adding `CONFIG/message_config.json` or new runtime keys would violate existing exact-key/file contracts and transition tests unless Stage 2 is deliberately migrated. A minimal implementation may use immutable constructor-injected settings or reviewed constants, but the values and source must be specified in the Stage 4 contract.

### Core

Core supports injected synchronous modules but has no message-specific context. Decide whether Stage 4 is:

- a standalone in-process facility proven with test components; or
- a `RuntimeModule` integrated through existing injection.

Do not add discovery, global singleton registration, background threads, or Core modifications by implication. Lifecycle ownership and shutdown/drain rules must be explicit before integration.

## 9. Security, logging, and error rules

### Security minimum

- Reject malformed and unsupported messages before routing or queue mutation.
- Treat sender, receiver, routing data, payload, and context as untrusted inputs.
- Enforce exact types, bounded identifiers, bounded payload/message size, supported versions and types, valid route targets, and duplicate-ID policy once specified.
- Do not execute payload content as code or use it to construct filesystem paths/imports.
- Do not embed credentials, tokens, private keys, or production secrets in code, test fixtures, messages, config, logs, or reports.
- Do not claim authentication, authorization, signatures, or encryption merely from self-declared envelope fields. Full identity/key/security infrastructure does not yet exist.
- Security-sensitive command authorization and cryptography must STOP until identity, permission, key ownership, algorithm, and failure policies are specified and authorized.
- Avoid leaking payload, secrets, authentication data, stack traces, or raw external values through errors and logs.

### Logging minimum

- Use module loggers and structured, bounded metadata such as event name, message identifier, type, route/result, queue depth, and stable reason code.
- Do not mutate the root logger, global log-record factory, or caller handlers.
- Do not log entire payloads or arbitrary exception `str`/`repr` values.
- Logging failures must not silently change delivery semantics; the exact policy requires contract definition.
- Audit logging and persistent message history are future/cross-module capabilities, not automatically part of the four-file binding.

### Error minimum

- Define a message-domain base error and stable, sanitized reason codes only after the contract selects them.
- Keep validation, duplicate, routing/unknown receiver, queue full/closed, correlation, timeout, handler, and lifecycle failures distinguishable if those behaviors are selected.
- Preserve original causes internally where useful without exposing unsafe values.
- No silent auto-correction of malformed messages. Although a validation document mentions correction, fail-closed behavior is the safe current boundary unless the programmer contract explicitly and narrowly defines normalization.
- Never convert a handler failure into a successful response/event.

## 10. Unresolved delivery and concurrency semantics

All of the following are material UNKNOWNs and require an explicit programmer decision before implementation:

- delivery guarantee: at-most-once, at-least-once, or another defined local guarantee;
- what counts as accepted, queued, delivered, processed, acknowledged, completed, or failed;
- whether a response is mandatory for every request, and behavior for no handler, timeout, cancellation, late response, duplicate response, and orphan response;
- retry count, delay/backoff, retryable error classification, and dead-letter representation;
- ordering across priorities, FIFO within a priority, fairness, and starvation prevention;
- idempotency ownership, deduplication key/scope, retention window, and duplicate result;
- single-thread-only versus thread-safe use; re-entrant handlers; callback mutation during routing;
- queue capacity and measurement unit;
- backpressure policy: reject, block, timeout, drop-oldest/newest, spill to disk, or propagate to caller;
- synchronous versus worker/background processing and shutdown drain/cancel behavior;
- broadcast/event partial failure and deterministic subscriber order;
- endpoint registration/unregistration rules and receiver identity grammar;
- object immutability/copy policy and payload mutation isolation;
- canonical serialization, protocol version, compatibility, and version rejection/migration;
- clock and identifier generator injection, UTC timestamp format, and deterministic testing;
- maximum payload/context/header/message sizes;
- whether notifications, commands, errors, and `SYSTEM` are required by the first contract or only future extensions.

These cannot be settled by selecting one example from the narrative documents because the examples conflict.

## 11. Required tests for a later implementation

The exact suite follows from the selected contract, but Stage 4 cannot defensibly PASS without tests covering:

- canonical message creation and immutability/copy behavior;
- every required field/type/version/identifier/timestamp/payload bound;
- rejection with stable sanitized errors and no queue/router side effects;
- duplicate message-ID behavior;
- FIFO/tie behavior and every selected priority rule;
- capacity and selected backpressure behavior;
- direct route success, unknown receiver, invalid route, and handler failure;
- event delivery to zero, one, and multiple subscribers, including partial failure policy;
- request/response correlation, mismatch, duplicate/orphan/timeout behavior selected by contract;
- retry/dead-letter/acknowledgement only if selected;
- deterministic behavior under the chosen concurrency model, including re-entrancy and close/shutdown races if supported;
- payload and secret non-disclosure in logs and exception messages;
- no root-logger/global logging mutation;
- Core lifecycle integration tests only if RuntimeModule integration is selected;
- persistence/reopen/migration/corruption/cleanup tests only if durable storage is selected;
- module-to-module communication acceptance test using available test doubles;
- all existing 175 regression tests under fatal `ResourceWarning` policy;
- transition/state tests only after controlled completion artifacts and state change are authorized.

Tests must be isolated, deterministic, offline, and avoid changing production `DATA/continuum.db`, its lock, controller state, or predecessor reports.

## 12. PASS criteria for Stage 4

Stage 4 may be proposed for independent validation only when:

- the four exact binding files exist in `MESSAGE_SYSTEM/` and implement the reviewed minimal contract;
- module communication, events, and request/response are demonstrated end to end;
- validation occurs before enqueue/routing and invalid inputs have no forbidden side effects;
- the chosen ordering, delivery, correlation, concurrency, capacity, and failure semantics are documented and tested;
- public APIs and error/logging behavior match the reviewed contract exactly;
- no undeclared dependency, configuration expansion, schema mutation, or future-stage implementation was introduced;
- security and secret/logging boundaries are verified;
- required Stage 4 tests and the complete predecessor regression suite pass with resource warnings fatal;
- independent reviewer/validator returns PASS;
- a controlled result package and working handoff are produced and bound;
- only then does the controller authorize a stage transition.

The narrative outcome `Moduły mogą się komunikować` requires executable evidence, not placeholder classes or file existence alone.

## 13. STOP conditions

STOP and return the issue to the controller/programmer if:

- a source substage identifier is required but remains absent;
- implementation is requested while `next_stage_implementation_authorized` remains false;
- a contract decision listed as UNKNOWN is needed and different choices materially change behavior;
- completing the design requires edits to Core, Configuration, Database schema, API, Security, future modules, or production artifacts without explicit cross-stage authorization;
- durable persistence is required without an approved database migration;
- message configuration is required without an approved Stage 2 migration;
- authentication, authorization, encryption, or signing is required without identity/key/permission contracts;
- tests would mutate protected production state;
- a conflicting specification cannot be resolved by the binding/source hierarchy;
- any required test, security check, resource cleanup check, or independent validation fails;
- the implementation expands beyond the four binding files and directly necessary tests/docs without authorization.

## 14. Allowed and protected scope

### Allowed now

- this single context package;
- read-only inspection and non-mutating verification;
- reporting explicit findings, conflicts, and UNKNOWNs;
- recommending a decision task without assigning a substage identifier.

### Prospectively allowed only after authorization

- the four binding Message System files;
- directly necessary Message System tests;
- a reviewed Stage 4 contract and later controlled result/handoff artifacts;
- narrowly required integration changes only if separately named and authorized.

### Protected now

- `RUNTIME/current_build_state.json` and all validated reports/handoffs/receipts;
- `README.md`, `VERSION`, `main.py`, and `requirements.txt`;
- all existing `CORE/`, `CONFIG/`, `DATABASE/`, and predecessor test files;
- `DATA/continuum.db`, `DATA/.continuum-db.lock`, and Stage 3 proof data;
- future-stage directories and contracts, including API and Security implementations;
- all files except this context package for the current task.

## 15. Findings, conflicts, and missing information

1. Binding scope is clear at file/function/outcome level but intentionally too small to choose executable semantics.
2. No documented Stage 4 source substage identifier exists. The controller's `STAGE_4_MESSAGE_SYSTEM` is a stage mapping, not permission to invent a substage.
3. Message field names and type lists conflict (`type`/`message_type`, `version`/`message_version`, optional `SYSTEM`).
4. Lifecycle state machines conflict and cannot all be canonical.
5. Queue persistence is described as optional while history documents assume storage. Binding does not select either.
6. Root-file binding conflicts with larger directory layouts. The four exact binding files take precedence for this stage.
7. Project dependency documents place API and Message System in differing diagrams, while build order clearly schedules Message before API. Stage 4 must not depend on Stage 5.
8. Message history/database concepts conflict with the currently closed Stage 3 schema and narrow persistence API.
9. Message configuration would conflict with Stage 2's controlled exact file/key boundary.
10. Full message authentication/encryption depends on future identity, key, authorization, and Security System implementation.
11. Core can host injected synchronous modules, but Message System runtime integration is not binding and has not been selected.
12. Delivery, ordering, idempotency, concurrency, capacity, backpressure, retry, acknowledgement, broadcast, shutdown, and serialization are UNKNOWN.
13. The documentation mentions components/files that do not exist in the numbered Message specification set or binding, such as separate delivery, acknowledgement, subscription, event bus, error handler, monitoring, migration, and replay systems. They are not current requirements.
14. No current blocker prevents the next decision task, but implementation is gated.

## 16. Smallest recommended next task

Do not assign a substage ID. Ask the controller to authorize one decision-only task for `PRIMARY_PROGRAMMER`:

> Define the minimal executable Stage 4 contract for the four binding files, sufficient to prove in-process module communication, one event publication path, and one correlated request/response path. Explicitly choose canonical envelope fields/types/version, immutable payload policy, validation/errors, endpoint/subscriber registration, queue ordering/capacity/backpressure, delivery/idempotency/concurrency semantics, logging/security minimum, Core integration boundary, and whether persistence/configuration are excluded. Do not implement code or expand Stage 2/3/5+.

This task requires a programmer decision because authoritative documents provide alternatives and conflicts rather than one executable protocol. `ANT_GENERAL` must report these as UNKNOWN, not choose them. After programmer output, independent review should check it against ETAP 4 and protected predecessor contracts; only the controller may name a substage and authorize implementation.
