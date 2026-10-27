"""Explicitly allowlisted synchronous execution for local tasks."""

from __future__ import annotations

from threading import RLock, get_ident
from typing import Callable, Mapping

from .scheduler import TaskScheduler
from .task_manager import FrozenValue, TaskManager, TaskSnapshot, TaskValidationError


class TaskExecutionError(RuntimeError):
    """Raised when execution is re-entered or its boundary is violated."""


Handler = Callable[[Mapping[str, FrozenValue]], object]


class TaskExecutor:
    def __init__(self, manager: TaskManager, scheduler: TaskScheduler, handlers: Mapping[str, Handler] | None = None) -> None:
        if not isinstance(manager, TaskManager) or not isinstance(scheduler, TaskScheduler):
            raise TypeError("manager and scheduler must be Task System instances")
        self._manager = manager
        self._scheduler = scheduler
        self._handlers: dict[str, Handler] = {}
        self._lock = RLock()
        self._running_thread: int | None = None
        for operation, handler in (handlers or {}).items():
            self.register(operation, handler)

    def register(self, operation: str, handler: Handler) -> None:
        if type(operation) is not str or not operation or operation != operation.strip() or not callable(handler):
            raise TaskValidationError("invalid handler registration")
        with self._lock:
            if operation in self._handlers:
                raise TaskValidationError("duplicate handler registration")
            self._handlers[operation] = handler

    def run_next(self) -> TaskSnapshot | None:
        with self._lock:
            if self._running_thread == get_ident():
                raise TaskExecutionError("task execution is not reentrant")
            task = self._scheduler.claim_next()
            if task is None:
                return None
            self._running_thread = get_ident()
            try:
                handler = self._handlers.get(task.operation)
                if handler is None:
                    return self._manager.fail(task.task_id, "UnregisteredOperation")
                try:
                    result = handler(task.payload)
                    return self._manager.complete(task.task_id, result)
                except BaseException as error:
                    self._manager.fail(task.task_id, type(error).__name__)
                    if isinstance(error, Exception):
                        return self._manager.get(task.task_id)
                    raise
            finally:
                self._running_thread = None
