"""Immutable in-memory facts for the minimal Knowledge System."""
from dataclasses import dataclass

class KnowledgeValidationError(ValueError): pass

def _text(v: object) -> str:
    if type(v) is not str or not v or v != v.strip(): raise KnowledgeValidationError("invalid fact value")
    return v

@dataclass(frozen=True, slots=True, order=True)
class Fact:
    subject: str
    predicate: str
    object: str
    def __post_init__(self) -> None:
        _text(self.subject); _text(self.predicate); _text(self.object)

class KnowledgeGraph:
    def __init__(self) -> None: self._facts: set[Fact] = set()
    def add(self, fact: Fact) -> bool:
        if not isinstance(fact, Fact): raise KnowledgeValidationError("fact must be Fact")
        if fact in self._facts: return False
        self._facts.add(fact); return True
    def facts(self) -> tuple[Fact, ...]: return tuple(sorted(self._facts))
    def contains(self, fact: Fact) -> bool: return fact in self._facts
