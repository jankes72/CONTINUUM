# Stage 5 API Layer Contract

```text
contract_id: STAGE5_LOCAL_API_FOUNDATION
contract_version: 1.0.0
stage: STAGE_5_API_LAYER
source_stage: ETAP_5_API_LAYER
proposed_substage: STAGE_5_LOCAL_API_FOUNDATION
substage_origin: CONTROLLER_DEFINED
scope: DESIGN_ONLY
implementation_authorized: false
project_boundary: CONTINUUM_STANDALONE_PROJECT
```

## 1. Binding and completion meaning

The binding Stage 5 obligation is:

```text
goal: Stworzenie oficjalnych interfejsów.
paths: API/api_core.py, API/router.py, API/interfaces/
outcome: Moduły posiadają kontrolowane połączenia.
```

Stage 5 completion means that independently supplied local module handlers can
be registered before startup and invoked only through a validated, versioned
API request/response boundary. It does not mean HTTP, REST, a network server,
public exposure, persistence, agents, tasks, memory, authentication service or
integration into another project.

## 2. Explicit design decisions

```text
transport: synchronous in-process calls only
wire protocol: none
network listener: none
storage: none
third-party dependencies: none
configuration migration: none
database migration: none
Core/main modification: none
Stage 4 MessageBus integration: none
project integration: none
```

CONTINUUM remains a separate, runnable project. Future SSC integration is an
external, separately authorized compatibility task; this API must not import,
read, write or assume an SSC repository.

## 3. Exact implementation scope

After approval, only these production paths may be added:

```text
API/api_core.py
API/router.py
API/interfaces/contracts.py
```

Controller-owned tests are `TESTS/test_api_core.py`, `TESTS/test_api_router.py`,
`TESTS/test_api_interfaces.py`, `TESTS/test_api_integration.py`, and the later
live transition test. No `__init__.py`, framework, server, serializer,
configuration file, data model, database migration or adapter is authorized.

## 4. Public API

`API/interfaces/contracts.py` defines immutable slotted values:

```python
@dataclass(frozen=True, slots=True)
class ApiRequest:
    version: int
    request_id: str
    source: str
    target: str
    operation: str
    payload: Mapping[str, ApiValue]

@dataclass(frozen=True, slots=True)
class ApiResponse:
    version: int
    request_id: str
    status: ApiStatus
    payload: Mapping[str, ApiValue]
```

`ApiValue` has the same defensive immutable data boundary as Stage 4: exact
`None`, `bool`, `int`, `str`, nested tuples and immutable string-key mappings;
no bytes, float, callable, custom object or retained mutable input.

The only accepted version is exact integer `1`. Identifiers use:

```text
request_id: api_[0-9a-f]{32}
source/target: [a-z][a-z0-9_.-]{0,63}
operation: [a-z][a-z0-9_.-]{0,63}
```

Payload depth is at most 16, total nodes at most 4096 and canonical JSON UTF-8
size at most 1 MiB. Keys and strings reject Unicode control/private/surrogate
categories. The Stage 4 forbidden secret-key-name screen, including camelCase
and acronym boundaries, is reused as a closed local policy. This is not a
claim that payload values are secret-free.

`ApiStatus` contains exactly `OK` and `ERROR`. An `ERROR` response may only be
created by `ApiCore` from a closed public error code; handlers return only an
`ApiResponse` with status `OK`.

## 5. Router and handler contract

`API/router.py` defines:

```python
ApiHandler = Callable[[ApiRequest], ApiResponse]

class ApiRouter:
    def register(self, target: str, operation: str, handler: ApiHandler) -> None: ...
    def seal(self) -> None: ...
    def dispatch(self, request: ApiRequest) -> ApiResponse: ...
```

The route key is the exact pair `(target, operation)`. Registration is valid
only before sealing, is all-or-nothing and rejects duplicate pairs. There is no
wildcard, dynamic discovery, unregister, reflection, arbitrary import, route
expression or catch-all forwarding.

`dispatch` validates request identity and obtains one handler snapshot under
its lock. The handler is called exactly once. It must return an exact validated
`ApiResponse` with matching version/request ID and status `OK`. Ordinary
handler exceptions become the closed `HANDLER_FAILED` response; BaseException
propagates after cleanup. The router never exposes handler exception text.

