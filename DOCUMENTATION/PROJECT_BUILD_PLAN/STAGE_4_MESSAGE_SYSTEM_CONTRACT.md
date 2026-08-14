# STAGE 4 MESSAGE SYSTEM CONTRACT

```text
contract_id: STAGE4_MESSAGE_SYSTEM_CONTRACT
contract_version: 1.1.0
stage: STAGE_4_MESSAGE_SYSTEM
source_stage: ETAP_4_MESSAGE_SYSTEM
proposed_substage: STAGE_4_IN_PROCESS_MESSAGE_BUS
substage_origin: CONTROLLER_DEFINED
source_substage_claim: NONE
scope: DESIGN_ONLY
implementation_authorized: false
context_package_sha256: 16d32b5d0c48a99524756abde1ad43e8fb0e8e4523ff367ed43ec89b25bfbcbe
legacy_14b_resolution: CONTINUUM_PROGRAMMING_TEAM_VIA_00A_00B
```

`STAGE_4_IN_PROCESS_MESSAGE_BUS` is a descriptive controller proposal. It does
not occur in the source documents. The controller must persist it and authorize
implementation before any source or test write.

## 1. Binding objective and minimum completion meaning

The exact ETAP 4 binding is:

```text
goal: Zbudowanie układu komunikacyjnego.
files:
  MESSAGE_SYSTEM/message_core.py
  MESSAGE_SYSTEM/router.py
  MESSAGE_SYSTEM/queue.py
  MESSAGE_SYSTEM/validator.py
functions:
  komunikacja modułów
  zdarzenia
  request/response
outcome: Moduły mogą się komunikować.
```

Stage 4 minimum completion means executable, in-process communication between
independent test components through one reviewed `MessageBus`:

1. one module sends a valid `REQUEST` to a registered second module;
2. the second module is invoked through validator → priority queue → router and
   returns a valid, correlated `RESPONSE` to the caller;
3. one source publishes an `EVENT` and all matching subscribers are invoked in
   deterministic registration order;
4. invalid, unknown-route, capacity, handler and correlation failures exhibit
   the exact no-side-effect/cleanup behavior in this contract;
5. the bus closes with no queued message or owned background resource.

Files alone, direct callback calls that bypass the four components, a mock bus,
or only a data class do not satisfy the outcome.

## 2. Design decisions

The proposed Stage 4 implementation is:

```text
transport: synchronous in-process Python calls
storage: volatile process memory only
wire/network protocol: none
background workers: none
third-party dependencies: none
protocol version: integer 1
message types: REQUEST, RESPONSE, EVENT
queue: bounded stable priority queue
default queue capacity: 1024 pending messages
delivery: one handler invocation attempt per accepted dispatch call
retry: none
dead letter: none
acknowledgement: none
timeout/cancellation: none
database integration: none
configuration migration: none
Core modification/automatic registration: none
```

Rationale:

- ETAP 4 requires local module communication, events and request/response, not
  durable or network delivery.
- Stage 3 schema v1 permits exactly its two existing tables and exposes no
  message repository. Using `foundation_records` would violate its domain.
- Stage 2 controls an exact configuration bundle with no message section.
- Stage 5 API and later Agent/Task/Memory/Knowledge/Security systems are not
  available and cannot be dependencies.
- A synchronous in-memory bus is the smallest implementation that proves the
  binding result without a cross-stage migration.

The design does not claim distributed, durable, authenticated, encrypted,
exactly-once, at-least-once, crash-recoverable or cross-process messaging.

## 3. Exact implementation artifacts

Only the four binding production files are created:

```text
MESSAGE_SYSTEM/message_core.py
MESSAGE_SYSTEM/router.py
MESSAGE_SYSTEM/queue.py
MESSAGE_SYSTEM/validator.py
```

No `__init__.py`, subpackage, message history, worker, delivery manager,
subscription manager, serializer, database migration, configuration file,
network adapter or API endpoint is added. Namespace-package imports are used.

Controller-defined test filenames are:

```text
TESTS/test_message_core.py
TESTS/test_message_router.py
TESTS/test_message_queue.py
TESTS/test_message_validator.py
TESTS/test_message_system_integration.py
TESTS/test_stage4_transition.py
```

The first five are implementation scope after authorization. The transition
test is controller-owned and is activated only with controlled state/result
updates.

## 4. Dependency DAG and ownership

```text
message_core.py: enums, immutable envelope, public errors/results, MessageBus
       ↑                    ↑                    ↑
validator.py          queue.py             router.py
pure validation       ordering/state       registry/handler invocation
       └────────────────────┴────────────────────┘
                         MessageBus
```

`validator.py`, `queue.py` and `router.py` import only public values/errors from
`message_core.py`. To avoid an import cycle, `MessageBus.__init__` performs
function-local imports of the three concrete components. Type-only imports use
`TYPE_CHECKING`. There is no public component/plugin injection API. Fault tests
may patch an already-owned underscore-private method under test control;
arbitrary structural plugins are not part of the contract.

The bus owns exactly one validator, queue and router. Callers do not receive raw
queue/router mutation handles from a bus.

## 5. Canonical value types

`MESSAGE_SYSTEM/message_core.py` defines:

