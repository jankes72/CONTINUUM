from dataclasses import dataclass
from .analyzer import Finding
@dataclass(frozen=True,slots=True)
class Proposal: identifier:str; rationale:str
class ProposalGenerator:
 def create(self, findings):
  return tuple(Proposal(f.key,f.detail) for f in findings if isinstance(f,Finding))
