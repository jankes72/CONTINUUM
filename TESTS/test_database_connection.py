"""Isolated connection, transaction, and preparation contract tests."""
from __future__ import annotations
import errno, fcntl, logging, os, sqlite3, stat, subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path
from unittest.mock import patch
from DATABASE.connection import (CleanupFailure, DatabaseBusyError, DatabaseClosedError,
    DatabaseConfigurationError, DatabaseConnectionError, DatabasePreparationError,
    DatabaseStoragePreparationReceipt, NestedTransactionError, SQLiteConnection, TransactionError,
    UnsafeDatabasePathError, prepare_database_storage, rollback_database_storage)
from DATABASE.connection import _validate_regular

class ConnectionTests(unittest.TestCase):
    def root(self):
        temp=tempfile.TemporaryDirectory(); root=Path(temp.name); (root/"DATA").mkdir(mode=0o775); os.chmod(root/"DATA",0o775); return temp,root
    def test_preparation_receipt_idempotency_and_rollback(self):
        temp,root=self.root()
        try:
            receipt=prepare_database_storage(root); self.assertEqual(0o700,(root/"DATA").stat().st_mode&0o777)
            self.assertTrue((root/"DATA/.continuum-db.lock").is_file()); second=prepare_database_storage(root)
            self.assertFalse(second.mode_changed); self.assertFalse(second.lock_created)
            rollback_database_storage(root,receipt); self.assertEqual(0o775,(root/"DATA").stat().st_mode&0o777)
            self.assertFalse((root/"DATA/.continuum-db.lock").exists())
        finally: temp.cleanup()
    def test_connection_lifecycle_health_and_transaction(self):
        temp,root=self.root()
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db")
            self.assertFalse(connection.is_open); connection.open(); connection.open(); self.assertTrue(connection.health_check())
            with connection.transaction():
                connection._execute("CREATE TABLE proof(value BLOB NOT NULL)")
                with self.assertRaises(NestedTransactionError):
                    with connection.transaction(): pass
                with self.assertRaises(TransactionError): connection.close()
            connection.close(); connection.close(); self.assertFalse(connection.is_open)
            with self.assertRaises(DatabaseClosedError): connection.health_check()
        finally: temp.cleanup()
    def test_exception_rolls_back(self):
        temp,root=self.root()
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db"); connection.open()
            with self.assertRaisesRegex(ValueError,"caller"):
                with connection.transaction():
                    connection._execute("CREATE TABLE rollback_proof(value INTEGER)"); raise ValueError("caller")
            self.assertIsNone(connection._execute("SELECT name FROM sqlite_schema WHERE name='rollback_proof'").fetchone()); connection.close()
        finally: temp.cleanup()
    def test_rollback_rejects_database_presence(self):
        temp,root=self.root()
        try:
            receipt=prepare_database_storage(root); (root/"DATA/continuum.db").write_bytes(b"")
            with self.assertRaises(DatabasePreparationError): rollback_database_storage(root,receipt)
        finally: temp.cleanup()

    def test_exact_public_type_and_value_boundaries_are_side_effect_free(self):
        temp,root=self.root()
        try:
            for value in (str(root),None,1):
                with self.subTest(value=type(value).__name__),self.assertRaises(TypeError): prepare_database_storage(value)
            self.assertEqual([],list((root/"DATA").iterdir()))
            for path in ("continuum.db","DATA/../DATA/continuum.db","DATA/other.db"):
                with self.subTest(path=path),self.assertRaises(UnsafeDatabasePathError): SQLiteConnection(root,path)
            with self.assertRaises(TypeError): SQLiteConnection(root,1)
            with self.assertRaises(TypeError): SQLiteConnection(root,"DATA/continuum.db",logger=object())
        finally: temp.cleanup()

    def test_receipt_is_frozen_slotted_and_wrong_receipt_is_nonmutating(self):
        temp,root=self.root()
        try:
            receipt=prepare_database_storage(root)
            self.assertFalse(hasattr(receipt,"__dict__"))
            with self.assertRaises(Exception): receipt.final_mode=0o777
            wrong=DatabaseStoragePreparationReceipt(receipt.root_device,receipt.root_inode+1,receipt.data_device,
                receipt.data_inode,receipt.owner_uid,receipt.group_gid,receipt.previous_mode,receipt.final_mode,
                receipt.mode_changed,receipt.lock_device,receipt.lock_inode,receipt.lock_created)
            before=(stat.S_IMODE((root/"DATA").stat().st_mode),(root/"DATA/.continuum-db.lock").stat().st_ino)
            with self.assertRaises(DatabasePreparationError) as caught: rollback_database_storage(root,wrong)
            self.assertEqual("RECEIPT_MISMATCH",caught.exception.reason_code)
            self.assertEqual(before,(stat.S_IMODE((root/"DATA").stat().st_mode),(root/"DATA/.continuum-db.lock").stat().st_ino))
        finally: temp.cleanup()

    def test_preparation_rejects_permissions_symlinks_and_unsafe_lock(self):
        for variant,reason in (("mode","INVALID_PERMISSIONS"),("symlink","SYMLINK_REJECTED"),("lock_mode","INVALID_PERMISSIONS"),("lock_hardlink","HARDLINK_REJECTED")):
            with self.subTest(variant=variant):
                temp,root=self.root()
                try:
                    data=root/"DATA"
                    if variant=="mode": os.chmod(data,0o755)
                    elif variant=="symlink":
                        data.rmdir(); (root/"actual").mkdir(); data.symlink_to(root/"actual",target_is_directory=True)
                    else:
                        lock=data/".continuum-db.lock"; lock.write_bytes(b""); os.chmod(lock,0o644 if variant=="lock_mode" else 0o600)
                        if variant=="lock_hardlink": os.link(lock,data/"copy")
                    with self.assertRaises(DatabasePreparationError) as caught: prepare_database_storage(root)
                    self.assertEqual(reason,caught.exception.reason_code)
                finally: temp.cleanup()

    def test_open_rejects_storage_and_file_hazards_before_sqlite(self):
        variants=(
            ("missing_lock","STORAGE_NOT_PREPARED"),("data_mode","INVALID_PERMISSIONS"),
            ("sidecar","RECOVERY_REQUIRED"),("db_mode","INVALID_PERMISSIONS"),("db_hardlink","HARDLINK_REJECTED"),
            ("db_directory","NOT_REGULAR_FILE"),("db_fifo","NOT_REGULAR_FILE"),("db_symlink","SYMLINK_REJECTED"),
        )
        for variant,reason in variants:
            with self.subTest(variant=variant):
                temp,root=self.root()
                try:
                    if variant!="missing_lock": prepare_database_storage(root)
                    else: os.chmod(root/"DATA",0o700)
                    data=root/"DATA"
                    if variant=="data_mode": os.chmod(data,0o755)
                    elif variant=="sidecar": (data/"continuum.db-journal").write_bytes(b"")
                    elif variant.startswith("db_"):
                        db=data/"continuum.db"; db.write_bytes(b""); os.chmod(db,0o644 if variant=="db_mode" else 0o600)
                        if variant=="db_hardlink": os.link(db,data/"database-copy")
                        elif variant=="db_directory": db.unlink(); db.mkdir()
                        elif variant=="db_fifo": db.unlink(); os.mkfifo(db,0o600)
                        elif variant=="db_symlink": db.unlink(); db.symlink_to(data/"target")
                    with self.assertRaises(DatabaseConnectionError) as caught: SQLiteConnection(root,"DATA/continuum.db").open()
                    self.assertEqual(reason,caught.exception.reason_code)
                finally: temp.cleanup()

    def test_socket_and_device_modes_are_rejected_by_metadata_boundary(self):
        uid=os.geteuid()
        for mode in (stat.S_IFSOCK|0o600,stat.S_IFCHR|0o600,stat.S_IFBLK|0o600):
            values=[mode,1,1,1,uid,os.getegid(),0,0,0,0]
            self.assertEqual("NOT_REGULAR_FILE",_validate_regular(os.stat_result(values),uid))

    def test_context_reopen_observations_and_owner_precedence(self):
        temp,root=self.root()
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db")
            with connection as entered: self.assertIs(connection,entered)
            self.assertFalse(connection.is_open); connection.open(); connection.close(); connection.open(); self.assertTrue(connection.is_open)
            original_pid,original_thread=connection._pid,connection._thread
            connection._pid=original_pid+1; connection._thread=original_thread+1
            with self.assertRaises(DatabaseConnectionError) as caught: connection.database_path
            self.assertEqual("PROCESS_VIOLATION",caught.exception.reason_code)
            connection._pid=original_pid
            with self.assertRaises(DatabaseConnectionError) as caught: connection.is_open
            self.assertEqual("THREAD_VIOLATION",caught.exception.reason_code)
            connection._thread=original_thread; connection.close()
        finally: temp.cleanup()

    def test_baseexceptions_rollback_and_transaction_single_use(self):
        for failure in (KeyboardInterrupt,SystemExit,GeneratorExit):
            with self.subTest(failure=failure.__name__):
                temp,root=self.root()
                try:
                    prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db"); connection.open()
                    context=connection.transaction()
                    with self.assertRaises(failure):
                        with context:
                            connection._execute("CREATE TABLE rollback_base(value INTEGER)"); raise failure()
                    self.assertIsNone(connection._execute("SELECT name FROM sqlite_schema WHERE name='rollback_base'").fetchone())
                    with self.assertRaises(TransactionError): context.__enter__()
                    connection.close()
                finally: temp.cleanup()

    def test_cleanup_and_error_representations_are_sanitized(self):
        secret=RuntimeError("secret /tmp/path SQL key")
        failure=CleanupFailure("sqlite_close","CLOSE_FAILED",secret)
        self.assertNotIn("secret",str(failure)+repr(failure))
        error=DatabaseConnectionError("OPEN_FAILED",secret,(failure,))
        self.assertNotIn("secret",str(error)+repr(error))
        self.assertIs(secret,error.cause); self.assertIs(secret,error.cleanup_errors[0].cause)

    def test_capability_gate_precedes_root_resolution(self):
        with patch("DATABASE.connection.os.supports_dir_fd",set()):
            with self.assertRaises(DatabaseConfigurationError) as caught: prepare_database_storage(Path("/definitely/missing"))
        self.assertEqual("UNSUPPORTED_SAFE_OPEN",caught.exception.reason_code)

    def test_each_required_capability_fails_closed_independently(self):
        nonzero=("O_CLOEXEC","O_NOFOLLOW","O_DIRECTORY","O_NONBLOCK","O_CREAT","O_EXCL")
        for name in nonzero:
            with self.subTest(flag=name),patch(f"DATABASE.connection.os.{name}",0):
                with self.assertRaises(DatabaseConfigurationError) as caught: prepare_database_storage(Path("/missing"))
                self.assertEqual("UNSUPPORTED_SAFE_OPEN",caught.exception.reason_code)
        for target in ("open","close","fstat","stat","lstat","fchmod","geteuid","unlink"):
            with self.subTest(callable=target),patch(f"DATABASE.connection.os.{target}",None):
                with self.assertRaises(DatabaseConfigurationError): prepare_database_storage(Path("/missing"))

    def test_exact_open_flags_and_descriptor_relative_relationships(self):
        temp,root=self.root(); real_open=os.open; calls=[]
        def observed(path,flags,mode=0o777,*,dir_fd=None):
            fd=real_open(path,flags,mode,dir_fd=dir_fd); calls.append((os.fspath(path),flags,mode,dir_fd,fd)); return fd
        try:
            with patch("DATABASE.connection.os.open",side_effect=observed) as mocked:
                supported=set(os.supports_dir_fd); supported.discard(real_open); supported.add(mocked)
                with patch("DATABASE.connection.os.supports_dir_fd",supported): prepare_database_storage(root)
            directory=os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_DIRECTORY
            self.assertEqual(directory,calls[0][1]); root_fd=calls[0][4]
            self.assertIn(("DATA",directory,0o777,root_fd),[(p,f,m,d) for p,f,m,d,_ in calls])
            create=os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK
            self.assertTrue(any(p==".continuum-db.lock" and f==create and m==0o600 and d is not None for p,f,m,d,_ in calls))
            calls.clear()
            connection=SQLiteConnection(root,"DATA/continuum.db")
            with patch("DATABASE.connection.os.open",side_effect=observed) as mocked:
                supported=set(os.supports_dir_fd); supported.discard(real_open); supported.add(mocked)
                with patch("DATABASE.connection.os.supports_dir_fd",supported): connection.open(); connection.close()
            self.assertTrue(any(p==".continuum-db.lock" and not f&os.O_CREAT and d is not None for p,f,_,d,_ in calls))
            self.assertTrue(any(p=="continuum.db" and f&os.O_EXCL and f&os.O_NONBLOCK and d is not None for p,f,_,d,_ in calls))
        finally: temp.cleanup()
        for target in ("time.monotonic","time.sleep","fcntl.flock"):
            with self.subTest(callable=target),patch(f"DATABASE.connection.{target}",None):
                with self.assertRaises(DatabaseConfigurationError): prepare_database_storage(Path("/missing"))

    def test_logging_uses_closed_fields_without_paths_or_causes(self):
        class Capture(logging.Handler):
            def __init__(self): super().__init__(); self.records=[]
            def emit(self,record): self.records.append(record)
        root_logger=logging.getLogger(); root_state=(tuple(root_logger.handlers),root_logger.level,root_logger.propagate)
        temp,root=self.root(); logger=logging.getLogger("stage3.test.capture"); logger.handlers=[]; logger.propagate=False; logger.setLevel(logging.DEBUG); capture=Capture(); logger.addHandler(capture)
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db",logger=logger); connection.open(); connection.close()
            self.assertEqual(["database.open_begin","database.open_success","database.close"],[r.event for r in capture.records])
            for record in capture.records:
                self.assertIn(record.operation,("open","close")); self.assertNotIn(str(root),record.getMessage())
            self.assertEqual(root_state,(tuple(root_logger.handlers),root_logger.level,root_logger.propagate))
        finally: temp.cleanup()

    def test_no_public_raw_database_api(self):
        public={name for name in dir(SQLiteConnection) if not name.startswith("_")}
        self.assertTrue({"open","close","health_check","transaction","is_open","database_path"}<=public)
        self.assertTrue({"execute","cursor","commit","rollback","connection"}.isdisjoint(public))

    def test_extended_sqlite_code_families_map_without_message_matching(self):
        temp,root=self.root()
        try:
            connection=SQLiteConnection(root,"DATA/continuum.db")
            cases=((sqlite3.SQLITE_BUSY | (5<<8),DatabaseBusyError,"open"),(sqlite3.SQLITE_LOCKED | (3<<8),DatabaseBusyError,"open"),
                   (sqlite3.SQLITE_CORRUPT | (2<<8),DatabaseConnectionError,"DATABASE_CORRUPT"),(sqlite3.SQLITE_NOTADB,DatabaseConnectionError,"DATABASE_CORRUPT"))
            for code,error_type,value in cases:
                error=sqlite3.OperationalError("localized arbitrary text"); error.sqlite_errorcode=code
                mapped=connection._map_sqlite(error,"open","OPEN_FAILED"); self.assertIsInstance(mapped,error_type)
                self.assertEqual(value,getattr(mapped,"operation",getattr(mapped,"reason_code",None)))
        finally: temp.cleanup()

    def test_post_connect_literal_inode_replacement_is_rejected(self):
        temp,root=self.root()
        try:
            prepare_database_storage(root); seed=SQLiteConnection(root,"DATA/continuum.db"); seed.open(); seed.close()
            real_stat=os.stat; seen={"db":0}
            def changed(path,*args,**kwargs):
                result=real_stat(path,*args,**kwargs)
                if os.fspath(path)=="continuum.db":
                    seen["db"]+=1
                    if seen["db"]==3:
                        values=list(result); values[1]+=1; return os.stat_result(values)
                return result
            connection=SQLiteConnection(root,"DATA/continuum.db")
            with patch("DATABASE.connection.os.stat",side_effect=changed) as mocked:
                supported=set(os.supports_dir_fd); supported.discard(real_stat); supported.add(mocked)
                with patch("DATABASE.connection.os.supports_dir_fd",supported),patch("DATABASE.connection.os.supports_follow_symlinks",{mocked}):
                    with self.assertRaises(DatabaseConnectionError) as caught: connection.open()
            self.assertEqual("PATH_RACE_DETECTED",caught.exception.reason_code); self.assertFalse(connection.is_open)
        finally: temp.cleanup()

    def test_auxiliary_is_closed_before_first_configuration_pragma(self):
        temp,root=self.root(); real_connect=sqlite3.connect; real_open=os.open; real_close=os.close; state={"aux":None,"closed":False}
        class Backend:
            def __init__(self,delegate): self.delegate=delegate
            def execute(self,sql,parameters=()):
                if sql!="PRAGMA database_list": self_outer.assertTrue(state["closed"],sql)
                return self.delegate.execute(sql,parameters)
            def close(self): return self.delegate.close()
        self_outer=self
        def opened(path,flags,mode=0o777,*,dir_fd=None):
            fd=real_open(path,flags,mode,dir_fd=dir_fd)
            if os.fspath(path)=="continuum.db": state["aux"]=fd
            return fd
        def closed(fd):
            if fd==state["aux"]: state["closed"]=True
            return real_close(fd)
        try:
            prepare_database_storage(root)
            with patch("DATABASE.connection.sqlite3.connect",side_effect=lambda *a,**k:Backend(real_connect(*a,**k))),patch(
                "DATABASE.connection.os.open",side_effect=opened
            ) as mocked_open,patch("DATABASE.connection.os.close",side_effect=closed):
                supported=set(os.supports_dir_fd); supported.discard(real_open); supported.add(mocked_open)
                with patch("DATABASE.connection.os.supports_dir_fd",supported):
                    connection=SQLiteConnection(root,"DATA/continuum.db"); connection.open(); connection.close()
            self.assertTrue(state["closed"])
        finally: temp.cleanup()

    def test_pragma_execution_and_readback_failures_are_exact_and_owned_db_cleanup_is_retryable(self):
        class Backend:
            def __init__(self,delegate,fail_sql,fail_close=False): self.delegate=delegate; self.fail_sql=fail_sql; self.fail_close=fail_close
            def execute(self,sql,parameters=()):
                if sql==self.fail_sql: raise sqlite3.OperationalError("secret pragma backend")
                return self.delegate.execute(sql,parameters)
            def close(self):
                if self.fail_close: self.fail_close=False; raise sqlite3.OperationalError("secret close")
                return self.delegate.close()
        apply_sql=("PRAGMA foreign_keys = ON","PRAGMA busy_timeout = 5000","PRAGMA journal_mode = DELETE","PRAGMA synchronous = FULL","PRAGMA trusted_schema = OFF")
        read_sql=("PRAGMA foreign_keys","PRAGMA busy_timeout","PRAGMA journal_mode","PRAGMA synchronous","PRAGMA trusted_schema")
        for fail_sql,fail_close in tuple((sql,False) for sql in apply_sql+read_sql)+(("PRAGMA trusted_schema",True),):
            with self.subTest(fail_sql=fail_sql,fail_close=fail_close):
                temp,root=self.root(); real_connect=sqlite3.connect
                try:
                    prepare_database_storage(root); holder={}
                    def connect(*args,**kwargs):
                        holder["backend"]=Backend(real_connect(*args,**kwargs),fail_sql,fail_close); return holder["backend"]
                    connection=SQLiteConnection(root,"DATA/continuum.db")
                    with patch("DATABASE.connection.sqlite3.connect",side_effect=connect),self.assertRaises(DatabaseConnectionError) as caught:
                        connection._open_for_initialization()
                    self.assertEqual("PRAGMA_REJECTED",caught.exception.reason_code)
                    if fail_close:
                        self.assertEqual(["sqlite_close"],[item.operation for item in caught.exception.cleanup_errors]); self.assertTrue(connection.is_open); self.assertTrue((root/"DATA/continuum.db").exists())
                        self.assertTrue(connection._created_database); self.assertTrue(connection._initializing); self.assertIn("continuum.db",connection._owned_artifacts); self.assertIsNotNone(connection._database_identity); self.assertIsNotNone(connection._tx_lock_fd)
                        connection.close()
                    self.assertFalse(connection.is_open); self.assertFalse(connection._created_database); self.assertEqual({},connection._owned_artifacts); self.assertFalse((root/"DATA/continuum.db").exists()); self.assertTrue((root/"DATA/.continuum-db.lock").exists())
                finally: temp.cleanup()

    def test_pragma_malformed_readback_is_rejected_and_attempt_owned_file_removed(self):
        class Cursor:
            def fetchone(self): return None
        class Backend:
            def __init__(self,delegate): self.delegate=delegate
            def execute(self,sql,parameters=()):
                if sql=="PRAGMA foreign_keys": return Cursor()
                return self.delegate.execute(sql,parameters)
            def close(self): return self.delegate.close()
        temp,root=self.root(); real_connect=sqlite3.connect
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db")
            with patch("DATABASE.connection.sqlite3.connect",side_effect=lambda *a,**k:Backend(real_connect(*a,**k))),self.assertRaises(DatabaseConnectionError) as caught:
                connection._open_for_initialization()
            self.assertEqual("PRAGMA_REJECTED",caught.exception.reason_code); self.assertFalse(connection.is_open); self.assertFalse((root/"DATA/continuum.db").exists())
        finally: temp.cleanup()

    def test_begin_busy_and_generic_failure_mapping(self):
        class Backend:
            def __init__(self,error): self.error=error
            def execute(self,sql): raise self.error
        temp,root=self.root()
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db"); connection.open(); original=connection._backend
            for code,expected in ((sqlite3.SQLITE_BUSY,DatabaseBusyError),(sqlite3.SQLITE_IOERR,TransactionError)):
                error=sqlite3.OperationalError("secret"); error.sqlite_errorcode=code; connection._backend=Backend(error)
                with self.subTest(code=code),self.assertRaises(expected): connection.transaction().__enter__()
                self.assertFalse(connection._tx); self.assertIsNone(connection._tx_lock_fd)
            connection._backend=original; connection.close()
        finally: temp.cleanup()

    def test_rollback_uncertain_poison_allows_only_close_and_preserves_identity(self):
        class Backend:
            def __init__(self): self.rollback_calls=0; self.close_calls=0; self.fail_rollback=True; self.fail_close=True
            def execute(self,sql):
                if sql=="ROLLBACK":
                    self.rollback_calls+=1
                    if self.fail_rollback: raise sqlite3.OperationalError("backend secret")
                raise AssertionError(sql)
            def close(self):
                self.close_calls+=1
                if self.fail_close: raise sqlite3.OperationalError("close secret")
        temp,root=self.root()
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db"); backend=Backend()
            connection._backend=backend; connection._tx=True; connection._tx_lock_fd=connection._acquire_lock("begin"); connection._flock_held=True
            caller=ValueError("caller secret"); rollback=sqlite3.OperationalError("first rollback secret")
            original=TransactionError("ROLLBACK_FAILED",caller,rollback); connection._poison=original
            for method in (connection.open,connection.health_check,connection.transaction):
                with self.subTest(method=method.__name__),self.assertRaises(TransactionError) as caught: method()
                self.assertEqual("ROLLBACK_UNCERTAIN",caught.exception.reason_code); self.assertIs(original,caught.exception.cause)
            with self.assertRaises(TransactionError) as first: connection.close()
            self.assertEqual("ROLLBACK_FAILED",first.exception.reason_code); self.assertIs(caller,first.exception.cause); self.assertIs(rollback,first.exception.rollback_error)
            self.assertEqual(["sqlite_close"],[item.operation for item in first.exception.cleanup_errors]); self.assertTrue(connection.is_open)
            backend.fail_close=False
            connection.close()
            self.assertEqual((2,2),(backend.rollback_calls,backend.close_calls)); self.assertFalse(connection.is_open)
            self.assertEqual({},connection._cleanup_history)
            self.assertEqual("sqlite_close",first.exception.cleanup_errors[0].operation)
            connection.open(); self.assertTrue(connection.is_open)
            connection.close(); self.assertEqual((2,2),(backend.rollback_calls,backend.close_calls))
        finally: temp.cleanup()

    def test_poisoned_close_rollback_retry_success_is_not_repeated(self):
        class Backend:
            def __init__(self): self.calls=[]
            def execute(self,sql): self.calls.append(sql); return None
            def close(self): self.calls.append("CLOSE")
        temp,root=self.root()
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db"); backend=Backend()
            connection._backend=backend; connection._tx=True; connection._tx_lock_fd=connection._acquire_lock("begin"); connection._flock_held=True
            connection._poison=TransactionError("ROLLBACK_FAILED",ValueError(),RuntimeError())
            connection.close(); connection.close()
            self.assertEqual(["ROLLBACK","CLOSE"],backend.calls); self.assertFalse(connection.is_open)
        finally: temp.cleanup()

    def test_cross_thread_rejected_and_independent_wrapper_allowed(self):
        temp,root=self.root()
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db"); results=[]
            thread=threading.Thread(target=lambda: results.append(self._capture_reason(connection.open)))
            thread.start(); thread.join(2); self.assertFalse(thread.is_alive()); self.assertEqual(["THREAD_VIOLATION"],results)
            connection.open(); connection.close()
        finally: temp.cleanup()

    @unittest.skipUnless(hasattr(os,"fork"),"POSIX fork required by contract")
    def test_actual_post_fork_wrapper_rejects_process_before_backend_access(self):
        temp,root=self.root(); read_fd=write_fd=None
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db"); read_fd,write_fd=os.pipe(); pid=os.fork()
            if pid==0:
                os.close(read_fd)
                try: connection.open(); reason="NO_ERROR"
                except DatabaseConnectionError as error: reason=error.reason_code
                os.write(write_fd,reason.encode("ascii")); os.close(write_fd); os._exit(0)
            os.close(write_fd); write_fd=None; reason=os.read(read_fd,64).decode("ascii"); os.close(read_fd); read_fd=None
            waited,status=os.waitpid(pid,0); self.assertEqual(pid,waited); self.assertEqual(0,status); self.assertEqual("PROCESS_VIOLATION",reason); self.assertFalse(connection.is_open)
        finally:
            for fd in (read_fd,write_fd):
                if fd is not None:
                    try: os.close(fd)
                    except OSError: pass
            temp.cleanup()

    @staticmethod
    def _capture_reason(call):
        try: call()
        except DatabaseConnectionError as error: return error.reason_code
        return "NO_ERROR"

    def test_real_subprocess_flock_serializes_then_inode_survives(self):
        temp,root=self.root()
        try:
            receipt=prepare_database_storage(root); inode=(root/"DATA/.continuum-db.lock").stat().st_ino
            holder_code=("import fcntl,os,sys,time; p=sys.argv[1]; f=os.open(p,os.O_RDWR); "
                         "fcntl.flock(f,fcntl.LOCK_EX); print('ready',flush=True); time.sleep(.35); os._exit(0)")
            holder=subprocess.Popen([sys.executable,"-c",holder_code,str(root/"DATA/.continuum-db.lock")],stdout=subprocess.PIPE,text=True)
            self.assertEqual("ready",holder.stdout.readline().strip())
            connection=SQLiteConnection(root,"DATA/continuum.db"); connection.open(); connection.close(); holder.wait(timeout=2)
            holder.stdout.close()
            self.assertEqual(0,holder.returncode); self.assertEqual(inode,(root/"DATA/.continuum-db.lock").stat().st_ino)
            other=SQLiteConnection(root,"DATA/continuum.db"); other.open(); other.close(); self.assertEqual(inode,(root/"DATA/.continuum-db.lock").stat().st_ino)
        finally: temp.cleanup()

    def test_preliminary_absent_then_cooperative_under_lock_present_is_accepted(self):
        temp,root=self.root(); lock_fd=None; thread=None
        try:
            prepare_database_storage(root); lock_path=root/"DATA/.continuum-db.lock"
            lock_fd=os.open(lock_path,os.O_RDWR); fcntl.flock(lock_fd,fcntl.LOCK_EX)
            preliminary_seen=threading.Event(); created=threading.Event(); failures=[]
            def predecessor():
                try:
                    self.assertTrue(preliminary_seen.wait(2))
                    fd=os.open(root/"DATA/continuum.db",os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
                    os.fchmod(fd,0o600); os.close(fd); fcntl.flock(lock_fd,fcntl.LOCK_UN); os.close(lock_fd); created.set()
                except BaseException as error: failures.append(error); created.set()
            thread=threading.Thread(target=predecessor); thread.start(); real_stat=os.stat; first={"done":False}
            def barrier_stat(path,*args,**kwargs):
                try: return real_stat(path,*args,**kwargs)
                except FileNotFoundError:
                    if os.fspath(path)=="continuum.db" and not first["done"]:
                        first["done"]=True; preliminary_seen.set(); self.assertTrue(created.wait(2))
                    raise
            connection=SQLiteConnection(root,"DATA/continuum.db")
            with patch("DATABASE.connection.os.stat",side_effect=barrier_stat) as mocked:
                supported=set(os.supports_dir_fd); supported.discard(real_stat); supported.add(mocked)
                with patch("DATABASE.connection.os.supports_dir_fd",supported),patch("DATABASE.connection.os.supports_follow_symlinks",{mocked}): connection.open()
            thread.join(2); self.assertFalse(thread.is_alive()); self.assertEqual([],failures); self.assertTrue(connection.health_check()); connection.close(); lock_fd=None
        finally:
            if thread is not None: thread.join(2)
            if lock_fd is not None:
                try: os.close(lock_fd)
                except OSError: pass
            temp.cleanup()

    def test_preliminary_opened_inode_change_before_authoritative_reread_is_rejected(self):
        temp,root=self.root()
        try:
            prepare_database_storage(root); db=root/"DATA/continuum.db"; db.write_bytes(b""); os.chmod(db,0o600)
            connection=SQLiteConnection(root,"DATA/continuum.db"); acquire=connection._acquire_lock
            def replace(operation,*,data_fd=None):
                db.rename(root/"DATA/replaced.db"); db.write_bytes(b""); os.chmod(db,0o600)
                return acquire(operation,data_fd=data_fd)
            with patch.object(connection,"_acquire_lock",side_effect=replace),self.assertRaises(DatabaseConnectionError) as caught: connection.open()
            self.assertEqual("PATH_RACE_DETECTED",caught.exception.reason_code); self.assertEqual(b"",db.read_bytes())
        finally: temp.cleanup()

    def test_subprocess_holder_causes_real_five_second_busy_then_crash_release(self):
        temp,root=self.root(); holder=None
        try:
            prepare_database_storage(root); lock=root/"DATA/.continuum-db.lock"; inode=lock.stat().st_ino
            code=("import fcntl,os,sys,time; f=os.open(sys.argv[1],os.O_RDWR); fcntl.flock(f,fcntl.LOCK_EX); "
                  "print('ready',flush=True); time.sleep(30)")
            holder=subprocess.Popen([sys.executable,"-c",code,str(lock)],stdout=subprocess.PIPE,text=True)
            self.assertEqual("ready",holder.stdout.readline().strip()); connection=SQLiteConnection(root,"DATA/continuum.db")
            started=time.monotonic()
            with self.assertRaises(DatabaseBusyError) as caught: connection.open()
            elapsed=time.monotonic()-started; self.assertEqual("open",caught.exception.operation); self.assertGreaterEqual(elapsed,4.8); self.assertLess(elapsed,6.5)
            holder.kill(); holder.wait(timeout=2); holder.stdout.close(); holder=None
            connection.open(); connection.close(); self.assertEqual(inode,lock.stat().st_ino)
        finally:
            if holder is not None:
                holder.kill(); holder.wait(timeout=2)
                if holder.stdout: holder.stdout.close()
            temp.cleanup()

    def test_flock_errno_mapping_and_bounded_timeout(self):
        temp,root=self.root()
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db")
            for number,reason in ((errno.EIO,"LOCK_FAILED"),):
                with self.subTest(number=number),patch("DATABASE.connection.fcntl.flock",side_effect=OSError(number,"secret")):
                    with self.assertRaises(DatabaseConnectionError) as caught: connection.open()
                self.assertEqual(reason,caught.exception.reason_code)
            calls=[]
            def busy(*args): calls.append(args); raise OSError(errno.EAGAIN,"secret")
            with patch("DATABASE.connection.fcntl.flock",side_effect=busy),patch("DATABASE.connection.time.monotonic",side_effect=(0.0,5.0)):
                with self.assertRaises(DatabaseBusyError) as caught: connection.open()
            self.assertEqual("open",caught.exception.operation); self.assertGreaterEqual(len(calls),1)
            for number,expected_sleeps in ((errno.EINTR,[]),(errno.EAGAIN,[.010]),(errno.EACCES,[.010])):
                sleeps=[]
                with self.subTest(retry=number),patch("DATABASE.connection.fcntl.flock",side_effect=(OSError(number,"secret"),None)),patch(
                    "DATABASE.connection.time.monotonic",side_effect=(0.0,0.0)
                ),patch("DATABASE.connection.time.sleep",side_effect=sleeps.append):
                    fd=connection._acquire_lock("open")
                os.close(fd); self.assertEqual(expected_sleeps,sleeps)
        finally: temp.cleanup()

    def test_commit_failure_rolls_back_releases_lock_and_preserves_primary(self):
        class Backend:
            def __init__(self,delegate,fail_rollback=False): self.delegate=delegate; self.fail_rollback=fail_rollback; self.calls=[]
            def execute(self,sql,parameters=()):
                self.calls.append(sql)
                if sql=="COMMIT": raise sqlite3.OperationalError("commit secret")
                if sql=="ROLLBACK" and self.fail_rollback: raise sqlite3.OperationalError("rollback secret")
                return self.delegate.execute(sql,parameters)
            def close(self): return self.delegate.close()
        for fail_rollback in (False,True):
            with self.subTest(fail_rollback=fail_rollback):
                temp,root=self.root()
                try:
                    prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db"); connection.open(); backend=Backend(connection._backend,fail_rollback); connection._backend=backend
                    with self.assertRaises(TransactionError) as caught:
                        with connection.transaction(): connection._execute("CREATE TABLE commit_failure(value INTEGER)")
                    self.assertEqual("COMMIT_FAILED",caught.exception.reason_code)
                    if fail_rollback:
                        self.assertIsNotNone(caught.exception.rollback_error); self.assertTrue(connection._tx); self.assertTrue(connection._flock_held)
                        backend.fail_rollback=False; connection.close()
                    else:
                        self.assertIsNone(caught.exception.rollback_error); self.assertFalse(connection._tx); self.assertIsNone(connection._tx_lock_fd); connection.close()
                finally: temp.cleanup()

    def test_auxiliary_close_failure_retains_resources_then_retry_cleans_owned_db(self):
        temp,root=self.root(); real_open=os.open; real_close=os.close; target={"fd":None,"failed":False}
        def opened(path,flags,mode=0o777,*,dir_fd=None):
            fd=real_open(path,flags,mode,dir_fd=dir_fd)
            if os.fspath(path)=="continuum.db": target["fd"]=fd
            return fd
        def closed(fd):
            if fd==target["fd"] and not target["failed"]:
                target["failed"]=True; raise OSError(errno.EIO,"secret")
            return real_close(fd)
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db")
            with patch("DATABASE.connection.os.open",side_effect=opened) as mocked_open,patch("DATABASE.connection.os.close",side_effect=closed) as mocked_close:
                supported=set(os.supports_dir_fd); supported.discard(real_open); supported.add(mocked_open)
                with patch("DATABASE.connection.os.supports_dir_fd",supported):
                    with self.assertRaises(DatabaseConnectionError) as caught: connection._open_for_initialization()
            self.assertEqual("CLOSE_FAILED",caught.exception.reason_code); self.assertTrue(connection.is_open); self.assertTrue((root/"DATA/continuum.db").exists())
            connection.close(); self.assertFalse(connection.is_open); self.assertFalse((root/"DATA/continuum.db").exists())
        finally: temp.cleanup()

    def test_unlock_and_lock_fd_close_failures_have_exact_distinct_phases(self):
        for phase in ("unlock","close"):
            with self.subTest(phase=phase):
                temp,root=self.root()
                try:
                    prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db"); fd=connection._acquire_lock("begin"); connection._tx_lock_fd=fd; connection._flock_held=True
                    if phase=="unlock":
                        context=patch("DATABASE.connection.fcntl.flock",side_effect=OSError(errno.EIO,"secret"))
                    else:
                        real_close=os.close
                        context=patch("DATABASE.connection.os.close",side_effect=lambda candidate: (_ for _ in ()).throw(OSError(errno.EIO,"secret")) if candidate==fd else real_close(candidate))
                    with context,self.assertRaises(TransactionError) as caught: connection._release_transaction_lock()
                    expected="flock_unlock" if phase=="unlock" else "lock_close"
                    self.assertEqual([expected],[item.operation for item in caught.exception.cleanup_errors])
                    if phase=="unlock": self.assertIsNone(connection._tx_lock_fd)
                    else:
                        self.assertEqual(fd,connection._tx_lock_fd); os.close(fd); connection._tx_lock_fd=None; connection._flock_held=False
                finally: temp.cleanup()

    def test_transaction_unlock_failure_enters_cleanup_only_even_when_fd_close_succeeds(self):
        temp,root=self.root(); unlock_calls=[]
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db"); connection.open(); real_flock=fcntl.flock
            def fail_unlock(fd,operation):
                if operation==fcntl.LOCK_UN: unlock_calls.append(fd); raise OSError(errno.EIO,"secret")
                return real_flock(fd,operation)
            with patch("DATABASE.connection.fcntl.flock",side_effect=fail_unlock),self.assertRaises(TransactionError) as caught:
                with connection.transaction(): connection._execute("CREATE TABLE unlock_committed(value INTEGER)")
            self.assertEqual("LOCK_RELEASE_FAILED",caught.exception.reason_code); self.assertTrue(connection.is_open); self.assertTrue(connection._close_failed); self.assertTrue(connection._lock_cleanup_pending); self.assertIsNone(connection._tx_lock_fd)
            for operation in (connection.open,connection.health_check,connection.transaction):
                with self.subTest(operation=operation.__name__),self.assertRaises(DatabaseConnectionError) as gated: operation()
                self.assertEqual("CLOSE_FAILED_STATE",gated.exception.reason_code)
            connection.close(); self.assertFalse(connection.is_open); self.assertFalse(connection._close_failed); self.assertEqual(1,len(unlock_calls))
        finally: temp.cleanup()

    def test_transaction_lock_fd_close_failure_retries_close_without_repeating_unlock(self):
        temp,root=self.root(); unlock_calls=[]; failed={"done":False}; lock_fd={"value":None}
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db"); connection.open(); real_flock=fcntl.flock; real_close=os.close
            def observed_flock(fd,operation):
                if operation==fcntl.LOCK_UN: unlock_calls.append(fd)
                return real_flock(fd,operation)
            def fail_close(fd):
                if fd==lock_fd["value"] and not failed["done"]: failed["done"]=True; raise OSError(errno.EIO,"secret")
                return real_close(fd)
            context=connection.transaction(); context.__enter__(); lock_fd["value"]=connection._tx_lock_fd; connection._execute("CREATE TABLE close_committed(value INTEGER)")
            with patch("DATABASE.connection.fcntl.flock",side_effect=observed_flock),patch("DATABASE.connection.os.close",side_effect=fail_close),self.assertRaises(TransactionError): context.__exit__(None,None,None)
            self.assertTrue(connection._close_failed); self.assertEqual(lock_fd["value"],connection._tx_lock_fd)
            with self.assertRaises(DatabaseConnectionError) as gated: connection.health_check()
            self.assertEqual("CLOSE_FAILED_STATE",gated.exception.reason_code)
            connection.close(); self.assertFalse(connection.is_open); self.assertEqual(1,len(unlock_calls))
        finally: temp.cleanup()

    def test_cleanup_history_is_scoped_to_one_open_lifecycle_and_old_snapshot_is_immutable(self):
        temp,root=self.root(); real_flock=fcntl.flock
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db")
            snapshots=[]
            for index in (1,2):
                connection.open(); cause=OSError(errno.EIO,f"privileged cause {index}")
                def fail_unlock(fd,operation,current=cause):
                    if operation==fcntl.LOCK_UN: raise current
                    return real_flock(fd,operation)
                with patch("DATABASE.connection.fcntl.flock",side_effect=fail_unlock),self.assertRaises(TransactionError) as caught:
                    with connection.transaction(): pass
                snapshot=caught.exception.cleanup_errors; self.assertEqual(1,len(snapshot)); self.assertEqual("flock_unlock",snapshot[0].operation); self.assertIs(cause,snapshot[0].cause)
                snapshots.append(snapshot); connection.close(); self.assertEqual({},connection._cleanup_history)
            self.assertIsNot(snapshots[0][0].cause,snapshots[1][0].cause); self.assertIn("1",str(snapshots[0][0].cause)); self.assertEqual("flock_unlock",snapshots[0][0].operation)
        finally: temp.cleanup()

    def test_owned_inode_eligibility_failure_is_manual_and_never_unlinked(self):
        temp,root=self.root()
        try:
            prepare_database_storage(root); connection=SQLiteConnection(root,"DATA/continuum.db"); connection._open_for_initialization()
            connection._backend.close(); connection._backend=None
            database=root/"DATA/continuum.db"; original=root/"DATA/original-retained.db"; database.rename(original); database.write_bytes(b"replacement"); os.chmod(database,0o600)
            connection._terminal_initialization_cleanup()
            self.assertTrue(connection._artifact_cleanup_manual); self.assertEqual(["database_unlink"],[item.operation for item in connection._history_tuple()]); self.assertEqual("PARTIAL_ARTIFACT_RETAINED",connection._history_tuple()[0].reason_code)
            self.assertEqual(b"replacement",database.read_bytes()); self.assertTrue(original.exists()); self.assertIsNone(connection._tx_lock_fd)
            evidence=connection._history_tuple(); connection.close()
            self.assertTrue(connection._artifact_cleanup_manual); self.assertEqual(evidence,connection._history_tuple())
            for operation in (connection.open,connection.health_check,connection.transaction):
                with self.subTest(operation=operation.__name__),self.assertRaises(DatabaseConnectionError) as caught: operation()
                self.assertEqual("PARTIAL_ARTIFACT_RETAINED",caught.exception.reason_code)
            self.assertEqual(b"replacement",database.read_bytes()); self.assertTrue(original.exists())
        finally: temp.cleanup()

    def test_preparation_late_close_failure_returns_no_receipt_and_rolls_back(self):
        for failed_kind in ("lock","data","root"):
            with self.subTest(failed_kind=failed_kind):
                temp,root=self.root(); real_open=os.open; real_close=os.close; fds={}; failed={"done":False}
                def opened(path,flags,mode=0o777,*,dir_fd=None):
                    fd=real_open(path,flags,mode,dir_fd=dir_fd); name=os.fspath(path)
                    if name==os.fspath(root): fds["root"]=fd
                    elif name=="DATA": fds["data"]=fd
                    elif name==".continuum-db.lock": fds["lock"]=fd
                    return fd
                def closed(fd):
                    if fd==fds.get(failed_kind) and not failed["done"]:
                        failed["done"]=True; raise OSError(errno.EIO,"secret")
                    return real_close(fd)
                try:
                    with patch("DATABASE.connection.os.open",side_effect=opened) as mocked_open,patch("DATABASE.connection.os.close",side_effect=closed):
                        supported=set(os.supports_dir_fd); supported.discard(real_open); supported.add(mocked_open)
                        with patch("DATABASE.connection.os.supports_dir_fd",supported),self.assertRaises(DatabasePreparationError) as caught:
                            prepare_database_storage(root)
                    self.assertEqual("PREPARATION_FAILED",caught.exception.reason_code)
                    self.assertEqual(0o775,stat.S_IMODE((root/"DATA").stat().st_mode)); self.assertFalse((root/"DATA/.continuum-db.lock").exists())
                finally:
                    for fd in set(fds.values()):
                        try: real_close(fd)
                        except OSError: pass
                    temp.cleanup()

    def test_rollback_proof_is_all_or_none_and_second_mutating_rollback_rejected(self):
        temp,root=self.root()
        try:
            receipt=prepare_database_storage(root); lock=root/"DATA/.continuum-db.lock"; lock.write_bytes(b"tampered")
            before=(stat.S_IMODE((root/"DATA").stat().st_mode),lock.read_bytes())
            with self.assertRaises(DatabasePreparationError): rollback_database_storage(root,receipt)
            self.assertEqual(before,(stat.S_IMODE((root/"DATA").stat().st_mode),lock.read_bytes()))
            lock.write_bytes(b""); os.chmod(lock,0o600); rollback_database_storage(root,receipt)
            with self.assertRaises(DatabasePreparationError) as caught: rollback_database_storage(root,receipt)
            self.assertEqual("RECEIPT_MISMATCH",caught.exception.reason_code)
        finally: temp.cleanup()
if __name__=="__main__": unittest.main()