```python
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import Enum, IntEnum
import logging


class MessageType(str, Enum):
    REQUEST = "REQUEST"
    RESPONSE = "RESPONSE"
    EVENT = "EVENT"


class MessagePriority(IntEnum):
    CRITICAL = 0
    HIGH = 1
    NORMAL = 2
    LOW = 3
    BACKGROUND = 4


class MessageBusState(str, Enum):
    CREATED = "CREATED"
    RUNNING = "RUNNING"
    ERROR = "ERROR"
    CLOSED = "CLOSED"


PayloadScalar = None | bool | int | str
PayloadValue = PayloadScalar | tuple["PayloadValue", ...] | Mapping[str, "PayloadValue"]


@dataclass(frozen=True, slots=True)
class Message:
    protocol_version: int
    message_id: str
    message_type: MessageType
    sender: str
    receiver: str | None
    topic: str | None
    correlation_id: str | None
    created_at: datetime
    priority: MessagePriority
    payload: Mapping[str, PayloadValue]

    def __post_init__(self) -> None: ...
```

An underscore-private cleanup phase flag may temporarily identify atomic enqueue
cleanup during one public call. It is not a public enum/state and is never
observable during a successful public call. Public `ERROR` is used only when
ownership cleanup cannot be proved; ordinary states are `CREATED`, `RUNNING`,
and `CLOSED`.

`Message.__post_init__` performs a defensive deep materialization:

- top-level payload must be a `Mapping` with exact `str` keys;
- every mapping is copied to a new `dict` then exposed through
  `MappingProxyType`;
- list and tuple inputs are copied recursively to tuples;
- accepted leaf exact types are `None`, `bool`, `int`, `str`; subclasses of
  `bool`, `int`, or `str` are rejected;
- no float, bytes, bytearray, memoryview, set, object, callable or custom leaf;
- input containers and nested values are never retained;
- cycles, depth above 16, more than 4096 aggregate keys/items/leaves, or an
  invalid value raise sanitized `MessageValidationError`;
- dataclass equality compares the immutable logical values.

This is defensive immutability, not canonical wire serialization. No JSON
encode/decode API is introduced in Stage 4.

## 6. Exact envelope validation

`MESSAGE_SYSTEM/validator.py` defines:

```python
class MessageValidator:
    def validate(self, message: Message) -> None: ...
```

Only exact `Message` instances are accepted; wrong type raises `TypeError`.
Successful validation returns exactly `None` and has no side effect.

Closed field rules:

```text
protocol_version: exact int, bool rejected, exactly 1
message_id: ASCII regex msg_[0-9a-f]{32}
sender/receiver endpoint: ASCII regex [a-z][a-z0-9_.-]{0,63}
topic: ASCII regex [a-z][a-z0-9_.-]{0,127}
correlation_id when present: same message_id regex
created_at: exact datetime, tzinfo non-null, utcoffset exactly zero
priority: exact MessagePriority
payload key: nonempty str, 1..128 Unicode code points, no Cc/Cf/Cs/Co/Cn
payload string: at most 8192 Unicode code points, no Cc/Cf/Cs/Co/Cn except LF
payload int: signed 64-bit range
payload depth/nodes: at most 16 / 4096
canonical compact JSON UTF-8 byte size of thawed payload: at most 1,048,576
```

Canonical size measurement is exactly `json.dumps` of a temporary thawed
dict/list/scalar tree with `ensure_ascii=False`, `sort_keys=True`,
`separators=(",", ":")`, `allow_nan=False`, encoded UTF-8. It is used only for
the bound and is not exposed as a protocol representation.

Cross-field rules:

| Type | receiver | topic | correlation_id |
|---|---|---|---|
| `REQUEST` | required endpoint | exactly `None` | exactly `None` |
| `RESPONSE` | required endpoint | exactly `None` | required request message ID |
| `EVENT` | exactly `None` | required topic | exactly `None` |

Unknown enum values, `SYSTEM`, `COMMAND`, `ERROR`, and `NOTIFICATION` are not
silently normalized; they are unsupported in the Stage 4 minimum.

Recursive payload key screening runs before other payload validation and before
logging. A key is Unicode-NFKC-normalized, then split at non-alphanumeric
separators, lower/digit-to-uppercase boundaries, and acronym-to-word boundaries
(`(?<=[A-Z])(?=[A-Z][a-z])`), then casefolded and compacted. This makes
`clientSecret`, `myAPIToken`, and `access_token` subject to the same screen.
Any token/compound equal to `secret`, `password`, `passwd`,
`token`, `credential`, `credentials`, `authorization`, `cookie`, `apikey`,
`accesskey`, `privatekey`, `clientsecret`, `accesstoken`, or `refreshtoken`
raises `FORBIDDEN_KEY_NAME`. Lists/tuples are traversed. This is a forbidden
key-name screen, not a guarantee that arbitrary values contain no secrets.

Validation order is exact: type → recursive forbidden-key screening → protocol
→ message ID → message type → sender → receiver/topic/correlation shape →
timestamp → priority → payload structural bounds → canonical byte bound.
First failure wins. No correction, trimming, case conversion, default insertion
or timestamp conversion occurs.

## 7. Public error contract

`message_core.py` defines:

