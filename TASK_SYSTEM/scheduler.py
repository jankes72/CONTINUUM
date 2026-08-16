"""Deterministic local task scheduling."""

from __future__ import annotations

from .task_manager import TaskManager, TaskSnapshot, TaskStatus


class TaskScheduler:
    def __init__(self, manager: TaskManager) -> None:
        if not isinstance(manager, TaskManager):
            raise TypeError("manager must be TaskManager")
        self._manager = manager

    def next_task(self) -> TaskSnapshot | None:
        if any(task.status is TaskStatus.RUNNING for task in self._manager.snapshots()):
            return None
        waiting = self._manager._waiting()
        return self._manager.get(waiting[0].task_id) if waiting else None

    def claim_next(self) -> TaskSnapshot | None:
        return self._manager._claim_next()
