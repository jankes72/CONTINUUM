"""Bounded forward chaining for explicit knowledge rules."""
from .knowledge_graph import Fact, KnowledgeGraph, KnowledgeValidationError
from .rule_engine import RuleEngine

class InferenceLimitError(RuntimeError): pass

class InferenceEngine:
    def __init__(self, graph: KnowledgeGraph, rules: RuleEngine, limit: int = 256) -> None:
        if not isinstance(graph, KnowledgeGraph) or not isinstance(rules, RuleEngine) or type(limit) is not int or limit <= 0: raise KnowledgeValidationError("invalid inference configuration")
        self._graph, self._rules, self._limit = graph, rules, limit
    def derive(self) -> tuple[Fact, ...]:
        produced: list[Fact] = []
        changed = True
        while changed:
            changed = False
            facts = set(self._graph.facts())
            for rule in self._rules.rules():
                if all(item in facts for item in rule.premises) and self._graph.add(rule.conclusion):
                    produced.append(rule.conclusion); changed = True
                    if len(produced) > self._limit: raise InferenceLimitError("inference limit reached")
        return tuple(produced)
