from dataclasses import dataclass
@dataclass(frozen=True,slots=True)
class Finding: key:str; detail:str
class Analyzer:
 def analyze(self, metrics: dict[str,int]):
  if not isinstance(metrics,dict) or any(type(k)is not str or type(v)is not int for k,v in metrics.items()): raise ValueError('invalid metrics')
  return tuple(Finding(k,'nonzero') for k,v in sorted(metrics.items()) if v)