```python
class MessageError(Exception):
    def __repr__(self) -> str: ...


class MessageValidationError(MessageError):
    field: str
    reason_code: str
    def __init__(self, field: str, reason_code: str) -> None: ...


class MessageBusStateError(MessageError):
    operation: str
    state: MessageBusState
    reason_code: str
    def __init__(self, operation: str, state: MessageBusState, reason_code: str) -> None: ...


class MessageQueueError(MessageError):
    reason_code: str
    def __init__(self, reason_code: str) -> None: ...


class MessageQueueFullError(MessageQueueError):
    def __init__(self) -> None: ...
class MessageQueueClosedError(MessageQueueError):
    def __init__(self) -> None: ...
class DuplicateQueuedMessageError(MessageQueueError):
    def __init__(self) -> None: ...
class MessageQueueEmptyError(MessageQueueError):
    def __init__(self) -> None: ...
class MessageQueueNotEmptyError(MessageQueueError):
    def __init__(self) -> None: ...


class MessageRoutingError(MessageError):
    reason_code: str
    def __init__(self, reason_code: str) -> None: ...


class UnknownEndpointError(MessageRoutingError):
    def __init__(self) -> None: ...
class DuplicateEndpointError(MessageRoutingError):
    def __init__(self) -> None: ...
class DuplicateSubscriptionError(MessageRoutingError):
    def __init__(self) -> None: ...


class HandlerExecutionError(MessageRoutingError):
    cause: Exception
    def __init__(self, cause: Exception) -> None: ...


class InvalidHandlerResultError(MessageRoutingError):
    def __init__(self) -> None: ...


class CorrelationError(MessageRoutingError):
    reason_code: str
    def __init__(self, reason_code: str) -> None: ...


@dataclass(frozen=True, slots=True, repr=False)
class EventDeliveryFailure:
    subscriber_index: int
    reason_code: str
    cause: Exception
    def __str__(self) -> str: ...
    def __repr__(self) -> str: ...


class EventDeliveryError(MessageRoutingError):
    report: "EventDeliveryReport"
    def __init__(self, report: "EventDeliveryReport") -> None: ...


class ReentrantDispatchError(MessageError):
    def __init__(self) -> None: ...
class MessageProcessViolationError(MessageError):
    def __init__(self) -> None: ...
```

Fixed subclasses take no untrusted identifier argument and set their exact
reason internally. `MessageRoutingError` is not directly raised. Source-file
declaration order is errors → enums/value/result types → `Message` →
`MessageBus`, so `Message.__post_init__` can raise the already-defined public
errors. Every production file begins with `from __future__ import annotations`;
forward annotations do not create runtime import cycles.

Closed validation fields:

```text
message
protocol_version
message_id
message_type
sender
receiver
topic
correlation_id
created_at
priority
payload
payload_key
response
```

Closed reason codes:

```text
INVALID_TYPE
UNSUPPORTED_VERSION
INVALID_FORMAT
INVALID_SHAPE
INVALID_TIMESTAMP
INVALID_PRIORITY
FORBIDDEN_KEY_NAME
PAYLOAD_DEPTH_EXCEEDED
PAYLOAD_NODE_LIMIT_EXCEEDED
PAYLOAD_TOO_LARGE
UNSUPPORTED_MESSAGE_TYPE
NOT_RUNNING
CLOSED
REENTRANT_DISPATCH
PROCESS_VIOLATION
QUEUE_FULL
QUEUE_CLOSED
QUEUE_EMPTY
QUEUE_NOT_EMPTY
DUPLICATE_QUEUED_ID
UNKNOWN_ENDPOINT
DUPLICATE_ENDPOINT
DUPLICATE_SUBSCRIPTION
REGISTRY_SEALED
HANDLER_FAILED
INVALID_HANDLER_RESULT
CORRELATION_MISMATCH
RESPONSE_ROUTE_MISMATCH
EVENT_DELIVERY_FAILED
INTERNAL_CLEANUP_FAILED
```

Public messages, `str`, `repr`, and logs expose only class names and closed
fields/reasons. Causes remain programmatic diagnostic objects and may contain
handler detail when deliberately inspected; they are never interpolated or
logged. `EventDeliveryFailure` normal representations omit `cause`.

## 8. Queue contract

`MESSAGE_SYSTEM/queue.py` defines:

```python
@dataclass(frozen=True, slots=True)
class QueuedMessage:
    sequence: int
    message: Message


class MessageQueue:
    def __init__(self, capacity: int = 1024) -> None: ...

    @property
    def capacity(self) -> int: ...

    @property
    def size(self) -> int: ...

    @property
    def is_closed(self) -> bool: ...

    def put(self, message: Message) -> int: ...

    def get(self) -> QueuedMessage: ...

    def close(self) -> None: ...
```

Constructor capacity must have exact type `int`, bool rejected, range
`1..65536`; invalid input raises `TypeError` or `ValueError` before state
creation. The queue owns one `RLock`, a heap, a monotonic insertion sequence
starting at zero, and the set of IDs currently queued.

Ordering key is exactly `(int(message.priority), sequence)`. Lower priority
integer is selected first; equal priority is strict FIFO. This intentionally
permits starvation of lower priorities under an unending higher-priority load;
fair scheduling is future scope.

`put` validates exact `Message` type, rejects closed/full/duplicate-current-ID
without mutation, stores one `QueuedMessage`, increments sequence only after
successful insertion, and returns that sequence. `get` removes/returns the next
item and removes its ID from the current-ID set. Empty raises, never blocks.

`close` succeeds only while empty, becomes closed, and is idempotent when
already closed. Nonempty close raises `QUEUE_NOT_EMPTY` without discarding.
There is no wait, timeout, drop, overwrite, spill, retry, acknowledgement,
consumer thread or persistence.

Duplicate-ID policy is deliberately narrow: duplicates concurrently present in
the same queue are rejected. After an item is removed/completed, resubmitting
the same ID is a new call and is permitted. The system does not claim semantic
idempotency; callers own globally unique ID generation.

## 9. Router, registry and handler contract

`MESSAGE_SYSTEM/router.py` defines:

