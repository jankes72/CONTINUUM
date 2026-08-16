from datetime import datetime, timezone
import unittest
from MEMORY_SYSTEM.memory_core import MemoryCore
from MEMORY_SYSTEM.memory_manager import MemoryRecord, DuplicateMemoryError, MemoryValidationError
class MemoryTests(unittest.TestCase):
 def test_store_retrieve_consolidate(self):
  core=MemoryCore(); core.start()
  a=MemoryRecord('mem_'+'a'*32,'module.a','experience',datetime.now(timezone.utc),{'x':1})
  b=MemoryRecord('mem_'+'b'*32,'module.a','experience',datetime.now(timezone.utc),{'x':1})
  core.store(a); core.store(b); self.assertEqual(2,len(core.retrieve('module.a')))
  self.assertEqual((2,1,1),(lambda r:(r.input_count,r.output_count,r.duplicate_count))(core.consolidate()))
 def test_rejects_duplicate_and_invalid_record(self):
  core=MemoryCore(); core.start()
  item=MemoryRecord('mem_'+'c'*32,'module.a','experience',datetime.now(timezone.utc),{})
  core.store(item)
  with self.assertRaises(DuplicateMemoryError): core.store(item)
  with self.assertRaises(MemoryValidationError): MemoryRecord('bad','module.a','experience',datetime.now(timezone.utc),{})
  with self.assertRaises(MemoryValidationError): MemoryRecord('mem_'+'d'*32,'module.a','experience',datetime.now(timezone.utc),{'access_token':'x'})
 def test_lifecycle_is_closed(self):
  core=MemoryCore()
  with self.assertRaises(RuntimeError): core.retrieve()
  core.start(); core.close()
  with self.assertRaises(RuntimeError): core.retrieve()
if __name__=='__main__': unittest.main()
