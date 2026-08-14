"""Trusted immutable schema migration v1."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Migration:
    version: int
    name: str
    statements: tuple[str, ...]
    checksum: str


_STATEMENTS = (
    """CREATE TABLE foundation_records (
    key TEXT PRIMARY KEY NOT NULL
        CHECK (length(key) BETWEEN 1 AND 128),
    value BLOB NOT NULL
) WITHOUT ROWID""",
)

MIGRATION = Migration(
    version=1,
    name="foundation_records",
    statements=_STATEMENTS,
    checksum=hashlib.sha256("\n".join(_STATEMENTS).encode("utf-8")).hexdigest(),
)
