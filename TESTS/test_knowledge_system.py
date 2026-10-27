import unittest
from KNOWLEDGE_SYSTEM.knowledge_graph import Fact, KnowledgeGraph, KnowledgeValidationError
from KNOWLEDGE_SYSTEM.rule_engine import Rule, RuleEngine
from KNOWLEDGE_SYSTEM.inference_engine import InferenceEngine

class KnowledgeTests(unittest.TestCase):
 def test_graph_and_forward_chain(self):
  g=KnowledgeGraph(); a=Fact("a","is","x"); b=Fact("b","is","x"); c=Fact("c","is","x"); self.assertTrue(g.add(a)); self.assertFalse(g.add(a))
  r=RuleEngine(); r.register(Rule("one",(a,),b)); r.register(Rule("two",(b,),c)); self.assertEqual((b,c),InferenceEngine(g,r).derive()); self.assertEqual((),InferenceEngine(g,r).derive())
 def test_validation_duplicates_and_limit(self):
  with self.assertRaises(KnowledgeValidationError): Fact(" ","p","o")
  g=KnowledgeGraph(); a=Fact("a","p","o"); b=Fact("b","p","o"); g.add(a); r=RuleEngine(); rule=Rule("r",(a,),b); r.register(rule)
  with self.assertRaises(KnowledgeValidationError): r.register(rule)
  with self.assertRaises(KnowledgeValidationError): InferenceEngine(g,r,limit=0)
if __name__ == "__main__": unittest.main()
