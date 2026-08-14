"""Trusted migration and model-boundary tests."""
from __future__ import annotations
import hashlib, inspect, unittest
from DATABASE.database_manager import CURRENT_SCHEMA_VERSION, MIGRATIONS, SchemaCompatibilityError, _canonical
from DATABASE.migrations.v0001_initial import MIGRATION
from DATABASE.models.foundation_record import FoundationRecord, FoundationRecordValidationError

class MigrationModelTests(unittest.TestCase):
    def test_migration_identity_checksum(self):
        self.assertEqual((1,"foundation_records"),(MIGRATION.version,MIGRATION.name))
        self.assertEqual(hashlib.sha256("\n".join(MIGRATION.statements).encode()).hexdigest(),MIGRATION.checksum)
        self.assertEqual(1,len(MIGRATION.statements))
        self.assertEqual((MIGRATION,),MIGRATIONS); self.assertEqual(1,CURRENT_SCHEMA_VERSION)
    def test_record_boundaries(self):
        for key in ("a","A0._-","x"*128): self.assertEqual(key,FoundationRecord(key,b"").key)
        for key in ("","-bad","x"*129,"ą"):
            with self.subTest(key=key),self.assertRaises(FoundationRecordValidationError): FoundationRecord(key,b"")
        self.assertEqual(1_048_576,len(FoundationRecord("max",b"x"*1_048_576).value))
        with self.assertRaises(FoundationRecordValidationError): FoundationRecord("large",b"x"*1_048_577)
    def test_record_frozen_slotted_and_exact_types(self):
        record=FoundationRecord("key",b"value"); self.assertFalse(hasattr(record,"__dict__"))
        for args in ((1,b""),("key",bytearray())):
            with self.assertRaises(FoundationRecordValidationError): FoundationRecord(*args)
    def test_no_future_domain_or_dynamic_migration_discovery(self):
        from DATABASE import database_manager
        source=inspect.getsource(database_manager)
        for forbidden in ("importlib","pkgutil","glob(","Agent","Task","Memory","Knowledge","Message","Project","Event"):
            self.assertNotIn(forbidden,source)
        self.assertFalse(any(hasattr(database_manager.DatabaseManager,name) for name in ("update","delete","list","execute","cursor","backup")))
    def test_exact_canonicalization_accepts_only_ascii_whitespace_case_and_semicolon(self):
        trusted=MIGRATION.statements[0]; expected=_canonical(trusted)
        self.assertEqual(expected,_canonical(" \t"+trusted.upper()+";"))
        self.assertNotEqual(expected,_canonical(trusted+" extra"))
        for candidate in (trusted+" -- comment",trusted+" /* comment */",trusted.replace("foundation_records",'"foundation_records"'),trusted+"\x00",trusted+"\N{NO-BREAK SPACE}"):
            with self.subTest(candidate=candidate[-15:]),self.assertRaises(SchemaCompatibilityError): _canonical(candidate)
if __name__=="__main__": unittest.main()
