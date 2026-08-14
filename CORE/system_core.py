"""Public facade for the minimal Core runtime."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable

from .lifecycle import LifecycleState
from .runtime import Runtime, RuntimeModule, RuntimeSettings
from .state_manager import RuntimeSnapshot


class SystemCore:
    """Delegate Core operations without translating their exceptions."""

    def __init__(self, runtime: Runtime) -> None:
        if not isinstance(runtime, Runtime):
            raise TypeError("runtime must be Runtime")
        self._runtime = runtime

    @classmethod
    def from_bootstrap_config(cls, config_path: Path | None = None, *,
                              modules: Iterable[RuntimeModule] = (),
                              logger: logging.Logger | None = None) -> "SystemCore":
        if config_path is None:
            config_path = Path(__file__).resolve().parents[1] / "CONFIG" / "runtime_config.json"
        settings = RuntimeSettings.from_bootstrap_json(config_path)
        return cls(Runtime(settings, modules=modules, logger=logger))

    @property
    def state(self) -> LifecycleState:
        return self._runtime.state

    def register_module(self, module: RuntimeModule) -> None:
        self._runtime.register_module(module)

    def initialize(self) -> RuntimeSnapshot:
        return self._runtime.initialize()

    def start(self) -> RuntimeSnapshot:
        return self._runtime.start()

    def shutdown(self) -> RuntimeSnapshot:
        return self._runtime.shutdown()

    def snapshot(self) -> RuntimeSnapshot:
        return self._runtime.snapshot()
