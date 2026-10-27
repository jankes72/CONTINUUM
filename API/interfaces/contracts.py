"""Immutable local API contracts for the standalone CONTINUUM project."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
import re
import json
from types import MappingProxyType
from typing import Any
import unicodedata


class ApiStatus(str, Enum):
    OK = "OK"
    ERROR = "ERROR"


class ApiError(Exception):
    def __init__(self, reason_code: str) -> None:
        self.reason_code = reason_code
        super().__init__(f"{type(self).__name__}:{reason_code}")


class ApiValidationError(ApiError): pass
class ApiRoutingError(ApiError): pass
class ApiStateError(ApiError): pass
class ApiProcessViolationError(ApiError):
    def __init__(self) -> None: super().__init__("PROCESS_VIOLATION")
class ApiReentrantCallError(ApiError):
    def __init__(self) -> None: super().__init__("REENTRANT_CALL")


ApiValue = None | bool | int | str | tuple["ApiValue", ...] | Mapping[str, "ApiValue"]


_FORBIDDEN = frozenset({"secret", "password", "passwd", "token", "credential", "credentials", "authorization", "cookie", "apikey", "accesskey", "privatekey", "clientsecret", "accesstoken", "refreshtoken"})


def _key_tokens(key: str) -> set[str]:
    normalized = unicodedata.normalize("NFKC", key)
    normalized = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", normalized)
    values = [value.casefold() for value in re.split(r"[\W_]+", normalized) if value]
    return set(values) | {"".join(values)}


def _freeze(value: Any, depth: int = 0, count: list[int] | None = None) -> ApiValue:
    count = [0] if count is None else count
    if depth > 16: raise ApiValidationError("PAYLOAD_DEPTH_EXCEEDED")
    count[0] += 1
    if count[0] > 4096: raise ApiValidationError("PAYLOAD_NODE_LIMIT_EXCEEDED")
    if type(value) in (type(None), bool, int, str):
        if type(value) is str and (len(value) > 8192 or any(unicodedata.category(char) in {"Cc", "Cf", "Cs", "Co", "Cn"} for char in value)):
            raise ApiValidationError("INVALID_SHAPE")
        if type(value) is int and not -(2**63) <= value < 2**63: raise ApiValidationError("INVALID_SHAPE")
        return value
    if isinstance(value, Mapping):
        copied: dict[str, ApiValue] = {}
        for key, nested in value.items():
            if type(key) is not str or not key or len(key) > 128: raise ApiValidationError("INVALID_SHAPE")
            if any(unicodedata.category(char) in {"Cc", "Cf", "Cs", "Co", "Cn"} for char in key): raise ApiValidationError("INVALID_SHAPE")
            if _key_tokens(key) & _FORBIDDEN: raise ApiValidationError("FORBIDDEN_KEY_NAME")
            copied[key] = _freeze(nested, depth + 1, count)
        return MappingProxyType(copied)
    if type(value) in (list, tuple): return tuple(_freeze(item, depth + 1, count) for item in value)
    raise ApiValidationError("INVALID_SHAPE")


@dataclass(frozen=True, slots=True)
class ApiRequest:
    version: int
    request_id: str
    source: str
    target: str
    operation: str
    payload: Mapping[str, ApiValue]

    def __post_init__(self) -> None:
        if not isinstance(self.payload, Mapping): raise ApiValidationError("INVALID_TYPE")
        object.__setattr__(self, "payload", _freeze(self.payload))


@dataclass(frozen=True, slots=True)
class ApiResponse:
    version: int
    request_id: str
    status: ApiStatus
    payload: Mapping[str, ApiValue]

    def __post_init__(self) -> None:
        if not isinstance(self.payload, Mapping): raise ApiValidationError("INVALID_TYPE")
        object.__setattr__(self, "payload", _freeze(self.payload))
