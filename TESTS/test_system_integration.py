"""Stage 14 smoke integration across the completed local foundations."""
import unittest
from AGENT_SYSTEM.agent_manager import AgentManager,default_agents
from KNOWLEDGE_SYSTEM.knowledge_graph import Fact,KnowledgeGraph
from KNOWLEDGE_SYSTEM.rule_engine import Rule,RuleEngine
from KNOWLEDGE_SYSTEM.inference_engine import InferenceEngine
from MODEL_SYSTEM.model_registry import ModelRegistry
from TASK_SYSTEM.task_manager import TaskManager
from TASK_SYSTEM.scheduler import TaskScheduler
from TASK_SYSTEM.executor import TaskExecutor
from WORKFLOW_ENGINE.workflow_manager import Workflow,WorkflowManager
from WORKFLOW_ENGINE.execution_engine import ExecutionEngine

class IntegrationTests(unittest.TestCase):
 def test_local_foundations_interoperate_without_external_effects(self):
  agents=AgentManager()
  for agent in default_agents(): agents.register(agent)
  self.assertEqual(5,len(agents.agents()))
  graph=KnowledgeGraph(); seed=Fact('project','status','ready'); derived=Fact('system','can','work'); graph.add(seed)
  rules=RuleEngine(); rules.register(Rule('ready-work',(seed,),derived)); self.assertEqual((derived,),InferenceEngine(graph,rules).derive())
  task=TaskManager(); item=task.create('verify','verify',{}); task.enqueue(item.task_id)
  self.assertEqual('COMPLETED',TaskExecutor(task,TaskScheduler(task),{'verify':lambda p:'ok'}).run_next().status)
  workflow=WorkflowManager(); workflow.register(Workflow('check',('one',))); self.assertEqual(('ok',),ExecutionEngine({'one':lambda:'ok'}).run(workflow.get('check')))
  self.assertEqual('qwen2.5:7b',ModelRegistry().get('ant_general').model)

if __name__=='__main__': unittest.main()