```python
from collections.abc import Callable

MessageHandler = Callable[[Message], Message | None]


@dataclass(frozen=True, slots=True)
class EventDeliveryReport:
    message_id: str
    attempted: int
    delivered: int
    failures: tuple[EventDeliveryFailure, ...]


class MessageRouter:
    def __init__(self, validator: MessageValidator, *, logger: logging.Logger | None = None) -> None: ...

    @property
    def is_sealed(self) -> bool: ...

    def register_endpoint(self, name: str, handler: MessageHandler) -> None: ...

    def subscribe(self, topic: str, subscriber: str, handler: MessageHandler) -> None: ...

    def seal(self) -> None: ...

    def route_request(self, request: Message) -> Message: ...

    def route_event(self, event: Message) -> EventDeliveryReport: ...
```

Registry decisions:

- names/topics use the Section 6 grammar;
- handler must be callable; access/invocation errors are sanitized;
- an endpoint name is unique globally;
- subscription key is `(topic, subscriber)` and is unique;
- subscription order is successful registration order per topic;
- registration/subscription is allowed only before `seal()`;
- `seal()` is idempotent and registries never reopen;
- no unregister, wildcard, filter, route expression, broadcast endpoint, group,
  dynamic discovery or future-module import exists.

`route_request` validates again, requires `REQUEST`, snapshots the exact handler,
calls it exactly once, and requires an exact `Message` response. It validates
the response and requires:

```text
type == RESPONSE
correlation_id == request.message_id
response.sender == request.receiver
response.receiver == request.sender
response.message_id != request.message_id
topic is None
```

Mismatch raises without rewriting the response. `None` or another result type
is `INVALID_HANDLER_RESULT`. Ordinary handler `Exception` is wrapped as
`HANDLER_FAILED`; no response is fabricated. `BaseException` is propagated
unchanged after bus cleanup.

`route_event` validates and requires `EVENT`, snapshots subscribers before the
first callback, and calls each once in registration order. Zero subscribers is
a successful report `(attempted=0, delivered=0, failures=())`. Every handler
must return exactly `None`; another result is an ordinary delivery failure.
Ordinary `Exception` is captured as one failure and later subscribers continue.
After all callbacks, no failures returns the report; any failure raises
`EventDeliveryError` containing the complete report. A `BaseException` stops
later delivery and propagates unchanged after bus cleanup; it is not converted
to a successful/partial report.

Subscriber names are not exposed in failure objects or logs; stable
`subscriber_index` is the zero-based position in the publication snapshot.

## 10. MessageBus facade API

`message_core.py` defines:

```python
class MessageBus:
    def __init__(
        self,
        *,
        capacity: int = 1024,
        logger: logging.Logger | None = None,
    ) -> None: ...

    @property
    def state(self) -> MessageBusState: ...

    @property
    def queue_depth(self) -> int: ...

    def register_endpoint(self, name: str, handler: Callable[[Message], Message | None]) -> None: ...

    def subscribe(
        self,
        topic: str,
        subscriber: str,
        handler: Callable[[Message], Message | None],
    ) -> None: ...

    def start(self) -> None: ...

    def request(self, message: Message) -> Message: ...

    def publish(self, message: Message) -> EventDeliveryReport: ...

    def close(self) -> None: ...

    def __enter__(self) -> "MessageBus": ...

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> bool: ...
```

Construction validates capacity/logger, creates one RLock, records `os.getpid`,
and constructs the validator, queue and router without threads or filesystem
effects. Logger accepts `logging.Logger` subclasses.

Registration methods are valid only in `CREATED`. `start()` seals the router,
transitions CREATED→RUNNING and returns exactly `None`; RUNNING start is a no-op,
CLOSED start raises. Context entry starts and returns self.

`request` accepts only REQUEST and returns its response. `publish` accepts only
EVENT and returns a full-success report or raises partial-failure error. A
RESPONSE cannot be submitted independently, so orphan/duplicate/late responses
do not enter the bus. Responses exist only as the synchronous return from a
request handler.

For either dispatch, under the bus RLock:

1. PID, state and reentrancy gates;
2. full validation before queue mutation;
3. queue `put`;
4. queue `get`, which must return the same message/sequence because the bus
   serializes dispatch calls;
5. set dispatch-active phase;
6. call the corresponding router operation;
7. clear dispatch-active in `finally`;
8. assert queue depth returned to its pre-call value (normally zero);
9. return or raise the selected public result.

If a fault-injected owned queue fails after successful `put` but before normal
`get`, the bus enters its internal cleanup phase and removes only the exact
inserted item through an underscore-private ownership token. If removal cannot
be proven, it stores that token, enters public `ERROR`, retains the queue, and
raises `INTERNAL_CLEANUP_FAILED`; it never dispatches an uncertain item. The
token is exactly `(sequence, message_id, Message object identity)`.
Queue-private `_cancel_owned(token) -> bool` removes only an exact still-present
heap entry and returns true; false means ownership cannot be proved and changes
nothing. From ERROR only `close()` is permitted. It retries `_cancel_owned`;
on true it requires an empty queue, closes it and reaches CLOSED, while false
retains ERROR/token and raises again. Successful cleanup is recorded and never
repeated. This is a private fault seam, not a public queue API.

No handler is called before successful validation and dequeue. There is one
handler attempt, no retry. Queue acceptance is not delivery acknowledgement;
successful request means a valid response returned, and successful event means
all snapshotted subscribers returned `None`.

## 11. Lifecycle and shutdown

External state behavior:

| State | register/subscribe | start | request/publish | close |
|---|---|---|---|---|
| `CREATED` | allowed | → RUNNING | `NOT_RUNNING` | close empty queue → CLOSED |
| `RUNNING` | `REGISTRY_SEALED` | no-op | allowed | serialize after current dispatch, require empty, → CLOSED |
| `ERROR` | state error | state error | state error | retry exact owned cleanup; CLOSED only after proof |
| `CLOSED` | `CLOSED` | `CLOSED` | `CLOSED` | no-op |

