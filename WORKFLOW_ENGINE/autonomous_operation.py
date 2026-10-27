"""One opt-in, non-executing autonomous control-cycle composition."""
from AGENT_SYSTEM.agent_manager import AgentManager
from MODEL_SYSTEM.model_loader import ModelLoader
from MODEL_SYSTEM.model_registry import ModelProfile
from TASK_SYSTEM.executor import TaskExecutor

class AutonomousOperation:
 def __init__(self, agents: AgentManager, executor: TaskExecutor, loader: ModelLoader, profile: ModelProfile):
  self._agents,self._executor,self._loader,self._profile=agents,executor,loader,profile
 def run_once(self, agent_id: str, prompt: str):
  self._agents.get(agent_id)
  text=self._loader.generate(self._profile,prompt)
  task=self._executor.run_next()
  return {"agent":agent_id,"model_output":text,"task_status":None if task is None else task.status.value}
