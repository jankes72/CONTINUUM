import unittest
from EVOLUTION_ENGINE.analyzer import Analyzer
from EVOLUTION_ENGINE.proposal_generator import ProposalGenerator
from EVOLUTION_ENGINE.simulator import Simulator
from EVOLUTION_ENGINE.migration import Migration,MigrationError
class EvolutionTests(unittest.TestCase):
 def test_analysis_proposal_simulation_no_apply(self):
  p=ProposalGenerator().create(Analyzer().analyze({'failures':1}))[0]; self.assertFalse(Simulator().evaluate(p)['approved'])
  with self.assertRaises(MigrationError): Migration().apply(p)
if __name__=='__main__': unittest.main()
