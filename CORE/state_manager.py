"""In-memory operational state for the minimal Core runtime."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from threading import RLock
from types import MappingProxyType
from typing import Mapping

from .lifecycle import LifecycleManager, LifecycleState


class ModuleState(str, Enum):
    REGISTERED = "REGISTERED"
    INITIALIZING = "INITIALIZING"
    READY = "READY"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    STOPPING = "STOPPING"
    STOPPED = "STOPPED"
    ERROR = "ERROR"


class StateManagerError(Exception):
    """Base class for operational-state failures."""


class InvalidModuleNameError(StateManagerError):
    def __init__(self, name: object) -> None:
        self.name = name
        super().__init__("module name must be a non-empty string without surrounding whitespace")


class DuplicateModuleError(StateManagerError):
    def __init__(self, name: str) -> None:
        self.name = name
        super().__init__(f"module already registered: {name}")


class UnknownModuleError(StateManagerError):
    def __init__(self, name: str) -> None:
        self.name = name
        super().__init__(f"unknown module: {name}")


@dataclass(frozen=True, slots=True)
class RuntimeSnapshot:
    """Immutable, internally consistent copy of operational state."""

    lifecycle: LifecycleState
    modules: Mapping[str, ModuleState]
    last_error: str | None
    generation: int


class StateManager:
    """Own module/error state; it has no persistence responsibilities."""

    def __init__(self, lifecycle: LifecycleManager) -> None:
        if type(lifecycle) is not LifecycleManager:
            raise TypeError("lifecycle must be an exact LifecycleManager")
        self._lock = RLock()
        self._lifecycle = lifecycle
        self._modules: dict[str, ModuleState] = {}
        self._last_error: str | None = None
        self._generation = 0

    @staticmethod
    def _validate_name(name: object) -> str:
        if not isinstance(name, str) or not name or name.strip() != name:
            raise InvalidModuleNameError(name)
        return name

    def register_module(self, name: str) -> None:
        checked = self._validate_name(name)
        with self._lock:
            if checked in self._modules:
                raise DuplicateModuleError(checked)
            self._modules[checked] = ModuleState.REGISTERED
            self._generation += 1

    def set_module_state(self, name: str, state: ModuleState) -> bool:
        checked = self._validate_name(name)
        if not isinstance(state, ModuleState):
            raise TypeError("state must be a ModuleState")
        with self._lock:
            if checked not in self._modules:
                raise UnknownModuleError(checked)
            if self._modules[checked] is state:
                return False
            self._modules[checked] = state
            self._generation += 1
            return True

    def record_error(self, message: str) -> bool:
        if not isinstance(message, str):
            raise TypeError("message must be a string")
        with self._lock:
            if self._last_error == message:
                return False
            self._last_error = message
            self._generation += 1
            return True

    def clear_error(self) -> bool:
        with self._lock:
            if self._last_error is None:
                return False
            self._last_error = None
            self._generation += 1
            return True

    def snapshot(self) -> RuntimeSnapshot:
        # Required lock order: StateManager, then LifecycleManager.
        with self._lock:
            observation = self._lifecycle.observe()
            modules = MappingProxyType(dict(self._modules))
            return RuntimeSnapshot(
                lifecycle=observation.state,
                modules=modules,
                last_error=self._last_error,
                generation=observation.generation + self._generation,
            )