The bus holds its RLock across one complete synchronous dispatch, including
handler calls. Consequently another thread's dispatch/close waits for that
call to finish. The bus creates no condition variable, worker or shutdown wait
loop. Handler duration is caller/module responsibility and may make an API call
block; Stage 4 provides no timeout or forced cancellation.

State-error reason selection is exact: dispatch in CREATED → `NOT_RUNNING`;
any mutating/non-close operation in ERROR → `INTERNAL_CLEANUP_FAILED`; any
operation other than idempotent close/read-only properties in CLOSED → `CLOSED`;
registration/subscription in RUNNING → `REGISTRY_SEALED`.

Calling register, subscribe, start, request, publish, or close recursively from
a handler is rejected before mutation with `ReentrantDispatchError`. Read-only
`state` and `queue_depth` remain observable. This rule avoids deadlock and
ambiguous nested response/event order.

`close()` never drops a message. Under normal bus ownership the queue is empty
at every public-call boundary. If fault injection leaves exact owned state
uncertain, ERROR close follows the token algorithm and never discards another
item. Context exit calls close, returns
`False`, and never suppresses caller exceptions. A close failure while another
exception is active is chained and does not claim successful cleanup.

## 12. Ordering, delivery, idempotency and backpressure

The exact guarantee is local synchronous **single-attempt delivery**:

- validation and queue acceptance occur before handler invocation;
- each accepted request invokes exactly its selected endpoint once;
- each accepted event invokes each publication-snapshot subscriber at most once;
- no automatic retry occurs after any handler outcome;
- successful return proves processing as defined by the handler result contract;
- process crash may lose any in-memory message/result;
- resubmission is a distinct call and may invoke handlers again.

This is not distributed “at-most-once” because crash/remote ambiguity does not
exist in the selected transport, and it is not idempotency. Handlers own domain
idempotency in later stages.

Queue order is priority then FIFO. Bus dispatch is serialized; order among calls
already waiting on the RLock is the runtime's lock-acquisition order and is not
claimed deterministic across racing threads. Once a call acquires the bus lock,
it completes before the next dispatch.

Capacity is pending-message count. Overflow rejects the new message before
handler invocation and preserves existing entries. Backpressure is immediate
exception only: no blocking queue wait, dropping, overwrite or disk spill.

## 13. Concurrency and process boundary

- `MessageBus`, `MessageQueue`, and `MessageRouter` each own one RLock.
- Lock order is bus → queue or router. Queue/router never call back into bus.
- Router snapshots event handlers while locked, then the bus lock remains held
  while callbacks run; router does not hold its registry lock during callbacks.
- The bus supports calls from multiple threads, serialized as Section 12.
- Standalone queue methods are thread-safe and linearizable.
- Registry mutation is unavailable after start, so routing snapshots are stable.
- The creating PID is checked by every public bus operation/property before
  state access. A post-fork instance raises `PROCESS_VIOLATION` and performs no
  callback or cleanup mutation.
- Cross-process communication/sharing is unsupported. Each process may create
  an independent bus, but their registries/queues/messages do not interact.
- No async API, coroutine scheduling, pool or background thread is introduced.

Tests include deterministic barriers for multi-thread serialization and close
races, and a fork-capable subprocess rejection test where supported. They do
not claim inter-process delivery.

## 14. Request/response decisions

Stage 4 implements one synchronous response per request. The caller invokes
`request()` and receives the response or a closed failure. There is:

```text
no timeout parameter
no cancellation
no future/promise
no asynchronous acceptance
no streaming/partial response
no response registry
no late/orphan response
no automatic ERROR message
```

Correlation and reciprocal routes are mandatory under Section 9. The response
payload has no Stage-4 business schema; it remains a bounded immutable mapping.
An application-level success/failure field, if desired later, belongs to a
future protocol contract and is not inferred or rewritten here.

If bounded timeout behavior becomes required, STOP: enforcing it safely would
require a worker/async execution and cancellation/late-result ownership model.

## 15. Event decisions

An event is an immutable fact message routed by exact topic. Publication uses a
registration-order snapshot. There are no wildcard topics, source/project
filters, replay, event store, derived events, automatic reactions or event
analysis.

Zero-subscriber publication is successful because an event need not have a
consumer. Ordinary subscriber failure does not prevent remaining snapshot
subscribers from receiving the event, but the overall call raises with a report
and is never logged/returned as full success. Failed delivery is not retried.

Subscription registration does not authenticate a subscriber and event sender
does not prove identity. Those fields are routing labels inside one trusted
process boundary only.

## 16. Database and persistence decision

Database integration is explicitly deferred. Stage 4 must not:

- import `DATABASE` production modules;
- add or alter SQLite tables, migration registry, schema version or validation;
- write messages/history into `foundation_records`;
- touch production database, lock or sidecars;
- claim durable queues, history, replay or crash recovery.

Message lifetime ends with process/bus memory. A future durable-message task
requires a reviewed Stage 3 schema migration and full recovery/compatibility
contract. The narrative Message History document is architectural future scope,
not ETAP 4 minimum authority.

## 17. Configuration and Core integration decision

No configuration migration occurs. Capacity `1024`, protocol `1`, size limits,
priority order and behavior are reviewed code constants/public constructor
input, not environment/config inputs. No `message_config.json`, runtime key,
environment override or configuration loader field is added.

