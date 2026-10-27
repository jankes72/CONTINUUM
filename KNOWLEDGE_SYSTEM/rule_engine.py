"""Explicit non-executable rules for knowledge derivation."""
from dataclasses import dataclass
from .knowledge_graph import Fact, KnowledgeValidationError

@dataclass(frozen=True, slots=True)
class Rule:
    name: str
    premises: tuple[Fact, ...]
    conclusion: Fact
    def __post_init__(self) -> None:
        if type(self.name) is not str or not self.name or self.name != self.name.strip() or not self.premises: raise KnowledgeValidationError("invalid rule")

class RuleEngine:
    def __init__(self) -> None: self._rules: list[Rule] = []
    def register(self, rule: Rule) -> None:
        if not isinstance(rule, Rule) or any(item.name == rule.name for item in self._rules): raise KnowledgeValidationError("invalid or duplicate rule")
        self._rules.append(rule)
    def rules(self) -> tuple[Rule, ...]: return tuple(self._rules)
