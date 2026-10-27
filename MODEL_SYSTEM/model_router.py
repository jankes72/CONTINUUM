"""Explicit profile routing without automatic fallback."""
from .model_registry import ModelRegistry, ModelProfile
class ModelRouter:
 def __init__(self, registry: ModelRegistry): self._registry=registry
 def route(self, profile: str) -> ModelProfile: return self._registry.get(profile)
