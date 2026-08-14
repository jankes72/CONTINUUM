"""Minimal schema-v1 database manager and persistent-record boundary."""

from __future__ import annotations

import logging
import sqlite3
import threading
import os
import re
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path

from CORE.configuration_loader import DatabaseConfig
from DATABASE.connection import (
    DatabaseBusyError, DatabaseConfigurationError, DatabaseConnectionError, DatabaseError,
    DatabaseInitializationError, SQLiteConnection, TransactionError, _log,
)
from DATABASE.migrations.v0001_initial import MIGRATION as MIGRATION_V1, Migration
from DATABASE.models.foundation_record import FoundationRecord, FoundationRecordValidationError


_METADATA_DDL = """CREATE TABLE continuum_schema_migrations (
    version INTEGER PRIMARY KEY CHECK (version > 0),
    name TEXT NOT NULL UNIQUE,
    checksum TEXT NOT NULL CHECK (length(checksum) = 64),
    applied_at TEXT NOT NULL
)"""
MIGRATIONS: tuple[Migration, ...] = (MIGRATION_V1,)
CURRENT_SCHEMA_VERSION = 1
_APPLIED_AT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{6}Z",re.ASCII)
_LOWER_SHA256 = re.compile(r"[0-9a-f]{64}",re.ASCII)
def _canonical(sql: object) -> str:
    if type(sql) is not str:
        raise SchemaCompatibilityError("SCHEMA_OBJECT_MISMATCH")
    try: sql.encode("ascii")
    except UnicodeEncodeError as error: raise SchemaCompatibilityError("SCHEMA_OBJECT_MISMATCH",error) from error
    if any(token in sql for token in ("\x00","'",'"',"`","[","]","--","/*","*/")):
        raise SchemaCompatibilityError("SCHEMA_OBJECT_MISMATCH")
    if sql.endswith(";"): sql=sql[:-1]
    return re.sub(r"[\t\n\r\f\v ]+"," ",sql).strip().casefold()


class DatabaseManagerError(DatabaseError): pass
class DatabaseNotInitializedError(DatabaseManagerError):
    def __init__(self) -> None: super().__init__("database manager: NOT_INITIALIZED")
class SchemaCompatibilityError(DatabaseManagerError):
    def __init__(self, reason_code: str, cause: Exception | None = None) -> None:
        self.reason_code, self.cause = reason_code, cause; super().__init__(f"schema compatibility: {reason_code}")
class MigrationError(DatabaseManagerError):
    def __init__(self, version: int, reason_code: str, cause: Exception | None = None) -> None:
        self.version, self.reason_code, self.cause = version, reason_code, cause
        super().__init__(f"migration {version}: {reason_code}")
class RecordAlreadyExistsError(DatabaseManagerError):
    def __init__(self) -> None: super().__init__("record: DUPLICATE_RECORD")
class DatabaseStorageError(DatabaseManagerError):
    def __init__(self, operation: str, reason_code: str, cause: Exception | None = None) -> None:
        self.operation, self.reason_code, self.cause = operation, reason_code, cause
        super().__init__(f"database storage: {operation}: {reason_code}")


