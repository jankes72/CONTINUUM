"""Synchronous, in-process Stage 4 message bus public surface."""

from __future__ import annotations

import logging
import os
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import Enum, IntEnum
from types import MappingProxyType
from typing import Any


class MessageError(Exception):
    """Base class whose rendering never includes untrusted message content."""

    def __repr__(self) -> str:
        return f"{type(self).__name__}()"


class MessageValidationError(MessageError):
    def __init__(self, field: str, reason_code: str) -> None:
        self.field, self.reason_code = field, reason_code
        super().__init__(f"{type(self).__name__}:{field}:{reason_code}")


class MessageBusStateError(MessageError):
    def __init__(self, operation: str, state: "MessageBusState", reason_code: str) -> None:
        self.operation, self.state, self.reason_code = operation, state, reason_code
        super().__init__(f"{type(self).__name__}:{operation}:{reason_code}")


class MessageQueueError(MessageError):
    def __init__(self, reason_code: str) -> None:
        self.reason_code = reason_code
        super().__init__(f"{type(self).__name__}:{reason_code}")


class MessageQueueFullError(MessageQueueError):
    def __init__(self) -> None: super().__init__("QUEUE_FULL")
class MessageQueueClosedError(MessageQueueError):
    def __init__(self) -> None: super().__init__("QUEUE_CLOSED")
class DuplicateQueuedMessageError(MessageQueueError):
    def __init__(self) -> None: super().__init__("DUPLICATE_QUEUED_ID")
class MessageQueueEmptyError(MessageQueueError):
    def __init__(self) -> None: super().__init__("QUEUE_EMPTY")
class MessageQueueNotEmptyError(MessageQueueError):
    def __init__(self) -> None: super().__init__("QUEUE_NOT_EMPTY")


class MessageRoutingError(MessageError):
    def __init__(self, reason_code: str) -> None:
        self.reason_code = reason_code
        super().__init__(f"{type(self).__name__}:{reason_code}")


class UnknownEndpointError(MessageRoutingError):
    def __init__(self) -> None: super().__init__("UNKNOWN_ENDPOINT")
class DuplicateEndpointError(MessageRoutingError):
    def __init__(self) -> None: super().__init__("DUPLICATE_ENDPOINT")
class DuplicateSubscriptionError(MessageRoutingError):
    def __init__(self) -> None: super().__init__("DUPLICATE_SUBSCRIPTION")
class InvalidHandlerResultError(MessageRoutingError):
    def __init__(self) -> None: super().__init__("INVALID_HANDLER_RESULT")
class CorrelationError(MessageRoutingError):
    def __init__(self, reason_code: str) -> None: super().__init__(reason_code)
class ReentrantDispatchError(MessageError):
    def __init__(self) -> None: super().__init__("ReentrantDispatchError:REENTRANT_DISPATCH")
class MessageProcessViolationError(MessageError):
    def __init__(self) -> None: super().__init__("MessageProcessViolationError:PROCESS_VIOLATION")


class HandlerExecutionError(MessageRoutingError):
    def __init__(self, cause: Exception) -> None:
        self.cause = cause
        super().__init__("HANDLER_FAILED")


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


PayloadValue = None | bool | int | str | tuple["PayloadValue", ...] | Mapping[str, "PayloadValue"]


def _copy_payload(value: Any, seen: set[int], depth: int, counter: list[int]) -> PayloadValue:
    if depth > 16:
        raise MessageValidationError("payload", "PAYLOAD_DEPTH_EXCEEDED")
    if type(value) in (type(None), bool, int, str):
        counter[0] += 1
        if counter[0] > 4096:
            raise MessageValidationError("payload", "PAYLOAD_NODE_LIMIT_EXCEEDED")
        return value
    if isinstance(value, Mapping):
        marker = id(value)
        if marker in seen:
            raise MessageValidationError("payload", "INVALID_SHAPE")
        seen.add(marker)
        copied: dict[str, PayloadValue] = {}
        for key, nested in value.items():
            if type(key) is not str:
                raise MessageValidationError("payload_key", "INVALID_TYPE")
            counter[0] += 1
            if counter[0] > 4096:
                raise MessageValidationError("payload", "PAYLOAD_NODE_LIMIT_EXCEEDED")
            copied[key] = _copy_payload(nested, seen, depth + 1, counter)
        seen.remove(marker)
        return MappingProxyType(copied)
    if type(value) in (list, tuple):
        marker = id(value)
        if marker in seen:
            raise MessageValidationError("payload", "INVALID_SHAPE")
        seen.add(marker)
        result = tuple(_copy_payload(item, seen, depth + 1, counter) for item in value)
        seen.remove(marker)
        return result
    raise MessageValidationError("payload", "INVALID_TYPE")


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

    def __post_init__(self) -> None:
        if not isinstance(self.payload, Mapping):
            raise MessageValidationError("payload", "INVALID_TYPE")
        copied = _copy_payload(self.payload, set(), 0, [0])
        object.__setattr__(self, "payload", copied)


