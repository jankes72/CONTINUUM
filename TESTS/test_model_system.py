import json, unittest
from MODEL_SYSTEM.model_registry import ModelRegistry, ModelRegistryError
from MODEL_SYSTEM.model_router import ModelRouter
from MODEL_SYSTEM.model_loader import ModelLoader, ModelInvocationError
class ModelTests(unittest.TestCase):
 def test_exact_local_profiles(self):
  p=ModelRegistry().profiles(); self.assertEqual(("qwen2.5:7b","qwen2.5-coder:7b","qwen2.5:14b"),tuple(x.model for x in p)); self.assertTrue(p[-1].heavy)
 def test_explicit_route_and_injected_transport(self):
  profile=ModelRouter(ModelRegistry()).route("ant_programmer")
  seen=[]
  def transport(url, body): seen.append((url,json.loads(body))); return b'{"response":"ok"}'
  self.assertEqual("ok",ModelLoader(transport).generate(profile,"test")); self.assertEqual("qwen2.5-coder:7b",seen[0][1]["model"])
 def test_rejections(self):
  with self.assertRaises(ModelRegistryError): ModelRegistry().get("internet")
  with self.assertRaises(ModelInvocationError): ModelLoader(lambda u,b: b'{}').generate(ModelRegistry().get("ant_general"),"x")
if __name__ == "__main__": unittest.main()
