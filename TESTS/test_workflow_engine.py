import unittest
from WORKFLOW_ENGINE.workflow_manager import Workflow,WorkflowManager,WorkflowError
from WORKFLOW_ENGINE.execution_engine import ExecutionEngine
class WorkflowTests(unittest.TestCase):
 def test_ordered_registered_steps(self):
  m=WorkflowManager(); w=Workflow("x",("a","b")); m.register(w); self.assertEqual((1,2),ExecutionEngine({"a":lambda:1,"b":lambda:2}).run(m.get("x")))
 def test_rejections(self):
  with self.assertRaises(WorkflowError): Workflow("",("x",))
  with self.assertRaises(WorkflowError): ExecutionEngine({}).run(Workflow("x",("missing",)))
if __name__=='__main__': unittest.main()
