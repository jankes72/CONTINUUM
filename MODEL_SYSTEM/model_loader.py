"""Narrow Ollama generation client; never downloads or executes output."""
import json
from typing import Callable
from .model_registry import ModelProfile
class ModelInvocationError(RuntimeError): pass
Transport = Callable[[str, bytes], bytes]
class ModelLoader:
 def __init__(self, transport: Transport, endpoint: str = "http://127.0.0.1:11434/api/generate"):
  if not callable(transport) or type(endpoint) is not str or not endpoint.startswith("http://127.0.0.1:"): raise ModelInvocationError("invalid local transport")
  self._transport,self._endpoint=transport,endpoint
 def generate(self, profile: ModelProfile, prompt: str) -> str:
  if not isinstance(profile,ModelProfile) or type(prompt) is not str: raise ModelInvocationError("invalid invocation")
  try: response=json.loads(self._transport(self._endpoint,json.dumps({"model":profile.model,"prompt":prompt,"stream":False}).encode()))
  except Exception as error: raise ModelInvocationError("local model unavailable") from error
  if type(response) is not dict or type(response.get("response")) is not str: raise ModelInvocationError("invalid local model response")
  return response["response"]
