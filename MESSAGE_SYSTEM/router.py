"""Sealed endpoint and event routing for the Stage 4 message bus."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass

from MESSAGE_SYSTEM.message_core import (CorrelationError, DuplicateEndpointError, DuplicateSubscriptionError, EventDeliveryError, EventDeliveryFailure, HandlerExecutionError, InvalidHandlerResultError, Message, MessageRoutingError, MessageType, UnknownEndpointError)
from MESSAGE_SYSTEM.validator import MessageValidator, _ENDPOINT, _TOPIC

MessageHandler = Callable[[Message], Message | None]


@dataclass(frozen=True, slots=True)
class EventDeliveryReport:
    message_id: str
    attempted: int
    delivered: int
    failures: tuple[EventDeliveryFailure, ...]


class MessageRouter:
    def __init__(self, validator: MessageValidator, *, logger: logging.Logger | None = None) -> None:
        if type(validator) is not MessageValidator: raise TypeError("validator")
        if logger is not None and not isinstance(logger, logging.Logger): raise TypeError("logger")
        self._validator, self._logger, self._lock = validator, logger, threading.RLock()
        self._endpoints: dict[str, MessageHandler] = {}; self._subscriptions: dict[str, list[tuple[str, MessageHandler]]] = {}; self._sealed = False

    @property
    def is_sealed(self) -> bool:
        with self._lock: return self._sealed

    def _registry_name(self, value: object, topic: bool = False) -> str:
        regex = _TOPIC if topic else _ENDPOINT
        if type(value) is not str: raise TypeError("name")
        if not regex.fullmatch(value): raise MessageRoutingError("INVALID_FORMAT")
        return value

    def _registration_gate(self) -> None:
        if self._sealed: raise MessageRoutingError("REGISTRY_SEALED")

    def register_endpoint(self, name: str, handler: MessageHandler) -> None:
        name = self._registry_name(name)
        if not callable(handler): raise TypeError("handler")
        with self._lock:
            self._registration_gate()
            if name in self._endpoints: raise DuplicateEndpointError()
            self._endpoints[name] = handler

    def subscribe(self, topic: str, subscriber: str, handler: MessageHandler) -> None:
        topic, subscriber = self._registry_name(topic, True), self._registry_name(subscriber)
        if not callable(handler): raise TypeError("handler")
        with self._lock:
            self._registration_gate()
            values = self._subscriptions.setdefault(topic, [])
            if any(existing == subscriber for existing, _ in values): raise DuplicateSubscriptionError()
            values.append((subscriber, handler))

    def seal(self) -> None:
        with self._lock: self._sealed = True

    def route_request(self, request: Message) -> Message:
        self._validator.validate(request)
        if request.message_type is not MessageType.REQUEST: raise MessageRoutingError("INVALID_SHAPE")
        with self._lock: handler = self._endpoints.get(request.receiver or "")
        if handler is None: raise UnknownEndpointError()
        try: result = handler(request)
        except Exception as cause: raise HandlerExecutionError(cause) from cause
        if type(result) is not Message: raise InvalidHandlerResultError()
        self._validator.validate(result)
        if result.message_type is not MessageType.RESPONSE or result.correlation_id != request.message_id:
            raise CorrelationError("CORRELATION_MISMATCH")
        if result.sender != request.receiver or result.receiver != request.sender or result.message_id == request.message_id:
            raise CorrelationError("RESPONSE_ROUTE_MISMATCH")
        return result

    def route_event(self, event: Message) -> EventDeliveryReport:
        self._validator.validate(event)
        if event.message_type is not MessageType.EVENT: raise MessageRoutingError("INVALID_SHAPE")
        with self._lock: handlers = tuple(self._subscriptions.get(event.topic or "", ()))
        failures: list[EventDeliveryFailure] = []; delivered = 0
        for index, (_, handler) in enumerate(handlers):
            try:
                if handler(event) is not None: raise InvalidHandlerResultError()
                delivered += 1
            except Exception as cause:
                failures.append(EventDeliveryFailure(index, getattr(cause, "reason_code", "HANDLER_FAILED"), cause))
        report = EventDeliveryReport(event.message_id, len(handlers), delivered, tuple(failures))
        if failures: raise EventDeliveryError(report)
        return report
