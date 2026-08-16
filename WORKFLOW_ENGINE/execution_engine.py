from typing import Callable, Mapping
from .workflow_manager import Workflow, WorkflowError
class ExecutionEngine:
 def __init__(self, handlers: Mapping[str,Callable[[],object]]): self._handlers=dict(handlers)
 def run(self, workflow: Workflow):
  if not isinstance(workflow,Workflow): raise WorkflowError("invalid workflow")
  result=[]
  for step in workflow.steps:
   if step not in self._handlers: raise WorkflowError("unregistered step")
   result.append(self._handlers[step]())
  return tuple(result)
