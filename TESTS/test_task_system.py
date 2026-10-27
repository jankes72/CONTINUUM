"""Acceptance tests for the bounded Stage 7 local Task System."""

from __future__ import annotations

import unittest

from TASK_SYSTEM.executor import TaskExecutionError, TaskExecutor
from TASK_SYSTEM.scheduler import TaskScheduler
from TASK_SYSTEM.task_manager import (
    InvalidTaskTransitionError,
    TaskManager,
    TaskPriority,
    TaskStatus,
    TaskValidationError,
)


class TaskManagerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manager = TaskManager()

    def test_id_lifecycle_and_defensive_payload(self) -> None:
        source = {"nested": ["value"]}
        task = self.manager.create("write report", "report", source)
        source["nested"].append("changed")
        self.assertEqual("task-000001", task.task_id)
        self.assertEqual(TaskStatus.CREATED, task.status)
        self.assertEqual(("value",), task.payload["nested"])
        with self.assertRaises(TypeError):
            task.payload["new"] = "no"  # type: ignore[index]
        waiting = self.manager.enqueue(task.task_id)
        self.assertEqual(TaskStatus.WAITING, waiting.status)
        running = self.manager.start(task.task_id)
        self.assertEqual(TaskStatus.RUNNING, running.status)
        completed = self.manager.complete(task.task_id, {"ok": True})
        self.assertEqual(TaskStatus.COMPLETED, completed.status)
        self.assertEqual(True, completed.result["ok"])

    def test_invalid_values_and_transitions_do_not_mutate(self) -> None:
        with self.assertRaises(TaskValidationError):
            self.manager.create(" bad", "op", {})
        with self.assertRaises(TaskValidationError):
            self.manager.create("good", "op", {1: "bad"})  # type: ignore[dict-item]
        task = self.manager.create("good", "op", {})
        with self.assertRaises(InvalidTaskTransitionError):
            self.manager.complete(task.task_id, "no")
        self.assertEqual(TaskStatus.CREATED, self.manager.get(task.task_id).status)
        self.manager.enqueue(task.task_id)
        self.manager.block(task.task_id, "NeedsReview")
        self.assertEqual(TaskStatus.BLOCKED, self.manager.get(task.task_id).status)
        self.assertEqual(TaskStatus.CANCELLED, self.manager.cancel(task.task_id).status)
        with self.assertRaises(InvalidTaskTransitionError):
            self.manager.enqueue(task.task_id)

    def test_only_one_task_can_run(self) -> None:
        first = self.manager.create("first", "op", {})
        second = self.manager.create("second", "op", {})
        self.manager.enqueue(first.task_id)
        self.manager.enqueue(second.task_id)
        self.manager.start(first.task_id)
        with self.assertRaises(InvalidTaskTransitionError):
            self.manager.start(second.task_id)


class SchedulingAndExecutionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manager = TaskManager()
        self.scheduler = TaskScheduler(self.manager)

    def _queued(self, title: str, priority: TaskPriority = TaskPriority.NORMAL, operation: str = "ok") -> str:
        task = self.manager.create(title, operation, {}, priority)
        self.manager.enqueue(task.task_id)
        return task.task_id

    def test_priority_then_fifo_and_empty_queue(self) -> None:
        self.assertIsNone(self.scheduler.next_task())
        low = self._queued("low", TaskPriority.LOW)
        first_high = self._queued("high one", TaskPriority.HIGH)
        second_high = self._queued("high two", TaskPriority.HIGH)
        self.assertEqual(first_high, self.scheduler.next_task().task_id)  # type: ignore[union-attr]
        running = self.scheduler.claim_next()
        self.assertEqual(first_high, running.task_id)  # type: ignore[union-attr]
        self.assertIsNone(self.scheduler.next_task())
        self.manager.complete(first_high)
        self.assertEqual(second_high, self.scheduler.next_task().task_id)  # type: ignore[union-attr]
        self.manager.start(second_high)
        self.manager.complete(second_high)
        self.assertEqual(low, self.scheduler.next_task().task_id)  # type: ignore[union-attr]

    def test_executor_success_missing_handler_and_exception(self) -> None:
        self._queued("good", operation="echo")
        self._queued("missing", operation="unknown")
        self._queued("bad", operation="boom")
        executor = TaskExecutor(self.manager, self.scheduler, {"echo": lambda payload: {"value": 1}, "boom": lambda payload: (_ for _ in ()).throw(ValueError("secret"))})
        self.assertEqual(TaskStatus.COMPLETED, executor.run_next().status)  # type: ignore[union-attr]
        missing = executor.run_next()
        self.assertEqual((TaskStatus.FAILED, "UnregisteredOperation"), (missing.status, missing.error_type))  # type: ignore[union-attr]
        failed = executor.run_next()
        self.assertEqual((TaskStatus.FAILED, "ValueError"), (failed.status, failed.error_type))  # type: ignore[union-attr]

    def test_executor_invalid_handler_result_fails_without_sticking_running(self) -> None:
        task_id = self._queued("unsafe result", operation="unsafe")
        executor = TaskExecutor(self.manager, self.scheduler, {"unsafe": lambda payload: object()})
        result = executor.run_next()
        self.assertEqual((TaskStatus.FAILED, "TaskValidationError"), (result.status, result.error_type))  # type: ignore[union-attr]
        self.assertEqual(TaskStatus.FAILED, self.manager.get(task_id).status)

    def test_executor_base_exception_and_reentrancy_are_safe(self) -> None:
        self._queued("interrupt", operation="interrupt")
        executor = TaskExecutor(self.manager, self.scheduler, {"interrupt": lambda payload: (_ for _ in ()).throw(KeyboardInterrupt())})
        with self.assertRaises(KeyboardInterrupt):
            executor.run_next()
        self.assertEqual("KeyboardInterrupt", self.manager.snapshots()[0].error_type)

        self._queued("nested", operation="nested")
        nested_executor = TaskExecutor(self.manager, self.scheduler)
        nested_executor.register("nested", lambda payload: nested_executor.run_next())
        result = nested_executor.run_next()
        self.assertEqual((TaskStatus.FAILED, "TaskExecutionError"), (result.status, result.error_type))  # type: ignore[union-attr]
        with self.assertRaises(TaskValidationError):
            nested_executor.register("nested", lambda payload: None)


if __name__ == "__main__":
    unittest.main()
