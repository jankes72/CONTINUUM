"""Thread-safe lifecycle primitives for the minimal Core runtime."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from threading import RLock


class LifecycleState(str, Enum):
    CREATED = "CREATED"
    INITIALIZING = "INITIALIZING"
    READY = "READY"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    STOPPING = "STOPPING"
    STOPPED = "STOPPED"
    ERROR = "ERROR"


class LifecycleError(Exception):
    """Base class for lifecycle failures."""


class InvalidLifecycleTransition(LifecycleError):
    """Raised when a requested lifecycle transition is not allowed."""

    def __init__(self, source: LifecycleState, target: LifecycleState) -> None:
        self.source = source
        self.target = target
        super().__init__(f"invalid lifecycle transition: {source.value} -> {target.value}")


@dataclass(frozen=True)
class LifecycleObservation:
    """An atomic lifecycle state/generation pair."""

    state: LifecycleState
    generation: int


_ALLOWED_TRANSITIONS: dict[LifecycleState, frozenset[LifecycleState]] = {
    LifecycleState.CREATED: frozenset({LifecycleState.INITIALIZING, LifecycleState.STOPPING}),
    LifecycleState.INITIALIZING: frozenset({LifecycleState.READY, LifecycleState.ERROR}),
    LifecycleState.READY: frozenset({LifecycleState.RUNNING, LifecycleState.STOPPING, LifecycleState.ERROR}),
    LifecycleState.RUNNING: frozenset({LifecycleState.PAUSED, LifecycleState.STOPPING, LifecycleState.ERROR}),
    LifecycleState.PAUSED: frozenset({LifecycleState.RUNNING, LifecycleState.STOPPING, LifecycleState.ERROR}),
    LifecycleState.STOPPING: frozenset({LifecycleState.STOPPED, LifecycleState.ERROR}),
    LifecycleState.ERROR: frozenset({LifecycleState.STOPPING}),
    LifecycleState.STOPPED: frozenset(),
}


class LifecycleManager:
    """Own lifecycle state and serialize every observation and mutation."""

    def __init__(self, initial_state: LifecycleState = LifecycleState.CREATED) -> None:
        if not isinstance(initial_state, LifecycleState):
            raise TypeError("initial_state must be a LifecycleState")
        self._lock = RLock()
        self._state = initial_state
        self._generation = 0

    @property
    def state(self) -> LifecycleState:
        with self._lock:
            return self._state

    @property
    def generation(self) -> int:
        with self._lock:
            return self._generation

    def observe(self) -> LifecycleObservation:
        with self._lock:
            return LifecycleObservation(self._state, self._generation)

    def can_transition(self, target: LifecycleState) -> bool:
        with self._lock:
            return isinstance(target, LifecycleState) and target in _ALLOWED_TRANSITIONS[self._state]

    def transition(self, target: LifecycleState) -> LifecycleState:
        with self._lock:
            if not isinstance(target, LifecycleState) or target not in _ALLOWED_TRANSITIONS[self._state]:
                raise InvalidLifecycleTransition(self._state, target)
            self._state = target
            self._generation += 1
            return self._state
