import unittest
from AGENT_SYSTEM.agent_manager import AgentManager,default_agents
from MODEL_SYSTEM.model_loader import ModelLoader
from MODEL_SYSTEM.model_registry import ModelRegistry
from TASK_SYSTEM.task_manager import TaskManager
from TASK_SYSTEM.scheduler import TaskScheduler
from TASK_SYSTEM.executor import TaskExecutor
from WORKFLOW_ENGINE.autonomous_operation import AutonomousOperation
class AutonomousTests(unittest.TestCase):
 def test_opt_in_cycle_uses_fake_model_and_no_task_is_safe(self):
  agents=AgentManager(); [agents.register(a) for a in default_agents()]
  op=AutonomousOperation(agents,TaskExecutor(TaskManager(),TaskScheduler(TaskManager()),{}),ModelLoader(lambda u,b:b'{"response":"plan"}'),ModelRegistry().get('ant_general'))
  self.assertEqual({'agent':'director','model_output':'plan','task_status':None},op.run_once('director','x'))
if __name__=='__main__': unittest.main()
