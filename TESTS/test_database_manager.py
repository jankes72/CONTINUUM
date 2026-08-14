"""Isolated DatabaseManager tests."""
from __future__ import annotations
import dataclasses, errno, logging, os,sqlite3,tempfile,unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
from CORE.configuration_loader import DatabaseConfig
from DATABASE.connection import (DatabaseBusyError, DatabaseConfigurationError,
    DatabaseConnectionError, DatabaseInitializationError, prepare_database_storage)
from DATABASE.database_manager import (DatabaseManager,DatabaseNotInitializedError,MigrationError,
    RecordAlreadyExistsError,SchemaCompatibilityError)
from DATABASE.models.foundation_record import FoundationRecord

CONFIG=DatabaseConfig(True,"sqlite3","DATA/continuum.db","Enabled.")
class ManagerTests(unittest.TestCase):
    def fixture(self):
        temp=tempfile.TemporaryDirectory(); root=Path(temp.name); (root/"DATA").mkdir(); os.chmod(root/"DATA",0o775); prepare_database_storage(root); return temp,root
    def test_initialize_schema_insert_read_close(self):
        temp,root=self.fixture()
        try:
            manager=DatabaseManager(root,CONFIG,clock=lambda:datetime(2026,1,2,3,4,5,6,tzinfo=timezone.utc))
            with self.assertRaises(DatabaseNotInitializedError): manager.schema_version()
            manager.initialize(); manager.initialize(); self.assertTrue(manager.is_initialized); self.assertEqual(1,manager.schema_version())
            record=FoundationRecord("key",b"\x00bytes"); manager.insert_record(record); self.assertEqual(record,manager.get_record("key")); self.assertIsNone(manager.get_record("none"))
            with self.assertRaises(RecordAlreadyExistsError) as caught: manager.insert_record(record)
            self.assertFalse(hasattr(caught.exception,"key")); manager.close(); manager.close(); self.assertFalse(manager.is_open)
        finally: temp.cleanup()
    def test_invalid_configuration_and_clock(self):
        temp,root=self.fixture()
        try:
            for config in (DatabaseConfig(False,"sqlite3","DATA/continuum.db","x"),DatabaseConfig(True,"other","DATA/continuum.db","x")):
                with self.assertRaises(DatabaseConfigurationError): DatabaseManager(root,config)
            manager=DatabaseManager(root,CONFIG,clock=lambda:datetime.now())
            with self.assertRaises(Exception): manager.initialize()
            self.assertFalse(manager.is_initialized)
        finally: temp.cleanup()

    def test_constructor_exact_types_and_no_storage_side_effect(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); (root/"DATA").mkdir(mode=0o775)
            for args in ((str(root),CONFIG),(root,object())):
                with self.subTest(args=tuple(type(x).__name__ for x in args)),self.assertRaises(TypeError): DatabaseManager(*args)
            with self.assertRaises(TypeError): DatabaseManager(root,CONFIG,logger=object())
            with self.assertRaises(TypeError): DatabaseManager(root,CONFIG,clock=1)
            self.assertEqual([],list((root/"DATA").iterdir()))

    def test_clock_called_exactly_once_and_exact_metadata(self):
        temp,root=self.fixture(); calls=[]
        try:
            instant=datetime(2026,2,3,4,5,6,7,tzinfo=timezone.utc)
            manager=DatabaseManager(root,CONFIG,clock=lambda:(calls.append(1) or instant)); manager.initialize(); manager.close()
            db=sqlite3.connect(root/"DATA/continuum.db")
            row=db.execute("SELECT version,name,checksum,applied_at FROM continuum_schema_migrations").fetchone(); db.close()
            self.assertEqual([1],calls); self.assertEqual((1,"foundation_records"),row[:2]); self.assertEqual("2026-02-03T04:05:06.000007Z",row[3]); self.assertRegex(row[2],r"^[0-9a-f]{64}$")
        finally: temp.cleanup()

    def test_invalid_clock_matrix_rolls_back_and_removes_attempt_owned_database(self):
        for clock in (lambda:datetime.now(),lambda:datetime.now(timezone(timedelta(hours=1))),lambda:"bad",lambda:(_ for _ in ()).throw(RuntimeError("secret"))):
            with self.subTest(clock=repr(clock)):
                temp,root=self.fixture()
                try:
                    manager=DatabaseManager(root,CONFIG,clock=clock)
                    with self.assertRaises(DatabaseInitializationError) as caught: manager.initialize()
                    self.assertIsInstance(caught.exception.primary_error,MigrationError)
                    self.assertEqual("INVALID_CLOCK",caught.exception.primary_error.reason_code)
                    self.assertFalse(manager.is_open); self.assertFalse((root/"DATA/continuum.db").exists())
                finally: temp.cleanup()

    def test_existing_empty_database_is_clean_and_unmanaged_is_rejected_unchanged(self):
        for unmanaged in (False,True):
            with self.subTest(unmanaged=unmanaged):
                temp,root=self.fixture()
                try:
                    dbpath=root/"DATA/continuum.db"; db=sqlite3.connect(dbpath)
                    if unmanaged: db.execute("CREATE TABLE alien(value TEXT)"); db.commit()
                    db.close(); os.chmod(dbpath,0o600); before=dbpath.read_bytes()
                    manager=DatabaseManager(root,CONFIG)
                    if unmanaged:
                        with self.assertRaises(DatabaseInitializationError) as caught: manager.initialize()
                        self.assertEqual("UNMANAGED_DATABASE",caught.exception.primary_error.reason_code); self.assertEqual(before,dbpath.read_bytes())
                    else:
                        manager.initialize(); self.assertEqual(1,manager.schema_version()); manager.close()
                finally: temp.cleanup()

    def _managed_root(self):
        temp,root=self.fixture(); manager=DatabaseManager(root,CONFIG); manager.initialize(); manager.close(); return temp,root

    def test_metadata_failure_reason_matrix(self):
        cases=(
            ("DELETE FROM continuum_schema_migrations","UNKNOWN_MIGRATION"),
            ("UPDATE continuum_schema_migrations SET version=2","NEWER_SCHEMA"),
            ("UPDATE continuum_schema_migrations SET name='wrong'","MIGRATION_NAME_MISMATCH"),
            ("UPDATE continuum_schema_migrations SET checksum='A'||substr(checksum,2)","CHECKSUM_MISMATCH"),
            ("UPDATE continuum_schema_migrations SET applied_at='2026-02-31T00:00:00.000000Z'","INVALID_APPLIED_AT"),
            ("UPDATE continuum_schema_migrations SET applied_at=x'00'","METADATA_TYPE_MISMATCH"),
        )
        for sql,reason in cases:
            with self.subTest(reason=reason):
                temp,root=self._managed_root()
                try:
                    db=sqlite3.connect(root/"DATA/continuum.db"); db.execute(sql); db.commit(); db.close()
                    with self.assertRaises(DatabaseInitializationError) as caught: DatabaseManager(root,CONFIG).initialize()
                    self.assertEqual(reason,caught.exception.primary_error.reason_code)
                finally: temp.cleanup()

    def test_defensive_unknown_registry_version_branch(self):
        temp,root=self._managed_root()
        try:
            manager=DatabaseManager(root,CONFIG); manager._connection.open()
            with patch.object(manager,"_metadata_rows",return_value=[(0,"foundation_records","0"*64,"2026-01-01T00:00:00.000000Z")]):
                with self.assertRaises(SchemaCompatibilityError) as caught: manager._validate_schema()
            self.assertEqual("UNKNOWN_MIGRATION",caught.exception.reason_code); manager._connection.close()
        finally: temp.cleanup()

    def test_canonical_ddl_rejects_comments_extra_objects_and_reordered_constraints(self):
        variants=(
            "CREATE VIEW unexpected AS SELECT 1",
            "CREATE INDEX unexpected_index ON foundation_records(key)",
            "CREATE TRIGGER unexpected_trigger AFTER INSERT ON foundation_records BEGIN SELECT 1; END",
        )
        for sql in variants:
            with self.subTest(sql=sql.split()[1]):
                temp,root=self._managed_root()
                try:
                    db=sqlite3.connect(root/"DATA/continuum.db"); db.execute(sql); db.commit(); db.close()
                    with self.assertRaises(DatabaseInitializationError) as caught: DatabaseManager(root,CONFIG).initialize()
                    self.assertEqual("SCHEMA_OBJECT_MISMATCH",caught.exception.primary_error.reason_code)
                finally: temp.cleanup()

    def test_full_schema_and_pragmas_are_exact(self):
        temp,root=self._managed_root()
        try:
            db=sqlite3.connect(root/"DATA/continuum.db")
            objects=db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name").fetchall()
            self.assertEqual([("table","continuum_schema_migrations"),("table","foundation_records")],[(r[0],r[1]) for r in objects])
            self.assertEqual([(0,'key','TEXT',1,None,1),(1,'value','BLOB',1,None,0)],db.execute("PRAGMA table_info('foundation_records')").fetchall())
            self.assertEqual([],db.execute("PRAGMA foreign_key_list('foundation_records')").fetchall()); db.close()
        finally: temp.cleanup()

    def test_managed_precedence_metadata_before_foundation_structure(self):
        temp,root=self._managed_root()
        try:
            manager=DatabaseManager(root,CONFIG); manager._connection.open()
            objects=manager._validate_object_set(); broken=dict(objects); foundation=list(broken["foundation_records"]); foundation[3]="CREATE TABLE bad(x)"; broken["foundation_records"]=tuple(foundation)
            with patch.object(manager,"_validate_object_set",return_value=broken),patch.object(
                manager,"_metadata_rows",return_value=[(1,"wrong","0"*64,"2026-01-01T00:00:00.000000Z")]
            ):
                with self.assertRaises(SchemaCompatibilityError) as caught: manager._validate_schema()
            self.assertEqual("MIGRATION_NAME_MISMATCH",caught.exception.reason_code); manager._connection.close()
        finally: temp.cleanup()

    def test_manager_context_and_not_initialized_precedence(self):
        temp,root=self.fixture()
        try:
            manager=DatabaseManager(root,CONFIG)
            with self.assertRaises(DatabaseNotInitializedError): manager.insert_record(object())
            with self.assertRaises(DatabaseNotInitializedError): manager.get_record(1)
            with manager as entered: self.assertIs(manager,entered); self.assertTrue(manager.is_initialized)
            self.assertFalse(manager.is_open)
        finally: temp.cleanup()

    def test_post_commit_validation_failure_reports_committed_and_retains_database(self):
        temp,root=self.fixture()
        try:
            manager=DatabaseManager(root,CONFIG); real=manager._validate_schema; calls=[]
            def validation():
                calls.append(1)
                if len(calls)==2: raise SchemaCompatibilityError("SCHEMA_VALIDATION_FAILED")
                return real()
            with patch.object(manager,"_validate_schema",side_effect=validation):
                with self.assertRaises(DatabaseInitializationError) as caught: manager.initialize()
            self.assertTrue(caught.exception.schema_commit_succeeded); self.assertTrue((root/"DATA/continuum.db").exists())
            self.assertFalse(manager.is_initialized); self.assertFalse(manager.is_open)
            retry=DatabaseManager(root,CONFIG); retry.initialize(); self.assertEqual(1,retry.schema_version()); retry.close()
        finally: temp.cleanup()

    def test_manager_cross_thread_properties_reject(self):
        import threading
        temp,root=self.fixture()
        try:
            manager=DatabaseManager(root,CONFIG); results=[]
            def observe():
                try: manager.is_open
                except Exception as error: results.append(getattr(error,"reason_code",None))
            thread=threading.Thread(target=observe); thread.start(); thread.join(2)
            self.assertEqual(["THREAD_VIOLATION"],results)
        finally: temp.cleanup()

    def test_manager_logging_closed_vocabulary_and_no_record_leakage(self):
        class Capture(logging.Handler):
            def __init__(self): super().__init__(); self.records=[]
            def emit(self,record): self.records.append(record)
        temp,root=self.fixture(); logger=logging.getLogger("stage3.manager.capture"); logger.handlers=[]; logger.propagate=False; logger.setLevel(logging.DEBUG); capture=Capture(); logger.addHandler(capture)
        try:
            manager=DatabaseManager(root,CONFIG,logger=logger); record=FoundationRecord("secret-key",b"secret-value")
            manager.initialize(); manager.insert_record(record); manager.get_record(record.key); manager.close()
            events={r.event for r in capture.records}; self.assertTrue({"database.migration_begin","database.migration_applied","database.schema_validated","database.record_inserted","database.record_read"}<=events)
            rendered=" ".join(r.getMessage() for r in capture.records); self.assertNotIn(record.key,rendered); self.assertNotIn("secret-value",rendered); self.assertNotIn(str(root),rendered)
            allowed={"event","operation","reason_code","migration_version","schema_version","duration_ms"}
            standard=set(logging.makeLogRecord({}).__dict__)
            for logged in capture.records: self.assertEqual(set(logged.__dict__)-standard & allowed,set(logged.__dict__)-standard)
        finally: temp.cleanup()

    def test_initialization_sqlite_close_failure_is_retryable_and_blocks_unlink(self):
        class Backend:
            def __init__(self,delegate): self.delegate=delegate; self.failed=False
            def execute(self,sql,parameters=()): return self.delegate.execute(sql,parameters)
            def close(self):
                if not self.failed: self.failed=True; raise sqlite3.OperationalError("secret")
                return self.delegate.close()
        temp,root=self.fixture()
        try:
            manager=DatabaseManager(root,CONFIG); real_open=manager._connection._open_for_initialization
            def opened(): real_open(); manager._connection._backend=Backend(manager._connection._backend)
            with patch.object(manager._connection,"_open_for_initialization",side_effect=opened),patch.object(
                manager,"_objects",side_effect=SchemaCompatibilityError("SCHEMA_VALIDATION_FAILED")
            ):
                with self.assertRaises(DatabaseInitializationError) as caught: manager.initialize()
            self.assertEqual(["sqlite_close"],[item.operation for item in caught.exception.cleanup_errors]); self.assertTrue(manager.is_open); self.assertTrue((root/"DATA/continuum.db").exists())
            with self.assertRaises(Exception) as gated: manager.schema_version()
            self.assertEqual("CLOSE_FAILED_STATE",gated.exception.reason_code)
            manager.close(); self.assertFalse(manager.is_open); self.assertFalse((root/"DATA/continuum.db").exists())
        finally: temp.cleanup()

    def test_first_owned_unlink_failure_is_permanent_manual_stop_without_second_cleanup_pass(self):
        class Backend:
            def __init__(self,delegate): self.delegate=delegate
            def execute(self,sql,parameters=()):
                if sql=="PRAGMA foreign_keys = ON": raise sqlite3.OperationalError("secret pragma")
                return self.delegate.execute(sql,parameters)
            def close(self): return self.delegate.close()
        temp,root=self.fixture(); real_connect=sqlite3.connect; real_unlink=os.unlink; calls=[]
        try:
            manager=DatabaseManager(root,CONFIG)
            def fail_owned(path,*args,**kwargs):
                if os.fspath(path)=="continuum.db": calls.append((path,kwargs.get("dir_fd"))); raise OSError(errno.EIO,"secret unlink")
                return real_unlink(path,*args,**kwargs)
            migration_calls=[]
            with patch("DATABASE.connection.sqlite3.connect",side_effect=lambda *a,**k:Backend(real_connect(*a,**k))),patch(
                "DATABASE.connection.os.unlink",side_effect=fail_owned
            ),patch.object(manager,"_objects",side_effect=lambda:migration_calls.append(True)):
                with self.assertRaises(DatabaseInitializationError) as caught: manager.initialize()
                self.assertEqual("PRAGMA_REJECTED",caught.exception.primary_error.reason_code)
                self.assertEqual(["database_unlink"],[item.operation for item in caught.exception.cleanup_errors]); self.assertEqual("PARTIAL_ARTIFACT_RETAINED",caught.exception.cleanup_errors[0].reason_code)
                self.assertEqual(1,len(calls)); self.assertTrue((root/"DATA/continuum.db").exists()); self.assertTrue(manager._connection._artifact_cleanup_manual); self.assertIsNone(manager._connection._tx_lock_fd)
                evidence=manager._connection._history_tuple(); manager.close()
                self.assertEqual(1,len(calls)); self.assertEqual([],migration_calls); self.assertEqual(evidence,manager._connection._history_tuple())
                self.assertTrue(manager._connection._artifact_cleanup_manual); self.assertTrue((root/"DATA/continuum.db").exists()); self.assertFalse(manager.is_open)
                with self.assertRaises(DatabaseConnectionError) as gated: manager.initialize()
                self.assertEqual("PARTIAL_ARTIFACT_RETAINED",gated.exception.reason_code)
                for operation in (manager.schema_version,lambda:manager.get_record("safe-key")):
                    with self.assertRaises(DatabaseConnectionError) as rejected: operation()
                    self.assertEqual("PARTIAL_ARTIFACT_RETAINED",rejected.exception.reason_code)
                self.assertEqual(1,len(calls)); self.assertEqual([],migration_calls)
        finally: temp.cleanup()

    def test_migration_statement_failure_is_atomic_without_version_row(self):
        from DATABASE.migrations.v0001_initial import MIGRATION
        temp,root=self.fixture()
        try:
            dbpath=root/"DATA/continuum.db"; dbpath.write_bytes(b""); os.chmod(dbpath,0o600)
            manager=DatabaseManager(root,CONFIG); real_execute=manager._connection._execute
            def execute(sql,parameters=()):
                if sql==MIGRATION.statements[0]: raise sqlite3.OperationalError("secret")
                return real_execute(sql,parameters)
            with patch.object(manager._connection,"_execute",side_effect=execute):
                with self.assertRaises(DatabaseInitializationError) as caught: manager.initialize()
            self.assertIsInstance(caught.exception.primary_error,MigrationError); self.assertEqual("MIGRATION_APPLY_FAILED",caught.exception.primary_error.reason_code)
            db=sqlite3.connect(dbpath); self.assertEqual([],db.execute("SELECT name FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%'").fetchall()); db.close()
        finally: temp.cleanup()

    def test_corrupt_record_row_is_sanitized(self):
        temp,root=self._managed_root()
        try:
            manager=DatabaseManager(root,CONFIG); manager.initialize()
            class Cursor:
                def fetchone(self): return (1,"not-bytes")
            with patch.object(manager._connection,"_execute",return_value=Cursor()):
                with self.assertRaises(Exception) as caught: manager.get_record("safe-key")
            self.assertEqual("CORRUPT_RECORD",caught.exception.reason_code); self.assertNotIn("safe-key",str(caught.exception)); manager.close()
        finally: temp.cleanup()

    def test_get_record_rejects_every_malformed_shape_and_sqlite_storage_class_without_coercion(self):
        malformed=((),("key",),("key",b"value","extra"),["key",b"value"],
                   (b"key",b"value"),(1,b"value"),(1.5,b"value"),(None,b"value"),
                   ("key","text"),("key",1),("key",1.5),("key",None),("key",bytearray(b"value")),("key",memoryview(b"value")))
        temp,root=self._managed_root()
        try:
            manager=DatabaseManager(root,CONFIG); manager.initialize()
            class Cursor:
                def __init__(self,row): self.row=row
                def fetchone(self): return self.row
            for row in malformed:
                with self.subTest(row_type=type(row).__name__,shape=len(row)),patch.object(manager._connection,"_execute",return_value=Cursor(row)):
                    with self.assertRaises(Exception) as caught: manager.get_record("safe-key")
                self.assertEqual("CORRUPT_RECORD",caught.exception.reason_code); self.assertNotIn("safe-key",str(caught.exception))
            exact=("key",b"value")
            with patch.object(manager._connection,"_execute",return_value=Cursor(exact)):
                record=manager.get_record("safe-key")
            self.assertEqual(exact,(record.key,record.value)); self.assertIs(exact[1],record.value); manager.close()
        finally: temp.cleanup()
if __name__=="__main__": unittest.main()
