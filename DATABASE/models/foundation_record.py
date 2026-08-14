"""Minimal immutable persistence record for the database foundation."""

from __future__ import annotations

import re
from dataclasses import dataclass


_KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z", re.ASCII)


class FoundationRecordValidationError(ValueError):
    def __init__(self, field: str, reason_code: str) -> None:
        self.field = field
        self.reason_code = reason_code
        super().__init__(f"foundation record validation: {field}: {reason_code}")


@dataclass(frozen=True, slots=True)
class FoundationRecord:
    key: str
    value: bytes

    def __post_init__(self) -> None:
        if type(self.key) is not str:
            raise FoundationRecordValidationError("key", "INVALID_TYPE")
        if _KEY.fullmatch(self.key) is None:
            raise FoundationRecordValidationError("key", "INVALID_KEY")
        if type(self.value) is not bytes:
            raise FoundationRecordValidationError("value", "INVALID_TYPE")
        if len(self.value) > 1_048_576:
            raise FoundationRecordValidationError("value", "VALUE_TOO_LARGE")