`MessageBus` does not implement Stage 1 `RuntimeModule` in Stage 4. It has its
own explicit start/close API and is injected directly into test components.
Reason: Core context exposes no message configuration/service registry, and
automatic composition is not part of ETAP 4. `CORE`, `SystemCore`, `main.py`
and runtime bootstrap remain unchanged. A later integration task may wrap the
bus in a RuntimeModule without altering this message protocol.

## 18. Security boundary

- All messages are validated before enqueue/routing.
- Payload is data only; it is never evaluated, imported, formatted into code,
  SQL, paths, environment variables or logger format strings.
- Route/topic values select only exact pre-registered in-memory callbacks.
- Defensive copies prevent caller mutation after construction.
- Bounds limit payload depth, nodes, strings, integers, encoded bytes, endpoint
  and topic sizes.
- Forbidden secret-key-name screening occurs recursively before routing/logging.
- No credentials, tokens, keys or production secrets appear in code/tests.
- Sender/receiver/subscriber labels are not authentication or authorization.
- No signature, encryption, authorization, TLS or key-management claim exists.
- Security-sensitive commands and external/untrusted transports STOP pending
  future Security/API contracts.

The contract cannot guarantee payload values are secret-free. Callers must not
send secrets because Stage 4 provides neither encryption nor access control.

## 19. Logging contract

Default logger is `continuum.message`. Injected loggers may be
`logging.Logger` subclasses. The implementation uses standard logger methods or
local `makeRecord`/`handle`, never `basicConfig`, root logger changes, handler
changes, global factories or environment configuration.

Closed events:

```text
message_bus.started
message_bus.closed
message.accepted
message.request_completed
message.event_completed
message.operation_failed
message.registration_added
message.subscription_added
```

Allowed structured fields:

```text
event
operation
reason_code
message_id
message_type
priority
queue_depth
delivery_count
failure_count
```

Forbidden content includes payload/key/value data, sender, receiver, topic,
subscriber label, response content, arbitrary input, exception string/repr,
traceback, configuration, environment, secrets and authentication data.

`message_id` is allowed only after validation. A logging `Exception` is caught
and ignored so it cannot change validation, routing, delivery result or cleanup;
`BaseException` is not swallowed. Logging is observability, not audit history.

## 20. Exact public-operation behavior

| Operation | Invalid state/input | Outcome |
|---|---|---|
| Message construction | invalid payload graph | `MessageValidationError` with no retained input |
| validator `validate` | wrong object type | `TypeError` |
| validator `validate` | first invalid field | exact sanitized validation error |
| queue constructor | bad capacity type/range | `TypeError` / `ValueError` |
| queue `put` | closed/full/current duplicate | corresponding queue error, no mutation |
| queue `get` | empty | `QUEUE_EMPTY`, no mutation |
| queue `close` | nonempty | `QUEUE_NOT_EMPTY`, unchanged |
| endpoint registration | invalid name/handler | `TypeError` or validation/routing error |
| endpoint registration | duplicate/sealed | `DUPLICATE_ENDPOINT` / `REGISTRY_SEALED` |
| subscription | duplicate/sealed | `DUPLICATE_SUBSCRIPTION` / `REGISTRY_SEALED` |
| bus registration | not CREATED | state error, no registry mutation |
| bus `start` | CREATED/RUNNING/CLOSED | run/no-op/CLOSED error |
| `request`/`publish` | wrong exact type | `TypeError` before state mutation |
| dispatch | post-fork | `PROCESS_VIOLATION` before validation |
| dispatch | not RUNNING | `NOT_RUNNING`/`CLOSED` before validation |
| dispatch | reentrant | `REENTRANT_DISPATCH` before queue mutation |
| dispatch | invalid envelope | validation error; queue/router untouched |
| request | unknown endpoint | dequeue completed, `UNKNOWN_ENDPOINT`, no callback |
| request | handler Exception | one call, dequeue completed, sanitized handler error |
| request | handler BaseException | dequeue/dispatch flag cleanup, original propagates |
| request | invalid/mismatched response | exact result/correlation error, no correction |
| event | zero subscribers | successful zero report |
| event | ordinary partial failures | all later subscribers attempted, `EventDeliveryError` |
| event | subscriber BaseException | later delivery stops; cleanup then original propagates |
| bus `close` | CREATED/RUNNING | empty queue closes; current dispatch serialized first |
| bus `close` | CLOSED | no-op |
| context exit | caller exception | close then return false; never suppress |

Input validation precedence is PID → lifecycle/reentrancy → exact public
argument type → envelope validation → capacity → route/handler/result. Queue
cleanup occurs before selecting the final public handler/result exception.

## 21. Test matrix

### Message and validator

1. every valid message type and cross-field shape;
2. every exact type, regex, UTC, enum, depth, node, string/int/byte bound;
3. protocol 0/2/bool and unsupported type rejection;
4. recursive mapping/list copying, tuple conversion and mapping proxies;
5. mutation of source containers cannot change a message;
6. cycle/custom object/float/bytes/control character rejection;
7. canonical byte limit immediately below/at/above the boundary;
8. forbidden key spelling, separators, camelCase/acronym boundaries, Unicode
   normalization, nesting and list traversal; ordinary values are not falsely
   claimed screened;
9. deterministic first-error precedence and sanitized str/repr.

### Queue

10. capacity validation and exact full boundary;
11. all five priority levels and stable FIFO ties;
12. current duplicate ID, removal, then permitted resubmission;
13. empty get, nonempty close, close idempotency and use after close;
14. sequence increments only on successful put;
15. multi-thread put/get linearizability with deterministic barriers;
16. no block/drop/overwrite and no background resource.

### Router

