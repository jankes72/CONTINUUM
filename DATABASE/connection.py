"""Confined SQLite connection and controller-owned storage preparation."""

from __future__ import annotations

import errno
import fcntl
import logging
import os
import sqlite3
import stat
import threading
import time
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType


_DATABASE_PATH = "DATA/continuum.db"
_LOCK_NAME = ".continuum-db.lock"
_ARTIFACTS = ("continuum.db", "continuum.db-journal", "continuum.db-wal", "continuum.db-shm")
_CLEANUP_REASONS = {
    "transaction_rollback": "ROLLBACK_FAILED", "sqlite_close": "CLOSE_FAILED",
    "auxiliary_close": "CLOSE_FAILED", "database_unlink": "PARTIAL_ARTIFACT_RETAINED",
    "journal_unlink": "PARTIAL_ARTIFACT_RETAINED", "wal_unlink": "PARTIAL_ARTIFACT_RETAINED",
    "shm_unlink": "PARTIAL_ARTIFACT_RETAINED", "prepared_lock_unlink": "PREPARATION_FAILED",
    "data_mode_restore": "PREPARATION_FAILED", "flock_unlock": "LOCK_RELEASE_FAILED",
    "lock_close": "LOCK_RELEASE_FAILED", "data_close": "PREPARATION_FAILED",
    "root_close": "PREPARATION_FAILED",
}


def _capabilities() -> None:
    flags = ("O_RDONLY", "O_RDWR", "O_CLOEXEC", "O_NOFOLLOW", "O_DIRECTORY",
             "O_NONBLOCK", "O_CREAT", "O_EXCL")
    if any(type(getattr(os, name, None)) is not int for name in flags):
        raise DatabaseConfigurationError("UNSUPPORTED_SAFE_OPEN")
    if any(getattr(os, name) == 0 for name in flags[2:]):
        raise DatabaseConfigurationError("UNSUPPORTED_SAFE_OPEN")
    calls = (os.open, os.close, os.fstat, os.stat, os.lstat, os.fchmod, os.geteuid, os.unlink)
    if not all(callable(item) for item in calls):
        raise DatabaseConfigurationError("UNSUPPORTED_SAFE_OPEN")
    if (os.open not in os.supports_dir_fd or os.stat not in os.supports_dir_fd
            or os.stat not in os.supports_follow_symlinks
            or os.unlink not in os.supports_dir_fd):
        raise DatabaseConfigurationError("UNSUPPORTED_SAFE_OPEN")
    if not callable(getattr(fcntl, "flock", None)) or any(
        type(getattr(fcntl, name, None)) is not int for name in ("LOCK_EX", "LOCK_NB", "LOCK_UN")
    ) or not callable(time.monotonic) or not callable(time.sleep):
        raise DatabaseConfigurationError("UNSUPPORTED_SAFE_OPEN")


def _reason_from_os(error: OSError, *, preparation: bool, root: bool = False,
                    data: bool = False, lock: bool = False) -> str:
    if error.errno == errno.ELOOP: return "SYMLINK_REJECTED"
    if error.errno == errno.ENOENT:
        if root: return "ROOT_MISSING"
        if data: return "DATA_DIRECTORY_MISSING"
        if lock: return "STORAGE_NOT_PREPARED"
        return "PREPARATION_FAILED" if preparation else "OPEN_FAILED"
    if root and error.errno == errno.ENOTDIR: return "ROOT_NOT_DIRECTORY"
    if error.errno in (errno.ENOTDIR, errno.EISDIR, errno.ENXIO): return "NOT_REGULAR_FILE"
    if error.errno in (errno.EACCES, errno.EPERM): return "INVALID_PERMISSIONS"
    return "PREPARATION_FAILED" if preparation else "OPEN_FAILED"


def _validate_regular(info: os.stat_result, uid: int, *, empty: bool = False) -> str | None:
    if not stat.S_ISREG(info.st_mode): return "NOT_REGULAR_FILE"
    if info.st_uid != uid: return "INVALID_OWNER"
    if info.st_nlink != 1: return "HARDLINK_REJECTED"
    if stat.S_IMODE(info.st_mode) != 0o600: return "INVALID_PERMISSIONS"
    if empty and info.st_size != 0: return "STORAGE_NOT_PREPARED"
    return None


def _log(logger: logging.Logger, level: int, event: str, operation: str,
         reason_code: str | None = None, **fields: int) -> None:
    extra: dict[str, object] = {"event": event, "operation": operation}
    if reason_code is not None: extra["reason_code"] = reason_code
    extra.update(fields)
    logger.log(level, event, extra=extra)


@dataclass(frozen=True, slots=True, repr=False)
class CleanupFailure:
    operation: str
    reason_code: str
    cause: BaseException

    def __str__(self) -> str:
        return f"{self.operation}: {self.reason_code}"

    def __repr__(self) -> str:
        return f"CleanupFailure(operation={self.operation!r}, reason_code={self.reason_code!r})"


class DatabaseError(Exception):
    def __repr__(self) -> str:
        identifiers = []
        for name in ("operation", "reason_code"):
            if hasattr(self, name): identifiers.append(f"{name}={getattr(self, name)!r}")
        return f"{type(self).__name__}({', '.join(identifiers)})"


class DatabaseConfigurationError(DatabaseError):
    def __init__(self, reason_code: str) -> None:
        self.reason_code = reason_code; super().__init__(f"database configuration: {reason_code}")


class UnsafeDatabasePathError(DatabaseError):
    def __init__(self, reason_code: str) -> None:
        self.reason_code = reason_code; super().__init__(f"unsafe database path: {reason_code}")


class DatabaseConnectionError(DatabaseError):
    def __init__(self, reason_code: str, cause: Exception | None = None,
                 cleanup_errors: tuple[CleanupFailure, ...] = ()) -> None:
        self.reason_code, self.cause, self.cleanup_errors = reason_code, cause, cleanup_errors
        super().__init__(f"database connection: {reason_code}")


class DatabaseClosedError(DatabaseError):
    def __init__(self) -> None: super().__init__("database connection: CLOSED")