@dataclass(frozen=True, slots=True, repr=False)
class EventDeliveryFailure:
    subscriber_index: int
    reason_code: str
    cause: Exception

    def __str__(self) -> str: return f"EventDeliveryFailure:{self.subscriber_index}:{self.reason_code}"
    def __repr__(self) -> str: return str(self)


class EventDeliveryError(MessageRoutingError):
    def __init__(self, report: Any) -> None:
        self.report = report
        super().__init__("EVENT_DELIVERY_FAILED")


class MessageBus:
    def __init__(self, *, capacity: int = 1024, logger: logging.Logger | None = None) -> None:
        if logger is not None and not isinstance(logger, logging.Logger):
            raise TypeError("logger")
        from MESSAGE_SYSTEM.queue import MessageQueue
        from MESSAGE_SYSTEM.router import MessageRouter
        from MESSAGE_SYSTEM.validator import MessageValidator
        self._lock = threading.RLock()
        self._pid = os.getpid()
        self._logger = logger or logging.getLogger("continuum.message")
        self._validator = MessageValidator()
        self._queue = MessageQueue(capacity)
        self._router = MessageRouter(self._validator, logger=self._logger)
        self._state = MessageBusState.CREATED
        self._dispatch_active = False

    @property
    def state(self) -> MessageBusState:
        self._assert_pid()
        with self._lock: return self._state

    @property
    def queue_depth(self) -> int:
        self._assert_pid()
        with self._lock: return self._queue.size

    def _assert_pid(self) -> None:
        if os.getpid() != self._pid: raise MessageProcessViolationError()

    def _log(self, event: str, **fields: object) -> None:
        if not self._logger.isEnabledFor(logging.INFO): return
        try: self._logger.info(event, extra={"event": event, **fields})
        except Exception: pass

    def _state_gate(self, operation: str) -> None:
        if self._state is MessageBusState.CLOSED:
            raise MessageBusStateError(operation, self._state, "CLOSED")
        if self._state is MessageBusState.ERROR:
            raise MessageBusStateError(operation, self._state, "INTERNAL_CLEANUP_FAILED")

    def register_endpoint(self, name: str, handler: Callable[[Message], Message | None]) -> None:
        self._assert_pid()
        with self._lock:
            self._state_gate("register_endpoint")
            if self._dispatch_active: raise ReentrantDispatchError()
            if self._state is not MessageBusState.CREATED:
                raise MessageBusStateError("register_endpoint", self._state, "REGISTRY_SEALED")
            self._router.register_endpoint(name, handler)
            self._log("message.registration_added", operation="register_endpoint")

    def subscribe(self, topic: str, subscriber: str, handler: Callable[[Message], Message | None]) -> None:
        self._assert_pid()
        with self._lock:
            self._state_gate("subscribe")
            if self._dispatch_active: raise ReentrantDispatchError()
            if self._state is not MessageBusState.CREATED:
                raise MessageBusStateError("subscribe", self._state, "REGISTRY_SEALED")
            self._router.subscribe(topic, subscriber, handler)
            self._log("message.subscription_added", operation="subscribe")

    def start(self) -> None:
        self._assert_pid()
        with self._lock:
            self._state_gate("start")
            if self._dispatch_active: raise ReentrantDispatchError()
            if self._state is MessageBusState.RUNNING: return
            self._router.seal(); self._state = MessageBusState.RUNNING
            self._log("message_bus.started", operation="start")

    def _dispatch(self, message: Message, request: bool) -> Any:
        self._assert_pid()
        with self._lock:
            self._state_gate("request" if request else "publish")
            if self._dispatch_active: raise ReentrantDispatchError()
            if self._state is not MessageBusState.RUNNING:
                raise MessageBusStateError("request" if request else "publish", self._state, "NOT_RUNNING")
            if type(message) is not Message: raise TypeError("message")
            self._validator.validate(message)
            expected = MessageType.REQUEST if request else MessageType.EVENT
            if message.message_type is not expected:
                raise MessageValidationError("message_type", "INVALID_SHAPE")
            before = self._queue.size
            self._queue.put(message)
            queued = self._queue.get()
            self._dispatch_active = True
            try:
                result = self._router.route_request(queued.message) if request else self._router.route_event(queued.message)
            finally:
                self._dispatch_active = False
            if self._queue.size != before:
                self._state = MessageBusState.ERROR
                raise MessageBusStateError("dispatch", self._state, "INTERNAL_CLEANUP_FAILED")
            self._log("message.request_completed" if request else "message.event_completed", operation="dispatch", message_id=message.message_id)
            return result

    def request(self, message: Message) -> Message: return self._dispatch(message, True)
    def publish(self, message: Message) -> Any: return self._dispatch(message, False)

    def close(self) -> None:
        self._assert_pid()
        with self._lock:
            if self._state is MessageBusState.CLOSED: return
            if self._dispatch_active: raise ReentrantDispatchError()
            self._queue.close(); self._state = MessageBusState.CLOSED
            self._log("message_bus.closed", operation="close")

    def __enter__(self) -> "MessageBus": self.start(); return self
    def __exit__(self, exc_type: object, exc: object, traceback: object) -> bool:
        self.close(); return False
