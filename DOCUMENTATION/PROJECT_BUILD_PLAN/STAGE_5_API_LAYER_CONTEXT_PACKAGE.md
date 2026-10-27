# Stage 5 API Layer — Minimal Context Package

## 1. Document status

- Artifact: discovery and planning context only
- Prepared from: the validated local Stage 0–4 workspace and the authoritative
  SSI V5 MASTER build-order documentation
- Current controller position: Stage 4 complete
- Next controller identifier: `STAGE_5_API_LAYER`
- Current permission: `PREPARE_STAGE_5_CONTEXT_PACKAGE`
- Stage 5 implementation authorized: no
- Stage 5 substage identifier: unknown

This package records what is known, what is protected, and what a later reviewed
Stage 5 contract must decide. It does not authorize source code, dependencies,
configuration changes, network listeners, database migrations, or controller
state transitions.

## 2. Evidence boundary

The repository README says that the authoritative specification is maintained
in the SSI V5 MASTER documentation repository. Its binding build-order plan is
available at `/home/jankes72/Pulpit/projekty/SSI_V5_MASTER/CONTINUUM/` and was
read for this context package. It supplies the Stage 5 goal, required paths and
outcome, but no protocol, endpoint catalogue, transport, framework,
authentication model, or substage identifier.

This package therefore uses only:

- `RUNTIME/current_build_state.json`;
- the Stage 4 contract, Result Package, and Working Handoff;
- the live Stage 1–4 implementation and tests;
- predecessor contracts where they define protected boundaries;
- the current configuration and bootstrap entry point.

Any conflict with another master document must stop contract work and be
resolved before implementation.

## 3. Confirmed controller state

The validated local state establishes:

- version `0.1.0`;
- `STAGE_4_MESSAGE_SYSTEM` is `COMPLETE`;
- `STAGE_4_IN_PROCESS_MESSAGE_BUS` is `COMPLETE`;
- the Stage 4 Result Package is `PASS`;
- there are no recorded blockers;
- the next stage is `STAGE_5_API_LAYER`;
- the next substage is `UNKNOWN`;
- Stage 5 implementation is not authorized;
- the only allowed next action is preparation of this context package.

The Stage 4 handoff records a full suite of 185 passing tests with resource
warnings treated as fatal. Context preparation does not replace or weaken that
acceptance evidence.

## 4. Binding Stage 5 objective and outcome

The authoritative `07_BUILD_ORDER_PLAN.md` defines ETAP 5 exactly as:

```text
goal: Stworzenie oficjalnych interfejsów.
paths:
  API/api_core.py
  API/router.py
  API/interfaces/
outcome: Moduły posiadają kontrolowane połączenia.
```

It does not define the protocol or trust boundary. The smallest defensible
interpretation for a future reviewed contract is:

> Expose a reviewed external or application-facing boundary over explicitly
> selected existing capabilities without allowing transport input to bypass
> validation, lifecycle, message, configuration, database, or security
> boundaries.

This interpretation is a context conclusion, not an implementation contract. In
particular, “API” does not by itself mean REST, HTTP, JSON, TCP, WebSocket,
GraphQL, a command-line interface, or an Internet-facing service.

## 5. Validated predecessor capabilities

### 5.1 Bootstrap and Core

- `main.py` exposes only a safe `--status` command.
- Core provides controlled lifecycle, runtime registration, immutable snapshots,
  state management, safe logging, and bounded concurrency behavior.
- Restart after a stopped runtime requires a new runtime instance.
- The current bootstrap does not compose the database or Message System into an
  application service.

### 5.2 Controlled configuration

- Configuration consists of the exact reviewed files under `CONFIG/` plus
  `VERSION`.
- `runtime_config.json` describes bootstrap mode and explicitly disallows
  unimplemented services.
- Adding host, port, TLS, CORS, authentication, request-size, timeout, or API
  keys would be a deliberate Stage 2 contract migration.
- Configuration loading is read-only, fail-closed, path-confined, and rejects
  unknown schema keys.

### 5.3 Database foundation

- SQLite schema version 1 contains only the reviewed foundation objects.
- The public database surface is intentionally narrow.
- The database is not a general repository for API users, sessions, tokens,
  jobs, message history, rate limits, or audit records.
- New persistence requires an explicit Stage 3 migration contract and must
  preserve the existing production proof record.

### 5.4 Message System