class TransactionError(DatabaseError):
    def __init__(self, reason_code: str, cause: BaseException | None = None,
                 rollback_error: BaseException | None = None,
                 cleanup_errors: tuple[CleanupFailure, ...] = ()) -> None:
        self.reason_code, self.cause = reason_code, cause
        self.rollback_error, self.cleanup_errors = rollback_error, cleanup_errors
        super().__init__(f"database transaction: {reason_code}")


class NestedTransactionError(TransactionError):
    def __init__(self) -> None: super().__init__("NESTED_TRANSACTION")


class DatabaseBusyError(DatabaseError):
    def __init__(self, operation: str) -> None:
        self.operation = operation; super().__init__(f"database busy: {operation}")


class DatabaseInitializationError(DatabaseError):
    def __init__(self, primary_error: DatabaseError, cleanup_errors: tuple[CleanupFailure, ...],
                 schema_commit_succeeded: bool) -> None:
        self.primary_error = primary_error; self.cleanup_errors = cleanup_errors
        self.schema_commit_succeeded = schema_commit_succeeded
        super().__init__(f"database initialization: {type(primary_error).__name__}")


class DatabasePreparationError(DatabaseError):
    def __init__(self, reason_code: str, cause: BaseException | None = None,
                 cleanup_errors: tuple[CleanupFailure, ...] = ()) -> None:
        self.reason_code, self.cause, self.cleanup_errors = reason_code, cause, cleanup_errors
        super().__init__(f"database preparation: {reason_code}")


@dataclass(frozen=True, slots=True)
class DatabaseStoragePreparationReceipt:
    root_device: int
    root_inode: int
    data_device: int
    data_inode: int
    owner_uid: int
    group_gid: int
    previous_mode: int
    final_mode: int
    mode_changed: bool
    lock_device: int
    lock_inode: int
    lock_created: bool


def _exact_root(project_root: Path) -> Path:
    if type(project_root) is not type(Path()): raise TypeError("project_root must have exact Path type")
    _capabilities()
    try: return project_root.resolve(strict=True)
    except FileNotFoundError as error: raise DatabasePreparationError("ROOT_MISSING", error) from error
    except NotADirectoryError as error: raise DatabasePreparationError("ROOT_NOT_DIRECTORY", error) from error
    except PermissionError as error: raise DatabasePreparationError("INVALID_PERMISSIONS", error) from error
    except RuntimeError as error: raise DatabasePreparationError("SYMLINK_REJECTED", error) from error
    except OSError as error:
        raise DatabasePreparationError(_reason_from_os(error, preparation=True, root=True), error) from error


