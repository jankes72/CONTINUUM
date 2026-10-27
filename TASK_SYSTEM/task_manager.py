"""Volatile, serial task state for the Stage 7 Task System."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, IntEnum
from threading import RLock
from types import MappingProxyType
from typing import Any, Mapping


class TaskError(RuntimeError):
    """Base exception for local task-system errors."""


class TaskNotFoundError(TaskError):
    """Raised when a task identifier is not registered."""


class InvalidTaskTransitionError(TaskError):
    """Raised for an illegal lifecycle transition."""


class TaskValidationError(TaskError):
    """Raised when task metadata or payload is outside the closed boundary."""


class TaskPriority(IntEnum):
    CRITICAL = 0
    HIGH = 1
    NORMAL = 2
    LOW = 3


class TaskStatus(str, Enum):
    CREATED = "CREATED"
    WAITING = "WAITING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    CANCELLED = "CANCELLED"


FrozenValue = None | bool | int | float | str | tuple["FrozenValue", ...] | Mapping[str, "FrozenValue"]


def _freeze(value: object) -> FrozenValue:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (bytes, bytearray, memoryview, set, frozenset)):
        raise TaskValidationError("unsupported task value type")
    if isinstance(value, Mapping):
        frozen: dict[str, FrozenValue] = {}
        for key, item in value.items():
            if type(key) is not str:
                raise TaskValidationError("payload keys must be strings")
            frozen[key] = _freeze(item)
        return MappingProxyType(frozen)
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    raise TaskValidationError("unsupported task value type")


def _snapshot_value(value: FrozenValue) -> FrozenValue:
    if isinstance(value, Mapping):
        return MappingProxyType({key: _snapshot_value(item) for key, item in value.items()})
    if isinstance(value, tuple):
        return tuple(_snapshot_value(item) for item in value)
    return value


def _text(value: object, field: str) -> str:
    if type(value) is not str or not value or value != value.strip():
        raise TaskValidationError(f"invalid {field}")
    return value


@dataclass(frozen=True, slots=True)
class TaskSnapshot:
    task_id: str
    title: str
    operation: str
    payload: Mapping[str, FrozenValue]
    priority: TaskPriority
    status: TaskStatus
    sequence: int
    result: FrozenValue = None
    error_type: str | None = None


@dataclass(slots=True)
class _Task:
    task_id: str
    title: str
    operation: str
    payload: Mapping[str, FrozenValue]
    priority: TaskPriority
    status: TaskStatus
    sequence: int
    result: FrozenValue = None
    error_type: str | None = None


class TaskManager:
    """Own in-memory task lifecycle and guarantee at most one running task."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._tasks: dict[str, _Task] = {}
        self._next_sequence = 1

    def create(
        self,
        title: str,
        operation: str,
        payload: Mapping[str, object],
        priority: TaskPriority = TaskPriority.NORMAL,
    ) -> TaskSnapshot:
        title = _text(title, "title")
        operation = _text(operation, "operation")
        if not isinstance(priority, TaskPriority):
            raise TaskValidationError("invalid priority")
        if not isinstance(payload, Mapping):
            raise TaskValidationError("payload must be a mapping")
        frozen_payload = _freeze(payload)
        assert isinstance(frozen_payload, Mapping)
        with self._lock:
            sequence = self._next_sequence
            self._next_sequence += 1
            task = _Task(f"task-{sequence:06d}", title, operation, frozen_payload, priority, TaskStatus.CREATED, sequence)
            self._tasks[task.task_id] = task
            return self._snapshot(task)

    def enqueue(self, task_id: str) -> TaskSnapshot:
        return self._transition(task_id, (TaskStatus.CREATED,), TaskStatus.WAITING)

    def start(self, task_id: str) -> TaskSnapshot:
        with self._lock:
            task = self._task(task_id)
            if any(item.status is TaskStatus.RUNNING for item in self._tasks.values()):
                raise InvalidTaskTransitionError("a task is already running")
            return self._transition_locked(task, (TaskStatus.WAITING,), TaskStatus.RUNNING)

    def complete(self, task_id: str, result: object = None) -> TaskSnapshot:
        with self._lock:
            task = self._task(task_id)
            if task.status is not TaskStatus.RUNNING:
                raise InvalidTaskTransitionError("invalid task transition")
            task.result = _freeze(result)
            task.error_type = None
            task.status = TaskStatus.COMPLETED
            return self._snapshot(task)

    def fail(self, task_id: str, error_type: str) -> TaskSnapshot:
        with self._lock:
            task = self._task(task_id)
            if task.status is not TaskStatus.RUNNING:
                raise InvalidTaskTransitionError("invalid task transition")
            task.error_type = _text(error_type, "error type")
            task.result = None
            task.status = TaskStatus.FAILED
            return self._snapshot(task)

    def block(self, task_id: str, reason: str) -> TaskSnapshot:
        with self._lock:
            task = self._task(task_id)
            task.error_type = _text(reason, "reason")
            return self._transition_locked(task, (TaskStatus.CREATED, TaskStatus.WAITING), TaskStatus.BLOCKED)

    def cancel(self, task_id: str) -> TaskSnapshot:
        return self._transition(task_id, (TaskStatus.CREATED, TaskStatus.WAITING, TaskStatus.BLOCKED), TaskStatus.CANCELLED)

    def get(self, task_id: str) -> TaskSnapshot:
        with self._lock:
            return self._snapshot(self._task(task_id))

    def snapshots(self) -> tuple[TaskSnapshot, ...]:
        with self._lock:
            return tuple(self._snapshot(task) for task in sorted(self._tasks.values(), key=lambda item: item.sequence))

    def _waiting(self) -> tuple[_Task, ...]:
        with self._lock:
            return tuple(sorted((task for task in self._tasks.values() if task.status is TaskStatus.WAITING), key=lambda item: (item.priority, item.sequence)))

    def _claim(self, task_id: str) -> TaskSnapshot:
        with self._lock:
            task = self._task(task_id)
            if any(item.status is TaskStatus.RUNNING for item in self._tasks.values()):
                raise InvalidTaskTransitionError("a task is already running")
            return self._transition_locked(task, (TaskStatus.WAITING,), TaskStatus.RUNNING)

    def _claim_next(self) -> TaskSnapshot | None:
        with self._lock:
            if any(task.status is TaskStatus.RUNNING for task in self._tasks.values()):
                return None
            waiting = sorted((task for task in self._tasks.values() if task.status is TaskStatus.WAITING), key=lambda item: (item.priority, item.sequence))
            return self._transition_locked(waiting[0], (TaskStatus.WAITING,), TaskStatus.RUNNING) if waiting else None

    def _task(self, task_id: str) -> _Task:
        if type(task_id) is not str or task_id not in self._tasks:
            raise TaskNotFoundError("unknown task")
        return self._tasks[task_id]

    def _transition(self, task_id: str, sources: tuple[TaskStatus, ...], target: TaskStatus) -> TaskSnapshot:
        with self._lock:
            return self._transition_locked(self._task(task_id), sources, target)

    def _transition_locked(self, task: _Task, sources: tuple[TaskStatus, ...], target: TaskStatus) -> TaskSnapshot:
        if task.status not in sources:
            raise InvalidTaskTransitionError("invalid task transition")
        task.status = target
        return self._snapshot(task)

    @staticmethod
    def _snapshot(task: _Task) -> TaskSnapshot:
        payload = _snapshot_value(task.payload)
        assert isinstance(payload, Mapping)
        return TaskSnapshot(task.task_id, task.title, task.operation, payload, task.priority, task.status, task.sequence, _snapshot_value(task.result), task.error_type)
