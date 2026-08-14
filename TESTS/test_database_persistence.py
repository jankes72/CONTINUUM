"""Black-box close/reopen persistence proof."""
from __future__ import annotations
import os,sqlite3,subprocess,sys,tempfile,unittest
from pathlib import Path
from CORE.configuration_loader import DatabaseConfig
from DATABASE.connection import prepare_database_storage
from DATABASE.database_manager import DatabaseManager
from DATABASE.models.foundation_record import FoundationRecord
CONFIG=DatabaseConfig(True,"sqlite3","DATA/continuum.db","Enabled.")
class PersistenceTests(unittest.TestCase):
    def test_independent_manager_and_process_read_exact_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); (root/"DATA").mkdir(); os.chmod(root/"DATA",0o775); prepare_database_storage(root)
            first=DatabaseManager(root,CONFIG); first.initialize(); expected=FoundationRecord("persistence-proof",b"\x00\xfffixed")
            first.insert_record(expected); first.close(); self.assertFalse(first.is_open)
            second=DatabaseManager(root,CONFIG); second.initialize(); self.assertEqual(expected,second.get_record(expected.key)); self.assertEqual(1,second.schema_version()); second.close()
            code="import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); v=c.execute('select value from foundation_records where key=?',('persistence-proof',)).fetchone()[0]; c.close(); print(bytes(v).hex())"
            result=subprocess.run([sys.executable,"-c",code,str(root/"DATA/continuum.db")],capture_output=True,text=True,check=False)
            self.assertEqual(0,result.returncode,result.stderr); self.assertEqual(expected.value.hex(),result.stdout.strip())
            self.assertEqual([],list((root/"DATA").glob("continuum.db-*")))
    def test_two_independent_initializers_serialize_without_double_apply(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); (root/"DATA").mkdir(); os.chmod(root/"DATA",0o775); prepare_database_storage(root)
            code=("import sys; from pathlib import Path; from CORE.configuration_loader import DatabaseConfig; "
                  "from DATABASE.database_manager import DatabaseManager; c=DatabaseConfig(True,'sqlite3','DATA/continuum.db','Enabled.'); "
                  "m=DatabaseManager(Path(sys.argv[1]),c); m.initialize(); print(m.schema_version(),flush=True); m.close()")
            env=dict(os.environ); env["PYTHONPATH"]=str(Path(__file__).resolve().parents[1])
            processes=[subprocess.Popen([sys.executable,"-c",code,str(root)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=env) for _ in range(2)]
            outputs=[process.communicate(timeout=10) for process in processes]
            self.assertEqual([0,0],[p.returncode for p in processes],outputs); self.assertEqual(["1","1"],[out.strip() for out,_ in outputs])
            db=sqlite3.connect(root/"DATA/continuum.db"); self.assertEqual((1,),db.execute("SELECT count(*) FROM continuum_schema_migrations").fetchone()); db.close()
if __name__=="__main__": unittest.main()