def prepare_database_storage(project_root: Path) -> DatabaseStoragePreparationReceipt:
    logger=logging.getLogger("continuum.database")
    root = _exact_root(project_root); uid = os.geteuid(); root_fd = data_fd = lock_fd = None
    changed = created = locked = False; previous = 0; lock_name = _LOCK_NAME
    cleanup: list[CleanupFailure] = []
    _log(logger,logging.INFO,"database.storage_prepare_begin","prepare_storage")
    try:
        directory_flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_DIRECTORY
        try: root_fd = os.open(root, directory_flags)
        except OSError as error: raise DatabasePreparationError(_reason_from_os(error,preparation=True,root=True),error) from error
        root_info = os.fstat(root_fd)
        if not stat.S_ISDIR(root_info.st_mode): raise DatabasePreparationError("ROOT_NOT_DIRECTORY")
        if root_info.st_uid != uid: raise DatabasePreparationError("INVALID_OWNER")
        try: data_literal=os.stat("DATA",dir_fd=root_fd,follow_symlinks=False)
        except OSError as error: raise DatabasePreparationError(_reason_from_os(error,preparation=True,data=True),error) from error
        if stat.S_ISLNK(data_literal.st_mode): raise DatabasePreparationError("SYMLINK_REJECTED")
        if not stat.S_ISDIR(data_literal.st_mode): raise DatabasePreparationError("NOT_DIRECTORY")
        try: data_fd = os.open("DATA", directory_flags, dir_fd=root_fd)
        except OSError as error: raise DatabasePreparationError(_reason_from_os(error,preparation=True,data=True),error) from error
        data_info = os.fstat(data_fd)
        if not stat.S_ISDIR(data_info.st_mode): raise DatabasePreparationError("NOT_DIRECTORY")
        if data_info.st_uid != uid: raise DatabasePreparationError("INVALID_OWNER")
        data_literal = os.stat("DATA", dir_fd=root_fd, follow_symlinks=False)
        if (data_literal.st_dev,data_literal.st_ino)!=(data_info.st_dev,data_info.st_ino):
            raise DatabasePreparationError("PATH_RACE_DETECTED")
        previous = stat.S_IMODE(data_info.st_mode)
        if previous not in (0o775, 0o700): raise DatabasePreparationError("INVALID_PERMISSIONS")
        changed = previous == 0o775
        if changed:
            os.fchmod(data_fd, 0o700)
            after = os.fstat(data_fd)
            if (after.st_dev, after.st_ino, stat.S_IMODE(after.st_mode)) != (data_info.st_dev, data_info.st_ino, 0o700):
                raise DatabasePreparationError("PATH_RACE_DETECTED")
        try:
            os.stat(lock_name,dir_fd=data_fd,follow_symlinks=False)
        except FileNotFoundError:
            try:
                lock_fd = os.open(lock_name, os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK,
                                  0o600, dir_fd=data_fd)
                created = True; os.fchmod(lock_fd, 0o600)
            except FileExistsError:
                lock_fd = os.open(lock_name, os.O_RDWR|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK, dir_fd=data_fd)
        else:
            lock_fd = os.open(lock_name, os.O_RDWR|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK, dir_fd=data_fd)
        info = os.fstat(lock_fd)
        invalid=_validate_regular(info,uid,empty=True)
        if invalid: raise DatabasePreparationError(invalid)
        if created:
            checked=os.fstat(lock_fd)
            if (checked.st_dev,checked.st_ino,stat.S_IMODE(checked.st_mode))!=(info.st_dev,info.st_ino,0o600):
                raise DatabasePreparationError("PATH_RACE_DETECTED")
        deadline=time.monotonic()+5.0
        while True:
            try: fcntl.flock(lock_fd,fcntl.LOCK_EX|fcntl.LOCK_NB); locked=True; break
            except OSError as error:
                if error.errno==errno.EINTR:
                    if time.monotonic()>=deadline: raise DatabasePreparationError("PREPARATION_FAILED",error) from error
                    continue
                if error.errno not in (errno.EACCES,errno.EAGAIN): raise DatabasePreparationError("PREPARATION_FAILED",error) from error
                remaining=deadline-time.monotonic()
                if remaining<=0: raise DatabasePreparationError("PREPARATION_FAILED",error) from error
                time.sleep(min(.010,remaining))
        literal = os.stat(lock_name, dir_fd=data_fd, follow_symlinks=False)
        if (literal.st_dev, literal.st_ino) != (info.st_dev, info.st_ino): raise DatabasePreparationError("PATH_RACE_DETECTED")
        receipt = DatabaseStoragePreparationReceipt(root_info.st_dev,root_info.st_ino,data_info.st_dev,data_info.st_ino,
            uid,data_info.st_gid,previous,0o700,changed,info.st_dev,info.st_ino,created)
        fcntl.flock(lock_fd,fcntl.LOCK_UN); locked=False; os.close(lock_fd); lock_fd=None
        os.close(data_fd); data_fd=None; os.close(root_fd); root_fd=None
        _log(logger,logging.INFO,"database.storage_prepare_success","prepare_storage")
        return receipt
    except BaseException as primary:
        if (created or changed) and data_fd is None and root_fd is not None:
            try:
                candidate=os.open("DATA",os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_DIRECTORY,dir_fd=root_fd)
                candidate_info=os.fstat(candidate)
                if (candidate_info.st_dev,candidate_info.st_ino)!=(data_info.st_dev,data_info.st_ino):
                    os.close(candidate); raise DatabasePreparationError("PATH_RACE_DETECTED")
                data_fd=candidate
            except BaseException as error: cleanup.append(CleanupFailure("data_mode_restore","PREPARATION_FAILED",error))
        if created and lock_fd is None and data_fd is not None:
            try: lock_fd=os.open(lock_name,os.O_RDWR|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=data_fd)
            except BaseException as error: cleanup.append(CleanupFailure("prepared_lock_unlink","PREPARATION_FAILED",error))
        if created and lock_fd is not None and not any(item.operation=="prepared_lock_unlink" for item in cleanup):
            try:
                current=os.fstat(lock_fd)
                literal=os.stat(lock_name,dir_fd=data_fd,follow_symlinks=False)
                valid=_validate_regular(current,uid,empty=True) is None
                if (current.st_dev,current.st_ino)==(literal.st_dev,literal.st_ino) and valid:
                    if not locked:
                        fcntl.flock(lock_fd,fcntl.LOCK_EX|fcntl.LOCK_NB); locked=True
                    os.unlink(lock_name,dir_fd=data_fd)
            except BaseException as error: cleanup.append(CleanupFailure("prepared_lock_unlink","PREPARATION_FAILED",error))
        if changed and data_fd is not None:
            try: os.fchmod(data_fd,previous)
            except BaseException as error: cleanup.append(CleanupFailure("data_mode_restore","PREPARATION_FAILED",error))
        if locked and lock_fd is not None:
            try: fcntl.flock(lock_fd,fcntl.LOCK_UN)
            except BaseException as error: cleanup.append(CleanupFailure("flock_unlock","LOCK_RELEASE_FAILED",error))
        for name,fd,reason in (("lock_close",lock_fd,"LOCK_RELEASE_FAILED"),("data_close",data_fd,"PREPARATION_FAILED"),("root_close",root_fd,"PREPARATION_FAILED")):
            if fd is not None:
                try: os.close(fd)
                except BaseException as error: cleanup.append(CleanupFailure(name,reason,error))
        if isinstance(primary,DatabasePreparationError): result=DatabasePreparationError(primary.reason_code,primary.cause,tuple(cleanup))
        else: result=DatabasePreparationError("PREPARATION_FAILED",primary,tuple(cleanup))
        _log(logger,logging.ERROR,"database.storage_prepare_failed","prepare_storage",result.reason_code)
        raise result from primary


def rollback_database_storage(project_root: Path, receipt: DatabaseStoragePreparationReceipt) -> None:
    if type(project_root) is not type(Path()): raise TypeError("project_root must have exact Path type")
    if type(receipt) is not DatabaseStoragePreparationReceipt: raise TypeError("receipt must be exact receipt")
    root = _exact_root(project_root); root_fd = data_fd = lock_fd = None; locked = False
    logger=logging.getLogger("continuum.database")
    try:
        flags=os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_DIRECTORY
        root_fd=os.open(root,flags); ri=os.fstat(root_fd)
        data_fd=os.open("DATA",flags,dir_fd=root_fd); di=os.fstat(data_fd)
        if (ri.st_dev, ri.st_ino, di.st_dev, di.st_ino, di.st_uid, di.st_gid) != (
            receipt.root_device, receipt.root_inode, receipt.data_device, receipt.data_inode,
            receipt.owner_uid, receipt.group_gid): raise DatabasePreparationError("RECEIPT_MISMATCH")
        if stat.S_IMODE(di.st_mode)!=receipt.final_mode: raise DatabasePreparationError("RECEIPT_MISMATCH")
        lock_fd=os.open(_LOCK_NAME,os.O_RDWR|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=data_fd)
        li=os.fstat(lock_fd)
        if (li.st_dev, li.st_ino) != (receipt.lock_device, receipt.lock_inode): raise DatabasePreparationError("RECEIPT_MISMATCH")
        if _validate_regular(li,receipt.owner_uid,empty=True) is not None: raise DatabasePreparationError("RECEIPT_MISMATCH")
        fcntl.flock(lock_fd,fcntl.LOCK_EX|fcntl.LOCK_NB); locked=True
        literal=os.stat(_LOCK_NAME,dir_fd=data_fd,follow_symlinks=False)
        if (literal.st_dev,literal.st_ino)!=(li.st_dev,li.st_ino): raise DatabasePreparationError("RECEIPT_MISMATCH")
        for name in _ARTIFACTS:
            try: os.stat(name,dir_fd=data_fd,follow_symlinks=False)
            except FileNotFoundError: continue
            else: raise DatabasePreparationError("RECEIPT_MISMATCH")
        # Proof is complete before either rollback mutation.
        if receipt.lock_created: os.unlink(_LOCK_NAME,dir_fd=data_fd)
        if receipt.mode_changed: os.fchmod(data_fd,receipt.previous_mode)
        if locked: fcntl.flock(lock_fd,fcntl.LOCK_UN); locked=False
        if lock_fd is not None: os.close(lock_fd); lock_fd=None
        os.close(data_fd); data_fd=None; os.close(root_fd); root_fd=None
        _log(logger,logging.INFO,"database.storage_rollback","rollback_storage")
    except BaseException as error:
        cleanup=[]
        if locked and lock_fd is not None:
            try: fcntl.flock(lock_fd,fcntl.LOCK_UN)
            except BaseException as failure: cleanup.append(CleanupFailure("flock_unlock","LOCK_RELEASE_FAILED",failure))
        for operation,fd,reason in (("lock_close",lock_fd,"LOCK_RELEASE_FAILED"),("data_close",data_fd,"PREPARATION_FAILED"),("root_close",root_fd,"PREPARATION_FAILED")):
            if fd is not None:
                try: os.close(fd)
                except BaseException as failure: cleanup.append(CleanupFailure(operation,reason,failure))
        if isinstance(error,DatabasePreparationError):
            raise DatabasePreparationError(error.reason_code,error.cause,tuple(cleanup)) from error
        raise DatabasePreparationError("RECEIPT_MISMATCH",error,tuple(cleanup)) from error