17. endpoint grammar, duplicate and sealed registry;
18. subscription uniqueness and exact registration order;
19. request success and exact reciprocal correlation checks;
20. `None`, wrong type, response ID reuse and every route mismatch;
21. unknown endpoint with no handler call;
22. handler Exception sanitization/cause retention and BaseException behavior;
23. events with zero/one/multiple subscribers;
24. event ordinary partial failure continues and reports exact indices/order;
25. event invalid return is failure; BaseException stops later subscribers;
26. callback cannot mutate snapshotted registries.

### MessageBus/integration

27. construction side-effect free, start/close/context idempotency;
28. exact external state table and registration gates;
29. validator precedes queue/router under ordered mocks;
30. priority queue is traversed in every successful dispatch;
31. module A request → module B handler → correlated response acceptance proof;
32. source event → deterministic subscribers acceptance proof;
33. reentrant request/publish/register/close rejected before mutation;
34. multi-thread calls serialized; no duplicate concurrent handler execution;
35. close race waits for current bounded test handler then closes empty;
36. post-fork public operation rejection where fork is supported;
37. queue put/get fault injection, exact-item cleanup, poison on uncertain
   cleanup and no handler invocation;
38. queue depth returns to pre-call value on success, Exception and
   BaseException;
39. logging failure does not change result/cleanup;
40. messages/payloads/routes/subscribers/causes absent from logs and normal
   errors; root logger/handlers/factory unchanged;
41. no filesystem, database, config, network, thread or async side effect;
42. resubmission semantics prove no idempotency claim/retry.

### Regression and transition

43. all predecessor tests pass with fatal `ResourceWarning`;
44. Core runtime start/shutdown snapshots unchanged;
45. ConfigurationLoader bundle and exact config files unchanged;
46. Database schema v1, proof record, database/lock hashes and no sidecars
   unchanged by Message tests;
47. `main.py --status` behavior remains compatible;
48. historical Stage 0–3 artifact tests remain evidence-based;
49. live Stage 4 transition assertions reside only in controller-owned
   `test_stage4_transition.py` after controller update;
50. no future-domain imports/files/API behavior.

All tests are offline and deterministic. Handler wait tests use events/barriers
with explicit bounded test timeouts; production MessageBus itself offers no
handler timeout. Tests must not depend on garbage collection.

## 22. Historical/current-state migration

No predecessor source/test migration is required for the Message implementation.
Existing Stage 0–3 transition tests retain historical artifact truth and must
not be rewritten to assert mutable Stage 4 live state.

The Stage 4 controller transition test is a new current-state layer. It may be
activated only when the controller persists the approved substage/authorization
before implementation, and later updated after validated completion. Full suite
must pass both before and after controller completion update.

Pinned predecessor evidence includes:

```text
STAGE_4_MESSAGE_SYSTEM_CONTEXT_PACKAGE.md
  16d32b5d0c48a99524756abde1ad43e8fb0e8e4523ff367ed43ec89b25bfbcbe
STAGE_3_DATABASE_FOUNDATION_CONTRACT.md
  3ba162b224a6db0c1756e53e911ad18c269764c3f9248244fa9e4fec2afdf2e5
03_STAGE_3_COMPLETION_RESULT_PACKAGE.json
  24991f5fc7d6daa48bc5415fd5d9846f33e0b8596d840891f553e6e08709803b
03_STAGE_3_COMPLETION_WORKING_HANDOFF.json
  05408dd43e9db9d0af58cd6381c71f502d52c271088044d957cd25b1a6ac7d07
03_STAGE_3_FINALIZATION_VALIDATION_RECEIPT.json
  f10fa36188af9ea7241dff6b226249d740338abd7e6caad55d72650cb590381c
```

The controller records fresh preimplementation hashes for protected live files
and production database/lock before authorization. Historical reports/contracts
are never edited to describe Stage 4.

## 23. Allowed and protected scope

Implementation-allowed after explicit controller authorization:

```text
MESSAGE_SYSTEM/message_core.py
MESSAGE_SYSTEM/router.py
MESSAGE_SYSTEM/queue.py
MESSAGE_SYSTEM/validator.py
TESTS/test_message_core.py
TESTS/test_message_router.py
TESTS/test_message_queue.py
TESTS/test_message_validator.py
TESTS/test_message_system_integration.py
```

Controller-owned:

```text
DOCUMENTATION/PROJECT_BUILD_PLAN/STAGE_4_MESSAGE_SYSTEM_CONTRACT.md
TESTS/test_stage4_transition.py
RUNTIME/current_build_state.json
README.md current-state section
Stage 4 Result Packages, validation receipts and Working Handoffs
```

Protected:

```text
CORE/**
CONFIG/**
DATABASE/**
DATA/**
main.py
VERSION
requirements.txt
all existing Stage 0–3 tests, reports, handoffs, contracts and receipts
master/source documentation
API/**
AGENT_SYSTEM/**
TASK_SYSTEM/**
MEMORY_SYSTEM/**
KNOWLEDGE_SYSTEM/**
MODEL_SYSTEM/**
SECURITY/**
WORKFLOW_ENGINE/**
EVOLUTION_ENGINE/**
```

`MESSAGE_SYSTEM/.gitkeep` may remain or be removed only if ordinary repository
policy requires it; retaining it is preferred because removal is unnecessary.

## 24. Implementation task decomposition

1. SENIOR_REVIEWER approves this design without findings.
2. Controller persists the controller-defined substage
   `STAGE_4_IN_PROCESS_MESSAGE_BUS`, contract and implementation authorization.