class DatabaseManager:
    def __init__(self, project_root: Path, config: DatabaseConfig, *, logger: logging.Logger | None = None,
                 clock: Callable[[], datetime] | None = None) -> None:
        if type(project_root) is not type(Path()) or type(config) is not DatabaseConfig: raise TypeError("invalid manager input type")
        if logger is None: logger = logging.getLogger("continuum.database")
        if not isinstance(logger, logging.Logger): raise TypeError("logger must be Logger")
        if clock is not None and not callable(clock): raise TypeError("clock must be callable")
        if not config.database_system_enabled or config.driver != "sqlite3" or config.database_path != "DATA/continuum.db":
            raise DatabaseConfigurationError("INVALID_CONFIGURATION")
        self._connection = SQLiteConnection(project_root, config.database_path, logger=logger)
        self._logger=logger
        self._clock = clock or (lambda: datetime.now(timezone.utc)); self._initialized = False
        self._version = 0; self._lock = threading.RLock(); self._thread = threading.get_ident(); self._pid = os.getpid()

    def _owner(self) -> None:
        if os.getpid() != self._pid: raise DatabaseConnectionError("PROCESS_VIOLATION")
        if threading.get_ident() != self._thread: raise DatabaseConnectionError("THREAD_VIOLATION")
    @property
    def is_initialized(self) -> bool:
        with self._lock: self._owner(); return self._initialized
    @property
    def is_open(self) -> bool:
        with self._lock: self._owner(); return self._connection.is_open

    @staticmethod
    def _timestamp(clock: Callable[[], datetime]) -> str:
        try: value = clock()
        except Exception as error: raise MigrationError(1, "INVALID_CLOCK", error) from error
        if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise MigrationError(1, "INVALID_CLOCK")
        return value.strftime("%Y-%m-%dT%H:%M:%S.") + f"{value.microsecond:06d}Z"

    def initialize(self) -> None:
        with self._lock:
            self._owner()
            if self._initialized: return
            if self._connection._artifact_cleanup_manual:
                raise DatabaseConnectionError("PARTIAL_ARTIFACT_RETAINED")
            if self._connection._poison is not None:
                raise TransactionError("ROLLBACK_UNCERTAIN",self._connection._poison) from self._connection._poison
            if self._connection._close_failed: raise DatabaseConnectionError("CLOSE_FAILED_STATE")
            committed = False
            try:
                self._connection._open_for_initialization()
                with self._connection._initialization_transaction():
                    objects = self._objects()
                    if not objects:
                        _log(self._logger,logging.INFO,"database.migration_begin","initialize",migration_version=1)
                        self._quick_check()
                        self._connection._execute(_METADATA_DDL)
                        for statement in MIGRATION_V1.statements: self._connection._execute(statement)
                        self._safe_validate_structure()
                        if self._metadata_rows(): raise SchemaCompatibilityError("SCHEMA_VALIDATION_FAILED")
                        timestamp = self._timestamp(self._clock)
                        self._connection._execute(
                            "INSERT INTO continuum_schema_migrations(version,name,checksum,applied_at) VALUES(?,?,?,?)",
                            (MIGRATION_V1.version, MIGRATION_V1.name, MIGRATION_V1.checksum, timestamp),
                        )
                        _log(self._logger,logging.INFO,"database.migration_applied","initialize",migration_version=1)
                    elif not any(row[0]=="table" and row[1]=="continuum_schema_migrations" for row in objects):
                        raise SchemaCompatibilityError("UNMANAGED_DATABASE")
                    self._safe_validate_schema()
                committed = True
                self._connection._mark_initialization_committed()
                self._safe_validate_schema()
                self._connection._release_initialization_lock()
                self._version = 1; self._initialized = True
                _log(self._logger,logging.INFO,"database.schema_validated","initialize",schema_version=1)
            except DatabaseError as error:
                self._initialized=False; self._version=0
                cleanup=self._connection._abort_initialization(committed)
                _log(self._logger,logging.ERROR,"database.migration_failed","initialize",getattr(error,"reason_code","SCHEMA_VALIDATION_FAILED"),migration_version=1)
                wrapped=DatabaseInitializationError(error,cleanup,committed)
                raise wrapped from (getattr(error,"cause",None) or error)
            except sqlite3.Error as error:
                primary = MigrationError(1, "MIGRATION_APPLY_FAILED", error)
                self._initialized=False; self._version=0
                cleanup=self._connection._abort_initialization(committed)
                _log(self._logger,logging.ERROR,"database.migration_failed","initialize","MIGRATION_APPLY_FAILED",migration_version=1)
                raise DatabaseInitializationError(primary,cleanup,committed) from error

    def _objects(self) -> list[tuple[object,...]]:
        try:
            return self._connection._execute(
                "SELECT type,name,tbl_name,sql FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name"
            ).fetchall()
        except sqlite3.Error as error:
            if self._connection._sqlite_family(error,(sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)):
                raise DatabaseBusyError("initialize") from error
            if self._connection._sqlite_family(error,(sqlite3.SQLITE_CORRUPT,sqlite3.SQLITE_NOTADB)):
                raise SchemaCompatibilityError("DATABASE_CORRUPT",error) from error
            raise SchemaCompatibilityError("SCHEMA_VALIDATION_FAILED",error) from error

    def _metadata_rows(self) -> list[tuple[object,...]]:
        try:
            return self._connection._execute(
                "SELECT version,name,checksum,applied_at FROM continuum_schema_migrations ORDER BY version"
            ).fetchall()
        except sqlite3.Error as error: raise SchemaCompatibilityError("SCHEMA_VALIDATION_FAILED",error) from error

    def _quick_check(self) -> None:
        try: rows=self._connection._execute("PRAGMA quick_check").fetchall()
        except sqlite3.Error as error:
            if self._connection._sqlite_family(error,(sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)):
                raise DatabaseBusyError("initialize") from error
            if self._connection._sqlite_family(error,(sqlite3.SQLITE_CORRUPT,sqlite3.SQLITE_NOTADB)):
                raise SchemaCompatibilityError("DATABASE_CORRUPT",error) from error
            raise SchemaCompatibilityError("SCHEMA_VALIDATION_FAILED",error) from error
        if rows != [("ok",)]: raise SchemaCompatibilityError("QUICK_CHECK_FAILED")

    def _validate_structure(self) -> None:
        objects=self._objects()
        if [(row[0],row[1]) for row in objects] != [("table","continuum_schema_migrations"),("table","foundation_records")]:
            raise SchemaCompatibilityError("SCHEMA_OBJECT_MISMATCH")
        expected={"continuum_schema_migrations":_canonical(_METADATA_DDL),"foundation_records":_canonical(MIGRATION_V1.statements[0])}
        for kind,name,table,sql in objects:
            reason="METADATA_SCHEMA_MISMATCH" if name=="continuum_schema_migrations" else "SCHEMA_OBJECT_MISMATCH"
            if kind!="table" or table!=name or name not in expected or _canonical(sql)!=expected[name]: raise SchemaCompatibilityError(reason)
        if self._connection._execute("PRAGMA table_info('continuum_schema_migrations')").fetchall()!= [
            (0,'version','INTEGER',0,None,1),(1,'name','TEXT',1,None,0),(2,'checksum','TEXT',1,None,0),(3,'applied_at','TEXT',1,None,0)]:
            raise SchemaCompatibilityError("METADATA_SCHEMA_MISMATCH")
        if self._connection._execute("PRAGMA table_info('foundation_records')").fetchall()!= [
            (0,'key','TEXT',1,None,1),(1,'value','BLOB',1,None,0)]: raise SchemaCompatibilityError("SCHEMA_OBJECT_MISMATCH")
        for table in ("continuum_schema_migrations","foundation_records"):
            if self._connection._execute(f"PRAGMA foreign_key_list('{table}')").fetchall():
                raise SchemaCompatibilityError("SCHEMA_OBJECT_MISMATCH")
        if self._connection._execute("PRAGMA index_list('foundation_records')").fetchall()!=[(0,'sqlite_autoindex_foundation_records_1',1,'pk',0)]:
            raise SchemaCompatibilityError("SCHEMA_OBJECT_MISMATCH")
        if self._connection._execute("PRAGMA index_list('continuum_schema_migrations')").fetchall()!=[(0,'sqlite_autoindex_continuum_schema_migrations_1',1,'u',0)]:
            raise SchemaCompatibilityError("METADATA_SCHEMA_MISMATCH")
        tables=[row for row in self._connection._execute("PRAGMA table_list").fetchall() if row[0]=="main" and not row[1].startswith("sqlite_")]
        if tables != [('main','foundation_records','table',2,1,0),('main','continuum_schema_migrations','table',4,0,0)]:
            raise SchemaCompatibilityError("SCHEMA_OBJECT_MISMATCH")

    def _safe_validate_structure(self) -> None:
        try: self._validate_structure()
        except SchemaCompatibilityError: raise
        except sqlite3.Error as error: raise SchemaCompatibilityError("SCHEMA_VALIDATION_FAILED",error) from error

    def _safe_validate_schema(self) -> None:
        try: self._validate_schema()
        except SchemaCompatibilityError: raise
        except sqlite3.Error as error:
            if self._connection._sqlite_family(error,(sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)):
                raise DatabaseBusyError("initialize") from error
            if self._connection._sqlite_family(error,(sqlite3.SQLITE_CORRUPT,sqlite3.SQLITE_NOTADB)):
                raise SchemaCompatibilityError("DATABASE_CORRUPT",error) from error
            raise SchemaCompatibilityError("SCHEMA_VALIDATION_FAILED",error) from error

    def _validate_object_set(self) -> dict[str,tuple[object,...]]:
        objects=self._objects()
        if [(row[0],row[1]) for row in objects] != [("table","continuum_schema_migrations"),("table","foundation_records")]:
            raise SchemaCompatibilityError("SCHEMA_OBJECT_MISMATCH")
        return {str(row[1]):row for row in objects}

    def _validate_metadata_structure(self,row: tuple[object,...]) -> None:
        kind,name,table,sql=row
        if kind!="table" or table!=name or _canonical(sql)!=_canonical(_METADATA_DDL):
            raise SchemaCompatibilityError("METADATA_SCHEMA_MISMATCH")
        if self._connection._execute("PRAGMA table_info('continuum_schema_migrations')").fetchall()!= [
            (0,'version','INTEGER',0,None,1),(1,'name','TEXT',1,None,0),(2,'checksum','TEXT',1,None,0),(3,'applied_at','TEXT',1,None,0)]:
            raise SchemaCompatibilityError("METADATA_SCHEMA_MISMATCH")

    def _validate_foundation_structure(self,row: tuple[object,...]) -> None:
        kind,name,table,sql=row
        if kind!="table" or table!=name or _canonical(sql)!=_canonical(MIGRATION_V1.statements[0]):
            raise SchemaCompatibilityError("SCHEMA_OBJECT_MISMATCH")
        if self._connection._execute("PRAGMA table_info('foundation_records')").fetchall()!= [
            (0,'key','TEXT',1,None,1),(1,'value','BLOB',1,None,0)]: raise SchemaCompatibilityError("SCHEMA_OBJECT_MISMATCH")

    def _validate_schema(self) -> None:
        objects=self._validate_object_set()
        self._validate_metadata_structure(objects["continuum_schema_migrations"])
        rows=self._metadata_rows()
        if len(rows) != 1: raise SchemaCompatibilityError("UNKNOWN_MIGRATION")
        version, name, checksum, applied_at = rows[0]
        if type(version) is not int or any(type(item) is not str for item in (name,checksum,applied_at)):
            raise SchemaCompatibilityError("METADATA_TYPE_MISMATCH")
        if version > 1: raise SchemaCompatibilityError("NEWER_SCHEMA")
        if version != 1: raise SchemaCompatibilityError("UNKNOWN_MIGRATION")
        if name != MIGRATION_V1.name: raise SchemaCompatibilityError("MIGRATION_NAME_MISMATCH")
        if _LOWER_SHA256.fullmatch(checksum) is None or checksum != MIGRATION_V1.checksum: raise SchemaCompatibilityError("CHECKSUM_MISMATCH")
        if _APPLIED_AT.fullmatch(applied_at) is None: raise SchemaCompatibilityError("INVALID_APPLIED_AT")
        try:
            parsed=datetime.strptime(applied_at,"%Y-%m-%dT%H:%M:%S.%fZ")
            if parsed.strftime("%Y-%m-%dT%H:%M:%S.")+f"{parsed.microsecond:06d}Z"!=applied_at: raise ValueError
        except ValueError as error: raise SchemaCompatibilityError("INVALID_APPLIED_AT", error) from error
        self._validate_foundation_structure(objects["foundation_records"])
        if self._connection._execute("PRAGMA foreign_key_list('continuum_schema_migrations')").fetchall() or self._connection._execute("PRAGMA foreign_key_list('foundation_records')").fetchall():
            raise SchemaCompatibilityError("SCHEMA_OBJECT_MISMATCH")
        if self._connection._execute("PRAGMA index_list('foundation_records')").fetchall()!=[(0,'sqlite_autoindex_foundation_records_1',1,'pk',0)]:
            raise SchemaCompatibilityError("SCHEMA_OBJECT_MISMATCH")
        if self._connection._execute("PRAGMA index_list('continuum_schema_migrations')").fetchall()!=[(0,'sqlite_autoindex_continuum_schema_migrations_1',1,'u',0)]:
            raise SchemaCompatibilityError("METADATA_SCHEMA_MISMATCH")
        tables=[row for row in self._connection._execute("PRAGMA table_list").fetchall() if row[0]=="main" and not row[1].startswith("sqlite_")]
        if tables != [('main','foundation_records','table',2,1,0),('main','continuum_schema_migrations','table',4,0,0)]:
            raise SchemaCompatibilityError("SCHEMA_OBJECT_MISMATCH")
        self._quick_check()

    def close(self) -> None:
        with self._lock:
            self._owner(); self._initialized=False; self._version=0
            self._connection.close()
    def _ready(self) -> None:
        if self._connection._artifact_cleanup_manual:
            self._initialized=False; self._version=0
            raise DatabaseConnectionError("PARTIAL_ARTIFACT_RETAINED")
        if self._connection._poison is not None:
            self._initialized=False; self._version=0
            raise TransactionError("ROLLBACK_UNCERTAIN",self._connection._poison) from self._connection._poison
        if self._connection._close_failed:
            self._initialized=False; self._version=0
            raise DatabaseConnectionError("CLOSE_FAILED_STATE")
        if not self._initialized: raise DatabaseNotInitializedError()
    def schema_version(self) -> int:
        with self._lock: self._owner(); self._ready(); return self._version
    def insert_record(self, record: FoundationRecord) -> None:
        with self._lock:
            self._owner(); self._ready()
            if type(record) is not FoundationRecord: raise TypeError("record must be exact FoundationRecord")
            try:
                with self._connection._transaction_for("insert_record"):
                    self._connection._execute("INSERT INTO foundation_records(key,value) VALUES(?,?)", (record.key, record.value))
            except sqlite3.IntegrityError as error:
                code=getattr(error,"sqlite_errorcode",None)
                if code==getattr(sqlite3,"SQLITE_CONSTRAINT_PRIMARYKEY",1555): raise RecordAlreadyExistsError() from error
                raise DatabaseStorageError("insert_record","INTEGRITY_FAILED",error) from error
            except sqlite3.Error as error:
                if self._connection._sqlite_family(error,(sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)): raise DatabaseBusyError("insert_record") from error
                if self._connection._sqlite_family(error,(sqlite3.SQLITE_CORRUPT,sqlite3.SQLITE_NOTADB)): raise DatabaseStorageError("insert_record","DATABASE_CORRUPT",error) from error
                raise DatabaseStorageError("insert_record", "WRITE_FAILED", error) from error
            except TransactionError:
                if self._connection._poison is not None or self._connection._close_failed:
                    self._initialized=False; self._version=0
                raise
            _log(self._logger,logging.INFO,"database.record_inserted","insert_record",schema_version=1)
    def get_record(self, key: str) -> FoundationRecord | None:
        with self._lock:
            self._owner(); self._ready()
            if type(key) is not str: raise TypeError("key must be str")
            FoundationRecord(key, b"")
            try: row = self._connection._execute("SELECT key,value FROM foundation_records WHERE key=?", (key,)).fetchone()
            except sqlite3.Error as error:
                if self._connection._sqlite_family(error,(sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)): raise DatabaseBusyError("get_record") from error
                if self._connection._sqlite_family(error,(sqlite3.SQLITE_CORRUPT,sqlite3.SQLITE_NOTADB)): raise DatabaseStorageError("get_record","DATABASE_CORRUPT",error) from error
                raise DatabaseStorageError("get_record", "READ_FAILED", error) from error
            if row is None: return None
            try:
                if type(row) is not tuple or len(row)!=2 or type(row[0]) is not str or type(row[1]) is not bytes:
                    raise FoundationRecordValidationError("value","INVALID_TYPE")
                record=FoundationRecord(row[0],row[1]); _log(self._logger,logging.INFO,"database.record_read","get_record",schema_version=1); return record
            except (FoundationRecordValidationError,TypeError,ValueError,IndexError) as error:
                raise DatabaseStorageError("get_record", "CORRUPT_RECORD", error) from error
    def __enter__(self) -> "DatabaseManager": self.initialize(); return self
    def __exit__(self, exc_type: object, exc: object, traceback: object) -> bool: self.close(); return False
