"""Fixed local model profiles; registry creation performs no I/O."""
from dataclasses import dataclass

class ModelRegistryError(ValueError): pass

@dataclass(frozen=True, slots=True)
class ModelProfile:
    profile: str
    model: str
    role: str
    heavy: bool = False

    def __post_init__(self):
        if any(type(item) is not str or not item or item != item.strip() for item in (self.profile, self.model, self.role)):
            raise ModelRegistryError("invalid model profile")

LOCAL_PROFILES = (
    ModelProfile("ant_general", "qwen2.5:7b", "general"),
    ModelProfile("ant_programmer", "qwen2.5-coder:7b", "programmer"),
    ModelProfile("heavy_fallback", "qwen2.5:14b", "fallback", True),
)

class ModelRegistry:
    def __init__(self, profiles=LOCAL_PROFILES):
        self._profiles = {item.profile: item for item in profiles}
        if len(self._profiles) != len(tuple(profiles)) or set(self._profiles) != {"ant_general", "ant_programmer", "heavy_fallback"}:
            raise ModelRegistryError("invalid local registry")
    def get(self, profile: str) -> ModelProfile:
        if type(profile) is not str or profile not in self._profiles: raise ModelRegistryError("unknown profile")
        item=self._profiles[profile]; return ModelProfile(item.profile,item.model,item.role,item.heavy)
    def profiles(self): return tuple(self.get(item.profile) for item in LOCAL_PROFILES)