3. Record protected/predecessor hashes and baseline full-suite result.
4. Add `message_core.py` value/error types and pure immutability tests.
5. Add deterministic validator and exhaustive boundary tests.
6. Add bounded priority queue and standalone concurrency/state tests.
7. Add sealed router/registry, request and event tests.
8. Complete MessageBus facade, lifecycle, cleanup and integration proof.
9. Run security/logging/fault/concurrency tests.
10. Run full suite with fatal `ResourceWarning` and status regression.
11. Verify no protected/config/database/filesystem/future-stage mutation.
12. Create execution Result Package with actual hashes, commands and exit codes.
13. Independent validation.
14. Controller completes the substage and runs post-update full regression.
15. Create Working Handoff.
16. Separately assess all binding Stage 4 requirements; substage completion does
    not automatically authorize Stage 5.

## 25. PASS criteria

PASS requires all of the following:

- exactly the four binding production files implement the reviewed contract;
- canonical immutable messages and fail-closed validation pass every bound;
- bounded priority/FIFO queue and immediate backpressure pass;
- sealed direct endpoint and event subscription routing pass;
- module-to-module request/valid correlated response proof passes;
- zero/one/multiple/partial-failure event proof passes;
- exact lifecycle, reentrancy, concurrency, process and cleanup rules pass;
- no handler is invoked for an invalid/unaccepted message;
- no retries, hidden workers, persistence or unclaimed delivery semantics;
- normal errors/logs do not leak payload/routes/subscribers/causes/secrets;
- no Stage 2 config or Stage 3 schema/data migration;
- no Core/main/API/Security/future-domain implementation;
- all new tests and complete predecessor regression pass with resource warnings
  fatal before and after controller completion update;
- production database proof and protected hashes remain intact;
- independent reviewer/validator returns PASS;
- Result Package and Working Handoff bind actual evidence.

The validated outcome must explicitly state that modules can communicate
**within one process through the Stage 4 synchronous bus**. It must not broaden
that result to distributed/durable communication.

## 26. STOP criteria

STOP if:

- substage/contract/implementation is not controller-persisted and authorized;
- reviewer returns anything other than APPROVED;
- durable/history/replay behavior is required without Stage 3 migration;
- message configuration is required without Stage 2 migration;
- Core automatic composition or main CLI wiring is made a requirement without
  separately named authorization;
- timeout, cancellation, async, streaming, worker, retry, acknowledgement,
  dead-letter or fairness becomes required;
- authentication, authorization, signature or encryption becomes required;
- API/network/external untrusted transport or future-domain behavior is needed;
- the four-file boundary cannot implement the reviewed API without another
  production file;
- payload bounds, deterministic cleanup or secret/log non-disclosure fail;
- tests touch production database/config/build-control evidence;
- any targeted/full/post-update test or independent validation fails.

## 27. Rollback

Before implementation, record absence/presence/hash/mode for every allowed path
and protected hashes listed by the controller.

Rollback order:

1. stop/close all test buses and prove no handler thread/process remains;
2. verify all Message queues are empty and no filesystem/database side effect
   occurred;
3. remove only the newly created five implementation test files and four
   Message production files whose pre-state proved absence;
4. retain `.gitkeep` and never delete the `MESSAGE_SYSTEM` directory;
5. restore controller-owned transition/state/report files only through the
   controller's recorded transition rollback;
6. verify exact predecessor/protected hashes and production database proof;
7. rerun the complete predecessor suite with fatal resource warnings.

No database/config rollback exists because this contract authorizes no such
mutation. Never use destructive repository reset or alter historical evidence.

## 28. Unknowns and intentionally deferred work

Deferred without creating Stage 4 PASS gaps:

- COMMAND, NOTIFICATION, ERROR and SYSTEM message types;
- canonical JSON/wire serialization and compatibility negotiation;
- async/streaming request responses, timeout and cancellation;
- retries, acknowledgement, dead-letter, replay and durable history;
- distributed broker/network/API transports;
- wildcard/filter/group routing and dynamic unregister;
- fair scheduling/starvation prevention;
- authentication, authorization, signing and encryption;
- audit log/history/analytics/knowledge extraction;
- RuntimeModule wrapper and application composition;
- domain payload schemas and idempotency rules.

These require later reviewed contracts and cannot be silently added during
implementation.

## 29. Review request

```text
REVIEW_TARGET: STAGE4_MESSAGE_SYSTEM_CONTRACT v1.1.0
BINDING_SOURCE: ETAP_4_MESSAGE_SYSTEM
PROPOSED_SUBSTAGE: STAGE_4_IN_PROCESS_MESSAGE_BUS
SUBSTAGE_PROVENANCE: CONTROLLER_DEFINED
TRANSPORT: SYNCHRONOUS_IN_PROCESS
PERSISTENCE: NONE
CONFIG_MIGRATION: NONE
DATABASE_MIGRATION: NONE
CORE_INTEGRATION: EXPLICITLY_DEFERRED
MESSAGE_TYPES: REQUEST RESPONSE EVENT
DELIVERY: ONE_LOCAL_HANDLER_ATTEMPT_NO_RETRY
REQUEST_RESPONSE: SYNCHRONOUS_EXACT_CORRELATION
EVENTS: REGISTRATION_ORDER_SNAPSHOT_WITH_PARTIAL_FAILURE_REPORT
FUTURE_STAGE_SCOPE: PROHIBITED
DESIGN_STATUS: PROPOSED_FOR_SENIOR_REVIEW
IMPLEMENTATION_STATUS: NOT_STARTED
IMPLEMENTATION_AUTHORIZED: NO
NEXT_ALLOWED_ACTION: SENIOR_REVIEWER_DECISION
```
