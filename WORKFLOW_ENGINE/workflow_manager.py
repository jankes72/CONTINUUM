from dataclasses import dataclass
class WorkflowError(ValueError): pass
@dataclass(frozen=True, slots=True)
class Workflow:
 name: str
 steps: tuple[str,...]
 def __post_init__(self):
  if type(self.name) is not str or not self.name or not self.steps or any(type(x) is not str or not x for x in self.steps): raise WorkflowError("invalid workflow")
class WorkflowManager:
 def __init__(self): self._items={}
 def register(self, workflow: Workflow):
  if not isinstance(workflow,Workflow) or workflow.name in self._items: raise WorkflowError("duplicate workflow")
  self._items[workflow.name]=workflow
 def get(self,name):
  if type(name) is not str or name not in self._items: raise WorkflowError("unknown workflow")
  w=self._items[name]; return Workflow(w.name,tuple(w.steps))