## 6. ApiCore lifecycle

`API/api_core.py` defines:

```python
class ApiCore:
    def __init__(self, *, logger: logging.Logger | None = None) -> None: ...
    @property
    def state(self) -> ApiState: ...
    def register(self, target: str, operation: str, handler: ApiHandler) -> None: ...
    def start(self) -> None: ...
    def call(self, request: ApiRequest) -> ApiResponse: ...
    def close(self) -> None: ...
```

States are `CREATED`, `RUNNING`, `CLOSED`. Registration is only allowed in
`CREATED`; start seals the router, `RUNNING` start is a no-op, and close is
idempotent. `call` is allowed only in `RUNNING`. The creating PID is checked
before every public operation; a post-fork object rejects without dispatch.
One RLock serializes calls and lifecycle changes. Reentrant `register`,
`start`, `call` or `close` from a handler is rejected before mutation.

There are no worker threads, timeout, cancellation, queue, retry,
acknowledgement, deadline, rate limiter or cross-process delivery claim.

## 7. Closed public errors and logging

Closed error codes are:

```text
INVALID_TYPE, INVALID_FORMAT, INVALID_SHAPE, UNSUPPORTED_VERSION,
FORBIDDEN_KEY_NAME, PAYLOAD_DEPTH_EXCEEDED, PAYLOAD_NODE_LIMIT_EXCEEDED,
PAYLOAD_TOO_LARGE, NOT_RUNNING, CLOSED, PROCESS_VIOLATION,
REENTRANT_CALL, DUPLICATE_ROUTE, ROUTER_SEALED, UNKNOWN_ROUTE,
HANDLER_FAILED, INVALID_HANDLER_RESPONSE, RESPONSE_MISMATCH
```

API-originated invalid input and unknown routes return `ApiResponse(ERROR)`;
programming misuse such as a wrong exact top-level object raises `TypeError`.
`ApiCore` never returns handler exception messages, payload values, source,
target or operation in normal errors.

Logger `continuum.api` uses only `event`, `reason_code`, `request_id` and
`state`; it never changes root configuration or logs payloads, handler names,
paths, exception text, configuration, database values or secrets. Logging
failure cannot change routing or lifecycle behavior.

## 8. Boundaries and compatibility

The API is an internal local contract, not an external authorization boundary.
It neither claims to authenticate callers nor provides a network listener; an
external transport requires a later security-reviewed contract. It must not
modify or import `CORE`, `CONFIG`, `DATABASE`, `DATA`, `MESSAGE_SYSTEM`,
`main.py`, production build state, or any future subsystem.

The Stage 4 MessageBus remains an optional future adapter. This contract proves
controlled module connection directly through API contracts and deliberately
does not expose arbitrary Stage 4 receiver names.

## 9. Required tests

Tests must cover all valid fields and every boundary; defensive copying;
secret-key spelling/Unicode/camelCase screening; duplicate and sealed routes;
unknown route; valid cross-module request/response; handler exception,
BaseException and invalid/mismatched response; lifecycle, PID, reentrancy and
thread serialization; logging sanitation; no filesystem/network/thread/async,
database/configuration/Core/MessageBus import; full predecessor regression
with `ResourceWarning` fatal; and protected database/configuration hashes.

## 10. PASS, STOP and rollback

PASS requires the three binding paths, validated immutable values, sealed route
control, successful module-to-module call, closed failure behavior, no hidden
side effects and a full green regression. The outcome must be stated narrowly:
modules have controlled in-process connections through the Stage 5 API.

STOP if a network listener, public caller, credentials, configuration/database
migration, Stage 4 protocol change, Core composition, a third-party package or
any future-domain capability becomes required. Stop also on a failed test,
unbounded input, leaked data, or non-deterministic cleanup.

Rollback removes only newly created API files and their tests whose pre-state
was absent, then restores controller-owned state through its recorded
transition. It never changes validated Stage 0–4 artifacts or production data.

## 11. Review gate

This is a proposal only. Before source writes the controller must record
`STAGE_5_LOCAL_API_FOUNDATION`, persist approval and explicitly authorize
implementation. The separate CONTINUUM project boundary remains mandatory.
