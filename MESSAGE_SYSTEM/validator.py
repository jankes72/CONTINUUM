"""Pure validation for the Stage 4 in-process message protocol."""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Mapping
from datetime import timedelta
from typing import Any

from MESSAGE_SYSTEM.message_core import Message, MessagePriority, MessageType, MessageValidationError


_ID = re.compile(r"msg_[0-9a-f]{32}\Z")
_ENDPOINT = re.compile(r"[a-z][a-z0-9_.-]{0,63}\Z")
_TOPIC = re.compile(r"[a-z][a-z0-9_.-]{0,127}\Z")
_FORBIDDEN = frozenset({"secret", "password", "passwd", "token", "credential", "credentials", "authorization", "cookie", "apikey", "accesskey", "privatekey", "clientsecret", "accesstoken", "refreshtoken"})


def _tokens(key: str) -> set[str]:
    normalized = unicodedata.normalize("NFKC", key)
    normalized = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", normalized)
    pieces = [piece.casefold() for piece in re.split(r"[\W_]+", normalized) if piece]
    return set(pieces) | {"".join(pieces)}


class MessageValidator:
    def validate(self, message: Message) -> None:
        if type(message) is not Message: raise TypeError("message")
        self._screen(message.payload)
        if type(message.protocol_version) is not int or message.protocol_version != 1:
            raise MessageValidationError("protocol_version", "UNSUPPORTED_VERSION")
        if type(message.message_id) is not str or not _ID.fullmatch(message.message_id):
            raise MessageValidationError("message_id", "INVALID_FORMAT")
        if type(message.message_type) is not MessageType:
            raise MessageValidationError("message_type", "UNSUPPORTED_MESSAGE_TYPE")
        self._name(message.sender, "sender", _ENDPOINT)
        self._shape(message)
        if type(message.created_at) is not __import__("datetime").datetime or message.created_at.tzinfo is None or message.created_at.utcoffset() != timedelta(0):
            raise MessageValidationError("created_at", "INVALID_TIMESTAMP")
        if type(message.priority) is not MessagePriority:
            raise MessageValidationError("priority", "INVALID_PRIORITY")
        self._payload(message.payload, 0, [0])
        try:
            raw = json.dumps(self._thaw(message.payload), ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
        except (TypeError, ValueError) as cause:
            raise MessageValidationError("payload", "INVALID_SHAPE") from cause
        if len(raw) > 1_048_576: raise MessageValidationError("payload", "PAYLOAD_TOO_LARGE")

    def _name(self, value: object, field: str, regex: re.Pattern[str]) -> None:
        if type(value) is not str or not regex.fullmatch(value): raise MessageValidationError(field, "INVALID_FORMAT")

    def _shape(self, m: Message) -> None:
        if m.message_type is MessageType.REQUEST:
            self._name(m.receiver, "receiver", _ENDPOINT)
            if m.topic is not None or m.correlation_id is not None: raise MessageValidationError("message", "INVALID_SHAPE")
        elif m.message_type is MessageType.RESPONSE:
            self._name(m.receiver, "receiver", _ENDPOINT); self._name(m.correlation_id, "correlation_id", _ID)
            if m.topic is not None: raise MessageValidationError("message", "INVALID_SHAPE")
        elif m.message_type is MessageType.EVENT:
            self._name(m.topic, "topic", _TOPIC)
            if m.receiver is not None or m.correlation_id is not None: raise MessageValidationError("message", "INVALID_SHAPE")

    def _screen(self, value: Any) -> None:
        if isinstance(value, Mapping):
            for key, nested in value.items():
                if type(key) is not str: raise MessageValidationError("payload_key", "INVALID_TYPE")
                if _tokens(key) & _FORBIDDEN: raise MessageValidationError("payload_key", "FORBIDDEN_KEY_NAME")
                self._screen(nested)
        elif type(value) is tuple:
            for nested in value: self._screen(nested)

    def _payload(self, value: Any, depth: int, count: list[int]) -> None:
        if depth > 16: raise MessageValidationError("payload", "PAYLOAD_DEPTH_EXCEEDED")
        count[0] += 1
        if count[0] > 4096: raise MessageValidationError("payload", "PAYLOAD_NODE_LIMIT_EXCEEDED")
        if type(value) is str:
            if len(value) > 8192 or any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Co", "Cn"} and c != "\n" for c in value): raise MessageValidationError("payload", "INVALID_SHAPE")
        elif type(value) is int:
            if not -(2**63) <= value < 2**63: raise MessageValidationError("payload", "INVALID_SHAPE")
        elif type(value) in (type(None), bool): return
        elif isinstance(value, Mapping):
            for key, nested in value.items():
                if type(key) is not str or not key or len(key) > 128: raise MessageValidationError("payload_key", "INVALID_FORMAT")
                if any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Co", "Cn"} for c in key): raise MessageValidationError("payload_key", "INVALID_FORMAT")
                self._payload(nested, depth + 1, count)
        elif type(value) is tuple:
            for nested in value: self._payload(nested, depth + 1, count)
        else: raise MessageValidationError("payload", "INVALID_TYPE")

    def _thaw(self, value: Any) -> Any:
        if isinstance(value, Mapping): return {key: self._thaw(nested) for key, nested in value.items()}
        if type(value) is tuple: return [self._thaw(nested) for nested in value]
        return value