- The Message Bus is synchronous and in-process.
- It supports immutable validated `REQUEST`, `RESPONSE`, and `EVENT` envelopes.
- Requests use sealed direct endpoint routing and correlation.
- Events use deterministic subscriber delivery.
- Payload shape and size are bounded and secret-like keys are rejected.
- The registry is sealed after start; dispatch is non-reentrant.
- The bus provides no network protocol, serialization format, authentication,
  user identity, authorization, streaming, retries, durable delivery, remote
  discovery, or distributed concurrency guarantee.

These facts make the Message Bus a possible internal adapter target, but do not
authorize mapping arbitrary external requests directly into messages.

## 6. Protected predecessor scope

A Stage 5 contract must treat the following as protected unless it explicitly
authorizes a reviewed migration:

- validated Stage 0–4 reports, handoffs, receipts, and historical hashes;
- `DATA/continuum.db` and `DATA/.continuum-db.lock`;
- Stage 3 schema version 1 and its exact validation rules;
- Stage 2 exact configuration file/key boundary;
- Stage 1 lifecycle and return contracts;
- Stage 4 envelope, validation, routing, queue, and lifecycle contracts;
- the disabled live-model gate;
- the absence of implemented Agent, Task, Memory, Knowledge, Model, Security,
  Workflow, and Evolution systems.

An API must not manufacture public operations for capabilities that do not yet
exist.

## 7. Decisions required before an executable contract

The following questions are unresolved and binding. They must be answered by
authoritative documentation or an explicitly reviewed Stage 5 contract.

### 7.1 API audience and trust boundary

- Is the API process-internal, local-machine, private-network, or public?
- Who is the caller: operator, module, agent, user interface, or third party?
- Is anonymous access allowed for any operation?
- Which data classifications may cross the boundary?

### 7.2 Transport and protocol

- HTTP or another transport;
- interface/version identifier;
- request and response media types;
- encoding and canonicalization rules;
- connection, read, write, and total deadlines;
- maximum headers, body, nesting, and field sizes;
- streaming, cancellation, and disconnect semantics;
- proxy and forwarded-header trust policy.

### 7.3 Public resource model

- exact operations and route names;
- request/response schemas and status/error vocabulary;
- identifier grammar and idempotency behavior;
- pagination, filtering, ordering, and consistency;
- whether the Stage 0 status view is exposed at all;
- whether any Message Bus endpoint is eligible for exposure.

No catch-all route to arbitrary Message Bus receivers is defensible: it would
turn an internal registry into an unreviewed public capability surface.

### 7.4 Identity, authentication, and authorization

- credential type, storage, rotation, revocation, and expiry;
- identity-to-capability mapping;
- authorization decision point and default-deny behavior;
- cross-origin and browser credential policy;
- protection against replay and confused-deputy behavior;
- audit requirements that do not leak secrets.

The full Security System is scheduled for a later stage in predecessor planning.
Stage 5 nevertheless needs a local minimum security contract or must be strictly
confined to a trusted local boundary. Deferring Security does not justify an
unauthenticated network service.

### 7.5 Runtime composition

- process ownership and startup/shutdown order;
- whether API is a Core `RuntimeModule`;
- creation, registration, start, drain, and close sequence for Message Bus;
- database lifetime and thread/process ownership;
- readiness versus liveness definitions;
- failure propagation and cleanup retry behavior.

### 7.6 Concurrency and backpressure

- single-threaded, threaded, asynchronous, or multi-process server model;
- compatibility with thread- and process-affine predecessor objects;
- maximum concurrent requests and queueing policy;
- overload response and admission control;
- ordering guarantees;
- cancellation after internal dispatch begins.

### 7.7 Dependency policy

- standard-library-only implementation or reviewed third-party framework;
- exact dependency name and pinned version policy;
- update, vulnerability, license, and supply-chain review;
- production server versus development server distinction.

Selecting a framework is an architectural decision, not a context-package
implementation detail.

## 8. Minimum security properties for contract review

Whatever transport is selected, the later contract should fail unless it
defines at least:

- deny-by-default operation exposure;
- strict schema validation before domain or message dispatch;
- bounded input before full buffering or parsing where the transport permits;
- no secrets, raw payloads, credentials, paths, database values, or arbitrary
  exception text in logs and errors;
- closed public error codes with internal causes retained only behind the trust
  boundary;