class _Transaction(AbstractContextManager[None]):
    def __init__(self, owner: "SQLiteConnection", retain_lock: bool = False, operation: str = "begin") -> None:
        self.owner, self.used, self.retain_lock, self.operation = owner, False, retain_lock, operation
    def __enter__(self) -> None:
        if self.used: raise TransactionError("BEGIN_FAILED")
        self.used = True; self.owner._begin(self.operation); return None
    def __exit__(self, exc_type: object, exc: object, traceback: object) -> bool:
        self.owner._finish(exc, self.retain_lock); return False


class SQLiteConnection:
    def __init__(self, project_root: Path, database_path: str, *, logger: logging.Logger | None = None) -> None:
        if type(project_root) is not type(Path()) or type(database_path) is not str: raise TypeError("invalid connection input type")
        if database_path != _DATABASE_PATH: raise UnsafeDatabasePathError("UNSAFE_PATH")
        if logger is None: logger = logging.getLogger("continuum.database")
        if not isinstance(logger, logging.Logger): raise TypeError("logger must be Logger")
        _capabilities()
        try: self._root = project_root.resolve(strict=True)
        except RuntimeError as error: raise UnsafeDatabasePathError("SYMLINK_REJECTED") from error
        except OSError as error:
            raise DatabaseConnectionError(_reason_from_os(error,preparation=False,root=True),error) from error
        self._path = self._root / "DATA/continuum.db"
        self._logger = logger; self._backend: sqlite3.Connection | None = None; self._tx = False
        self._tx_lock_fd: int | None = None
        self._flock_held = False
        self._aux_fd: int | None = None
        self._root_identity: tuple[int,int] | None = None
        self._data_identity: tuple[int,int] | None = None
        self._database_identity: tuple[int,int] | None = None
        self._owned_artifacts: dict[str,tuple[int,int]] = {}
        self._created_database = False
        self._artifact_cleanup_manual = False
        self._artifact_cleanup_terminal = False
        self._terminal_close_finalized = True
        self._initializing = False
        self._schema_committed = False
        self._cleanup_history: dict[str,CleanupFailure] = {}
        self._poison: TransactionError | None = None
        self._close_failed = False
        self._lock_cleanup_pending = False
        self._lock = threading.RLock(); self._thread = threading.get_ident(); self._pid = os.getpid()

    def _owner(self) -> None:
        if os.getpid() != self._pid: raise DatabaseConnectionError("PROCESS_VIOLATION")
        if threading.get_ident() != self._thread: raise DatabaseConnectionError("THREAD_VIOLATION")

    @property
    def is_open(self) -> bool:
        with self._lock:
            self._owner()
            return self._backend is not None or self._aux_fd is not None or self._tx_lock_fd is not None
    @property
    def database_path(self) -> Path:
        with self._lock: self._owner(); return self._path

    def open(self) -> None:
        self._open(False)

    def _open_for_initialization(self) -> None:
        self._open(True)

    def _open(self, retain_lock: bool) -> None:
        with self._lock:
            self._owner()
            if self._artifact_cleanup_manual: raise DatabaseConnectionError("PARTIAL_ARTIFACT_RETAINED")
            if self._poison is not None: raise TransactionError("ROLLBACK_UNCERTAIN", self._poison)
            if self._close_failed: raise DatabaseConnectionError("CLOSE_FAILED_STATE")
            if self._backend is not None: return
            self._terminal_close_finalized=False
            operation="initialize" if retain_lock else "open"
            _log(self._logger,logging.INFO,"database.open_begin",operation)
            root_fd=data_fd=None; lock_fd=None; backend=None; pragma_phase=False
            try:
                flags=os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_DIRECTORY
                root_fd=os.open(self._root,flags); ri=os.fstat(root_fd)
                if not stat.S_ISDIR(ri.st_mode): raise DatabaseConnectionError("ROOT_NOT_DIRECTORY")
                if ri.st_uid!=os.geteuid(): raise DatabaseConnectionError("INVALID_OWNER")
                dl=os.stat("DATA",dir_fd=root_fd,follow_symlinks=False)
                if stat.S_ISLNK(dl.st_mode): raise DatabaseConnectionError("SYMLINK_REJECTED")
                if not stat.S_ISDIR(dl.st_mode): raise DatabaseConnectionError("NOT_DIRECTORY")
                data_fd=os.open("DATA",flags,dir_fd=root_fd); di=os.fstat(data_fd)
                if not stat.S_ISDIR(di.st_mode): raise DatabaseConnectionError("NOT_DIRECTORY")
                if di.st_uid!=os.geteuid(): raise DatabaseConnectionError("INVALID_OWNER")
                if stat.S_IMODE(di.st_mode)!=0o700: raise DatabaseConnectionError("INVALID_PERMISSIONS")
                dl=os.stat("DATA",dir_fd=root_fd,follow_symlinks=False)
                if (dl.st_dev,dl.st_ino)!=(di.st_dev,di.st_ino): raise DatabaseConnectionError("PATH_RACE_DETECTED")
                self._root_identity=(ri.st_dev,ri.st_ino); self._data_identity=(di.st_dev,di.st_ino)
                # Preliminary observations are non-mutating and descriptor-relative.
                observed={}
                for name in _ARTIFACTS:
                    try: observed[name]=os.stat(name,dir_fd=data_fd,follow_symlinks=False)
                    except FileNotFoundError: observed[name]=None
                if observed["continuum.db"] is not None:
                    self._aux_fd=os.open("continuum.db",os.O_RDWR|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=data_fd)
                    ai=os.fstat(self._aux_fd); invalid=_validate_regular(ai,os.geteuid())
                    if invalid: raise DatabaseConnectionError(invalid)
                    self._database_identity=(ai.st_dev,ai.st_ino)
                lock_fd=self._acquire_lock(operation,data_fd=data_fd)
                self._tx_lock_fd=lock_fd; self._flock_held=True; lock_fd=None
                # Under-flock observation is authoritative.
                for name in _ARTIFACTS[1:]:
                    try: os.stat(name,dir_fd=data_fd,follow_symlinks=False)
                    except FileNotFoundError: pass
                    else: raise DatabaseConnectionError("RECOVERY_REQUIRED")
                try: current=os.stat("continuum.db",dir_fd=data_fd,follow_symlinks=False)
                except FileNotFoundError:
                    if self._aux_fd is not None or observed["continuum.db"] is not None:
                        raise DatabaseConnectionError("PATH_RACE_DETECTED")
                    self._aux_fd=os.open("continuum.db",os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK,
                                         0o600,dir_fd=data_fd)
                    self._created_database=True; self._initializing=True
                    self._artifact_cleanup_manual=False; self._artifact_cleanup_terminal=False
                    os.fchmod(self._aux_fd,0o600); current=os.fstat(self._aux_fd)
                else:
                    if self._aux_fd is None:
                        # A cooperating predecessor may have created the file
                        # while this attempt waited for the persistent flock.
                        if observed["continuum.db"] is not None: raise DatabaseConnectionError("PATH_RACE_DETECTED")
                        self._aux_fd=os.open("continuum.db",os.O_RDWR|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=data_fd)
                    else:
                        preliminary=os.fstat(self._aux_fd)
                        if (current.st_dev,current.st_ino)!=(preliminary.st_dev,preliminary.st_ino):
                            raise DatabaseConnectionError("PATH_RACE_DETECTED")
                ai=os.fstat(self._aux_fd); invalid=_validate_regular(ai,os.geteuid())
                if invalid: raise DatabaseConnectionError(invalid)
                if (current.st_dev,current.st_ino)!=(ai.st_dev,ai.st_ino): raise DatabaseConnectionError("PATH_RACE_DETECTED")
                self._database_identity=(ai.st_dev,ai.st_ino)
                if self._created_database: self._owned_artifacts["continuum.db"]=self._database_identity
                backend = sqlite3.connect(self._path,timeout=5.0,isolation_level=None,check_same_thread=True,uri=False)
                rows=backend.execute("PRAGMA database_list").fetchall()
                if len(rows)!=1 or rows[0][0:2]!=(0,"main") or Path(rows[0][2]).resolve()!=self._path:
                    raise DatabaseConnectionError("PATH_RACE_DETECTED")
                after=os.stat("continuum.db",dir_fd=data_fd,follow_symlinks=False)
                if (after.st_dev,after.st_ino)!=self._database_identity: raise DatabaseConnectionError("PATH_RACE_DETECTED")
                try: os.close(self._aux_fd); self._aux_fd=None
                except OSError as error:
                    self._history("auxiliary_close",error); self._close_failed=True
                    raise DatabaseConnectionError("CLOSE_FAILED",error,self._history_tuple()) from error
                pragma_phase=True
                for statement in ("PRAGMA foreign_keys = ON", "PRAGMA busy_timeout = 5000", "PRAGMA journal_mode = DELETE", "PRAGMA synchronous = FULL", "PRAGMA trusted_schema = OFF"):
                    backend.execute(statement).fetchall()
                expected = (("foreign_keys", 1), ("busy_timeout", 5000), ("journal_mode", "delete"), ("synchronous", 2), ("trusted_schema", 0))
                for name,value in expected:
                    row=backend.execute(f"PRAGMA {name}").fetchone()
                    if type(row) is not tuple or len(row)!=1 or row[0]!=value:
                        raise DatabaseConnectionError("PRAGMA_REJECTED")
                pragma_phase=False
                try: os.close(data_fd); data_fd=None; os.close(root_fd); root_fd=None
                except OSError as error: raise DatabaseConnectionError("OPEN_FAILED",error) from error
                self._backend = backend
                self._initializing=retain_lock
                if not retain_lock:
                    try: self._release_transaction_lock()
                    except TransactionError as error:
                        raise DatabaseConnectionError("LOCK_RELEASE_FAILED",error,self._history_tuple()) from error
                    self._created_database=False; self._owned_artifacts.clear()
                _log(self._logger,logging.INFO,"database.open_success",operation)
            except BaseException as raw:
                if isinstance(raw,DatabaseError): primary=raw
                elif isinstance(raw,sqlite3.Error) and pragma_phase:
                    primary=DatabaseConnectionError("PRAGMA_REJECTED",raw)
                elif isinstance(raw,sqlite3.Error): primary=self._map_sqlite(raw,operation,"OPEN_FAILED")
                elif isinstance(raw,OSError): primary=DatabaseConnectionError(_reason_from_os(raw,preparation=False),raw)
                else: raise
                cleanup=self._cleanup_open_failure(backend,data_fd)
                _log(self._logger,logging.ERROR,"database.open_failed",operation,getattr(primary,"reason_code","OPEN_FAILED"))
                if cleanup and isinstance(primary,DatabaseConnectionError):
                    primary=DatabaseConnectionError(primary.reason_code,primary.cause,cleanup)
                raise primary from (getattr(primary,"cause",None) or raw)
            finally:
                for fd in (data_fd,root_fd):
                    if fd is not None:
                        try: os.close(fd)
                        except OSError: pass

    def _acquire_lock(self, operation: str, *, data_fd: int | None = None) -> int:
        own_data=None
        try:
            if data_fd is None:
                own_data=os.open(self._root/"DATA",os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_DIRECTORY)
                data_fd=own_data
            fd = os.open(_LOCK_NAME, os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK,dir_fd=data_fd)
            info = os.fstat(fd)
            invalid=_validate_regular(info,os.geteuid(),empty=True)
            if invalid:
                os.close(fd); raise DatabaseConnectionError(invalid)
            deadline = time.monotonic() + 5.0
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    literal=os.stat(_LOCK_NAME,dir_fd=data_fd,follow_symlinks=False)
                    if (literal.st_dev,literal.st_ino)!=(info.st_dev,info.st_ino):
                        self._release_lock(fd); raise DatabaseConnectionError("PATH_RACE_DETECTED")
                    return fd
                except OSError as error:
                    if error.errno == errno.EINTR:
                        if time.monotonic() >= deadline: os.close(fd); raise DatabaseBusyError(operation)
                        continue
                    if error.errno not in (errno.EACCES, errno.EAGAIN): os.close(fd); raise DatabaseConnectionError("LOCK_FAILED", error) from error
                    remaining = deadline - time.monotonic()
                    if remaining <= 0: os.close(fd); raise DatabaseBusyError(operation)
                    time.sleep(min(0.010, remaining))
        except DatabaseError: raise
        except FileNotFoundError as error: raise DatabaseConnectionError("STORAGE_NOT_PREPARED", error) from error
        except OSError as error: raise DatabaseConnectionError("LOCK_FAILED", error) from error
        finally:
            if own_data is not None: os.close(own_data)

    @staticmethod
    def _release_lock(fd: int) -> None:
        try: fcntl.flock(fd, fcntl.LOCK_UN)
        finally: os.close(fd)

    def _history(self, operation: str, cause: BaseException) -> None:
        if operation not in self._cleanup_history:
            self._cleanup_history[operation]=CleanupFailure(operation,_CLEANUP_REASONS[operation],cause)

    def _history_tuple(self) -> tuple[CleanupFailure,...]:
        return tuple(self._cleanup_history[name] for name in _CLEANUP_REASONS if name in self._cleanup_history)

    def _finalize_terminal_close(self) -> tuple[CleanupFailure,...]:
        """Finalize one resource-terminal lifecycle without erasing manual evidence."""
        snapshot=self._history_tuple()
        if self._terminal_close_finalized and (self._artifact_cleanup_manual or not self._cleanup_history):
            return snapshot
        if self._backend is not None or self._aux_fd is not None or self._tx_lock_fd is not None:
            return snapshot
        if self._close_failed or self._lock_cleanup_pending:
            return snapshot
        self._close_failed=False; self._lock_cleanup_pending=False; self._initializing=False
        self._tx=False; self._poison=None; self._schema_committed=False
        self._terminal_close_finalized=True
        if not self._artifact_cleanup_manual:
            self._created_database=False; self._artifact_cleanup_terminal=False
            self._owned_artifacts.clear(); self._cleanup_history.clear()
        return snapshot

    @staticmethod
    def _sqlite_family(error: sqlite3.Error, constants: tuple[int,...]) -> bool:
        code=getattr(error,"sqlite_errorcode",None)
        return type(code) is int and (code & 0xFF) in constants

    def _map_sqlite(self,error: sqlite3.Error,operation: str,default: str) -> DatabaseError:
        if self._sqlite_family(error,(sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)):
            return DatabaseBusyError(operation)
        if self._sqlite_family(error,(sqlite3.SQLITE_CORRUPT,sqlite3.SQLITE_NOTADB)):
            return DatabaseConnectionError("DATABASE_CORRUPT",error)
        return DatabaseConnectionError(default,error)

    def _release_transaction_lock(self) -> None:
        if self._tx_lock_fd is None: return
        fd=self._tx_lock_fd; unlock_error=None; close_error=None
        if self._flock_held:
            try: fcntl.flock(fd,fcntl.LOCK_UN); self._flock_held=False
            except OSError as error:
                unlock_error=error; self._history("flock_unlock",error)
        try:
            os.close(fd); self._tx_lock_fd=None; self._flock_held=False
        except OSError as error:
            close_error=error; self._history("lock_close",error)
        if unlock_error is not None or close_error is not None:
            # An explicit unlock error is cleanup uncertainty even when close
            # supplied the kernel-release guarantee.  Only public close may
            # normalize this terminal cleanup-only state.
            self._close_failed=True; self._lock_cleanup_pending=True
            cause=unlock_error or close_error
            raise TransactionError("LOCK_RELEASE_FAILED",cause,cleanup_errors=self._history_tuple()) from cause
        self._lock_cleanup_pending=False

    def _cleanup_open_failure(self,backend: sqlite3.Connection | None,data_fd: int | None) -> tuple[CleanupFailure,...]:
        if backend is not None:
            try: backend.close(); self._backend=None
            except sqlite3.Error as error: self._history("sqlite_close",error); self._backend=backend; self._close_failed=True; return self._history_tuple()
        if self._aux_fd is not None and "auxiliary_close" in self._cleanup_history:
            self._close_failed=True; return self._history_tuple()
        if self._aux_fd is not None:
            try: os.close(self._aux_fd); self._aux_fd=None
            except OSError as error: self._history("auxiliary_close",error); self._close_failed=True; return self._history_tuple()
        database_terminal=not self._created_database
        if self._created_database and data_fd is not None and self._database_identity is not None:
            try:
                current=os.stat("continuum.db",dir_fd=data_fd,follow_symlinks=False)
                if (current.st_dev,current.st_ino)==self._database_identity and _validate_regular(current,os.geteuid()) is None:
                    os.unlink("continuum.db",dir_fd=data_fd); database_terminal=True
                else:
                    self._artifact_cleanup_manual=True
                    self._history("database_unlink",DatabaseConnectionError("PARTIAL_ARTIFACT_RETAINED"))
            except FileNotFoundError: database_terminal=True
            except BaseException as error:
                self._artifact_cleanup_manual=True; self._history("database_unlink",error)
        if database_terminal:
            self._artifact_cleanup_terminal=True; self._created_database=False; self._owned_artifacts.pop("continuum.db",None)
        if self._tx_lock_fd is not None:
            try: self._release_transaction_lock()
            except TransactionError: pass
        snapshot=self._history_tuple()
        self._finalize_terminal_close()
        return snapshot

    def close(self) -> None:
        with self._lock:
            self._owner()
            if self._poison is not None:
                original=self._poison; backend=self._require()
                try:
                    backend.execute("ROLLBACK"); self._tx=False; self._poison=None
                except sqlite3.Error: pass
                try:
                    backend.close()
                except sqlite3.Error as error:
                    self._close_failed=True; self._history("sqlite_close",error)
                    raise TransactionError(original.reason_code,original.cause,original.rollback_error,self._history_tuple()) from error
                self._backend=None; self._tx=False; self._poison=None
                try: self._terminal_initialization_cleanup()
                except TransactionError as error:
                    raise TransactionError(original.reason_code,original.cause,original.rollback_error,self._history_tuple()) from error
                self._finalize_terminal_close()
                return
            if self._tx: raise TransactionError("ACTIVE_TRANSACTION")
            if self._lock_cleanup_pending and self._tx_lock_fd is not None:
                try: self._release_transaction_lock()
                except TransactionError as error:
                    raise DatabaseConnectionError("LOCK_RELEASE_FAILED",error,self._history_tuple()) from error
            elif self._lock_cleanup_pending:
                # lock-fd close already supplied terminal kernel release;
                # do not repeat the failed explicit unlock.
                self._lock_cleanup_pending=False
            if self._backend is not None:
                try: self._backend.close()
                except sqlite3.Error as error:
                    self._close_failed=True; self._history("sqlite_close",error)
                    raise DatabaseConnectionError("CLOSE_FAILED",error,self._history_tuple()) from error
                self._backend=None
            if self._aux_fd is not None:
                try: os.close(self._aux_fd); self._aux_fd=None
                except OSError as error:
                    self._close_failed=True; self._history("auxiliary_close",error)
                    raise DatabaseConnectionError("CLOSE_FAILED",error,self._history_tuple()) from error
            if self._initializing:
                try: self._terminal_initialization_cleanup()
                except TransactionError as error:
                    raise DatabaseConnectionError("LOCK_RELEASE_FAILED",error,self._history_tuple()) from error
            elif self._tx_lock_fd is not None:
                try: self._release_transaction_lock()
                except TransactionError as error:
                    raise DatabaseConnectionError("LOCK_RELEASE_FAILED",error,self._history_tuple()) from error
            self._close_failed=False; self._lock_cleanup_pending=False
            self._finalize_terminal_close()
            _log(self._logger,logging.INFO,"database.close","close")

    def _terminal_initialization_cleanup(self) -> None:
        """Finish retained initialization resources after transaction certainty."""
        if self._initializing and not self._schema_committed and self._created_database:
            if self._artifact_cleanup_manual or self._artifact_cleanup_terminal:
                if self._tx_lock_fd is not None: self._release_transaction_lock()
                self._close_failed=False; self._initializing=False
                self._finalize_terminal_close()
                return
            if self._tx_lock_fd is None or not self._flock_held:
                self._artifact_cleanup_manual=True
                self._history("database_unlink",DatabaseConnectionError("PARTIAL_ARTIFACT_RETAINED"))
                self._close_failed=False; self._initializing=False
                self._finalize_terminal_close()
                return
            root_fd=data_fd=None
            try:
                flags=os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_DIRECTORY
                root_fd=os.open(self._root,flags); root_info=os.fstat(root_fd)
                if self._root_identity!=(root_info.st_dev,root_info.st_ino) or root_info.st_uid!=os.geteuid() or not stat.S_ISDIR(root_info.st_mode):
                    raise DatabaseConnectionError("PATH_RACE_DETECTED")
                data_fd=os.open("DATA",flags,dir_fd=root_fd); data_info=os.fstat(data_fd)
                if (self._data_identity!=(data_info.st_dev,data_info.st_ino) or data_info.st_uid!=os.geteuid()
                        or stat.S_IMODE(data_info.st_mode)!=0o700 or not stat.S_ISDIR(data_info.st_mode)):
                    raise DatabaseConnectionError("PATH_RACE_DETECTED")
                lock_info=os.fstat(self._tx_lock_fd)
                lock_literal=os.stat(_LOCK_NAME,dir_fd=data_fd,follow_symlinks=False)
                if (_validate_regular(lock_info,os.geteuid(),empty=True) is not None
                        or (lock_info.st_dev,lock_info.st_ino)!=(lock_literal.st_dev,lock_literal.st_ino)):
                    raise DatabaseConnectionError("PATH_RACE_DETECTED")
                try:
                    candidates=[]; safe=True; unsafe_operation="database_unlink"
                    for name,operation in zip(_ARTIFACTS,("database_unlink","journal_unlink","wal_unlink","shm_unlink")):
                        try: current=os.stat(name,dir_fd=data_fd,follow_symlinks=False)
                        except FileNotFoundError: continue
                        identity=(current.st_dev,current.st_ino)
                        if name!="continuum.db" and name not in self._owned_artifacts:
                            self._owned_artifacts[name]=identity
                        if self._owned_artifacts.get(name)!=identity or _validate_regular(current,os.geteuid()) is not None:
                            safe=False; unsafe_operation=operation; break
                        candidates.append((name,operation))
                    if not safe:
                        self._artifact_cleanup_manual=True
                        self._history(unsafe_operation,DatabaseConnectionError("PARTIAL_ARTIFACT_RETAINED"))
                        candidates=[]
                    for name,operation in candidates:
                        try: os.unlink(name,dir_fd=data_fd)
                        except OSError as error:
                            self._artifact_cleanup_manual=True; self._history(operation,error); break
                finally:
                    os.close(data_fd); data_fd=None
                    os.close(root_fd); root_fd=None
            except (OSError,DatabaseError) as error:
                self._artifact_cleanup_manual=True; self._history("database_unlink",error)
            finally:
                for fd in (data_fd,root_fd):
                    if fd is not None:
                        try: os.close(fd)
                        except OSError as error: self._history("database_unlink",error)
        if self._tx_lock_fd is not None: self._release_transaction_lock()
        if not self._artifact_cleanup_manual:
            self._artifact_cleanup_terminal=True; self._created_database=False; self._owned_artifacts.clear()
        self._close_failed=False; self._initializing=False
        self._finalize_terminal_close()

    def _abort_initialization(self, schema_commit_succeeded: bool) -> tuple[CleanupFailure,...]:
        """Perform one ordered initialization cleanup pass; retain failed handles."""
        with self._lock:
            self._schema_committed=schema_commit_succeeded
            if self._backend is not None and self._poison is None:
                try: self._backend.close(); self._backend=None; self._tx=False
                except sqlite3.Error as error:
                    self._close_failed=True; self._history("sqlite_close",error); return self._history_tuple()
            if self._poison is not None:
                # Public close implements rollback retry + close under retained flock.
                try: self.close()
                except TransactionError: return self._history_tuple()
            elif self._backend is None:
                try: self._terminal_initialization_cleanup()
                except (DatabaseError,OSError) as error:
                    self._close_failed=True
            return self._history_tuple()

    def _mark_initialization_committed(self) -> None:
        with self._lock: self._schema_committed=True

    def _require(self) -> sqlite3.Connection:
        if self._backend is None: raise DatabaseClosedError()
        return self._backend
    def health_check(self) -> bool:
        with self._lock:
            self._owner()
            if self._artifact_cleanup_manual: raise DatabaseConnectionError("PARTIAL_ARTIFACT_RETAINED")
            if self._poison is not None: raise TransactionError("ROLLBACK_UNCERTAIN", self._poison)
            if self._close_failed: raise DatabaseConnectionError("CLOSE_FAILED_STATE")
            try:
                result=self._require().execute("SELECT 1").fetchone()
                if result!=(1,): raise DatabaseConnectionError("HEALTH_CHECK_FAILED")
                return True
            except DatabaseClosedError: raise
            except sqlite3.Error as error:
                mapped=self._map_sqlite(error,"health_check","HEALTH_CHECK_FAILED")
                raise mapped from error
    def transaction(self) -> AbstractContextManager[None]:
        with self._lock:
            self._owner()
            if self._artifact_cleanup_manual: raise DatabaseConnectionError("PARTIAL_ARTIFACT_RETAINED")
            if self._poison is not None: raise TransactionError("ROLLBACK_UNCERTAIN", self._poison)
            if self._close_failed: raise DatabaseConnectionError("CLOSE_FAILED_STATE")
            self._require(); return _Transaction(self)
    def _transaction_for(self, operation: str) -> AbstractContextManager[None]:
        with self._lock:
            self._owner()
            if operation not in ("insert_record",): raise DatabaseConfigurationError("INVALID_CONFIGURATION")
            if self._artifact_cleanup_manual: raise DatabaseConnectionError("PARTIAL_ARTIFACT_RETAINED")
            if self._poison is not None: raise TransactionError("ROLLBACK_UNCERTAIN",self._poison) from self._poison
            if self._close_failed: raise DatabaseConnectionError("CLOSE_FAILED_STATE")
            self._require(); return _Transaction(self,False,operation)
    def _initialization_transaction(self) -> AbstractContextManager[None]:
        with self._lock:
            self._owner()
            if self._artifact_cleanup_manual: raise DatabaseConnectionError("PARTIAL_ARTIFACT_RETAINED")
            self._require()
            if self._tx_lock_fd is None: raise DatabaseConnectionError("LOCK_FAILED")
            return _Transaction(self,True,"initialize")
    def _release_initialization_lock(self) -> None:
        with self._lock:
            try: self._release_transaction_lock()
            except TransactionError as error:
                raise DatabaseConnectionError("LOCK_RELEASE_FAILED",error,self._history_tuple()) from error
            self._initializing=False; self._created_database=False; self._schema_committed=False
    def _begin(self, requested_operation: str = "begin") -> None:
        with self._lock:
            if self._artifact_cleanup_manual: raise DatabaseConnectionError("PARTIAL_ARTIFACT_RETAINED")
            if self._tx: raise NestedTransactionError()
            if self._poison is not None: raise TransactionError("ROLLBACK_UNCERTAIN",self._poison) from self._poison
            operation="initialize" if self._initializing else requested_operation
            retained=self._tx_lock_fd is not None
            lock_fd = self._tx_lock_fd if retained else self._acquire_lock(operation)
            try:
                self._require().execute("BEGIN IMMEDIATE"); self._tx=True; self._tx_lock_fd=lock_fd; self._flock_held=True
            except sqlite3.Error as error:
                if self._sqlite_family(error,(sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)):
                    raise DatabaseBusyError(operation) from error
                raise TransactionError("BEGIN_FAILED", error) from error
            finally:
                if not self._tx and not retained: self._release_lock(lock_fd)
    def _finish(self, exc: object, retain_lock: bool = False) -> None:
        with self._lock:
            backend = self._require()
            if exc is None:
                try: backend.execute("COMMIT")
                except sqlite3.Error as error:
                    rollback = None
                    try: backend.execute("ROLLBACK"); self._tx=False
                    except sqlite3.Error as second: rollback = second
                    self._tx = rollback is not None
                    failure = TransactionError("COMMIT_FAILED", error, rollback)
                    if rollback is not None:
                        self._poison = failure
                    elif not retain_lock:
                        try: self._release_transaction_lock()
                        except TransactionError:
                            failure=TransactionError("COMMIT_FAILED",error,None,self._history_tuple())
                    raise failure from error
            else:
                try: backend.execute("ROLLBACK")
                except sqlite3.Error as error:
                    failure = TransactionError("ROLLBACK_FAILED", exc if isinstance(exc, BaseException) else None, error)
                    self._poison = failure
                    raise failure from error
            self._tx = False
            if not retain_lock and self._poison is None and self._tx_lock_fd is not None:
                try: self._release_transaction_lock()
                except TransactionError as release:
                    cause=exc if isinstance(exc,BaseException) else None
                    raise TransactionError("LOCK_RELEASE_FAILED",cause,cleanup_errors=self._history_tuple()) from release
    def __enter__(self) -> "SQLiteConnection": self.open(); return self
    def __exit__(self, exc_type: object, exc: object, traceback: object) -> bool: self.close(); return False
    def _execute(self, sql: str, parameters: tuple[object, ...] = ()) -> sqlite3.Cursor:
        if self._artifact_cleanup_manual: raise DatabaseConnectionError("PARTIAL_ARTIFACT_RETAINED")
        return self._require().execute(sql, parameters)