- safe content types and response headers;
- explicit origin/host/proxy handling when applicable;
- rate/concurrency limits appropriate to the selected trust boundary;
- deterministic cleanup on partial startup and shutdown;
- no debug server, traceback, directory listing, or introspection endpoint in
  the accepted production path.

TLS termination, authentication, and audit persistence cannot be assumed. If
they are delegated to an external component, that component and the verified
trust handoff must be part of the contract.

## 9. Candidate minimal substage for controller review

If the authoritative source supplies no narrower identifier, a possible
controller-defined first substage is:

`STAGE_5_LOCAL_API_FOUNDATION`

Its candidate scope would be a loopback-only, bounded, versioned API exposing
only a health/readiness surface and one explicitly selected request path through
an adapter. This is only a proposal. It is not an accepted identifier, and no
choice of HTTP, framework, route, or authentication follows from it.

Alternative valid outcomes include an in-process application API with no
network listener, or stopping until the missing protocol/security decisions are
reviewed.

## 10. Required contract deliverables

Before implementation, a reviewed Stage 5 contract should provide:

1. authoritative stage goal and substage identifier;
2. trust-boundary and threat model;
3. exact transport and dependency decision;
4. exact public types, routes/operations, schemas, and error codes;
5. input bounds and validation order;
6. authentication and authorization policy, or a justified local-only boundary;
7. adapter mapping to selected internal capability names;
8. lifecycle and composition rules;
9. concurrency, overload, deadline, and cancellation semantics;
10. logging and observability vocabulary;
11. configuration migration, if any;
12. database migration, if any;
13. file allowlist and protected-file list;
14. test matrix, acceptance evidence, rollback, and STOP conditions.

## 11. Minimum validation matrix for later implementation

The executable contract should require tests for all selected behavior,
including:

- clean start, readiness, drain, and idempotent close;
- partial-start failure and reverse cleanup;
- exact valid requests and every malformed schema boundary;
- unknown method/operation, route, content type, and protocol version;
- body/header/depth/count limits and incomplete input;
- authentication and authorization deny cases, if applicable;
- sanitization of public errors and logs;
- timeout, disconnect, cancellation, overload, and queue-full behavior;
- handler failure and invalid internal response mapping;
- no arbitrary receiver dispatch;
- Message Bus correlation preservation where used;
- thread/process-affinity enforcement;
- configuration and database predecessor regression;
- historical artifact integrity;
- no activation of later-stage systems;
- full Stage 0–4 regression with resource warnings fatal.

Network tests must use isolated ephemeral resources and must not contact external
services. Database tests must use temporary storage and must not modify the
validated database under `DATA/`.

## 12. PASS criteria for context preparation

This context package is complete when:

- it accurately records the current controlled state;
- it distinguishes verified facts from proposals;
- it does not select an unreviewed protocol, framework, endpoint, or credential;
- it identifies predecessor integration and migration boundaries;
- it defines the decisions and evidence needed for an executable contract;
- the existing full test suite remains green;
- no source, dependency, configuration, database, report, handoff, or controller
  state is changed as a consequence of context discovery.

## 13. STOP conditions

Stop contract or implementation work if:

- the SSI V5 MASTER source conflicts with this local evidence;
- the authoritative Stage 5 goal or substage cannot be established;
- a public network service is requested without an approved trust/security model;
- configuration changes are needed without a Stage 2 migration;
- persistence changes are needed without a Stage 3 migration;
- Stage 4 behavior must change without an explicit compatibility decision;
- later-stage domain behavior is required to make the API meaningful;
- third-party dependencies are required but not reviewed and pinned;
- validated predecessor artifacts or production proof data would be modified;
- the full predecessor regression fails.

## 14. Recommended next controlled action

The controller or project owner should assign or confirm the Stage 5 substage
identifier and authorize preparation of a reviewed executable Stage 5 API Layer
Contract. Until that transition is recorded, API implementation remains
unauthorized.

Suggested contract prompt after authorization:

> Using the authoritative Stage 5 source and this context package, define the
> smallest executable API Layer contract. Select the trust boundary, transport,
> dependencies, exact public operations and schemas, security minimum, adapter
> mapping, lifecycle composition, concurrency and overload semantics, logging,
> configuration/database migrations, tests, PASS, STOP, and rollback criteria.
> Preserve all validated Stage 0–4 contracts and do not expose unimplemented
> later-stage capabilities.
