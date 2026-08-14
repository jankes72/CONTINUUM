"""Contract tests for Stage 1 minimal Core runtime."""

from __future__ import annotations

import ast
import json
import logging
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from CORE.lifecycle import (
    InvalidLifecycleTransition,
    LifecycleManager,
    LifecycleState,
)
from CORE.runtime import (
    ModuleInitializationError,
    ModuleRegistrationError,
    Runtime,
    RuntimeModule,
    RuntimeOperationError,
    RuntimeSettings,
    RuntimeSettingsError,
    RuntimeShutdownError,
    RuntimeStartError,
)
from CORE.state_manager import (
    DuplicateModuleError,
    InvalidModuleNameError,
    ModuleState,
    RuntimeSnapshot,
    StateManager,
    UnknownModuleError,
)
from CORE.system_core import SystemCore


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BUILD_STATE = PROJECT_ROOT / "RUNTIME/current_build_state.json"
VALID_CONFIG = {
    "mode": "bootstrap",
    "allow_unimplemented_services": False,
    "state_path": "RUNTIME/current_build_state.json",
    "log_level": "INFO",
}


def settings() -> RuntimeSettings:
    return RuntimeSettings("bootstrap", False, "INFO", "RUNTIME/current_build_state.json")


class EventModule:
    def __init__(self, name: str, events: list[str] | None = None, *,
                 initialize_error: Exception | None = None,
                 start_error: Exception | None = None,
                 stop_errors: list[Exception | None] | None = None,
                 initialize_result: object = None, start_result: object = None,
                 stop_results: list[object] | None = None) -> None:
        self.name = name
        self.events = events if events is not None else []
        self.initialize_error = initialize_error
        self.start_error = start_error
        self.stop_errors = list(stop_errors or [])
        self.initialize_result = initialize_result
        self.start_result = start_result
        self.stop_results = list(stop_results or [])
        self.contexts: list[object] = []

    def initialize(self, context: object) -> object:
        self.events.append(f"initialize:{self.name}")
        self.contexts.append(context)
        if self.initialize_error is not None:
            raise self.initialize_error
        return self.initialize_result

    def start(self) -> object:
        self.events.append(f"start:{self.name}")
        if self.start_error is not None:
            raise self.start_error
        return self.start_result

    def stop(self) -> object:
        self.events.append(f"stop:{self.name}")
        if self.stop_errors:
            error = self.stop_errors.pop(0)
            if error is not None:
                raise error
        if self.stop_results:
            return self.stop_results.pop(0)
        return None


class LifecycleTests(unittest.TestCase):
    ALLOWED = {
        LifecycleState.CREATED: {LifecycleState.INITIALIZING, LifecycleState.STOPPING},
        LifecycleState.INITIALIZING: {LifecycleState.READY, LifecycleState.ERROR},
        LifecycleState.READY: {LifecycleState.RUNNING, LifecycleState.STOPPING, LifecycleState.ERROR},
        LifecycleState.RUNNING: {LifecycleState.PAUSED, LifecycleState.STOPPING, LifecycleState.ERROR},
        LifecycleState.PAUSED: {LifecycleState.RUNNING, LifecycleState.STOPPING, LifecycleState.ERROR},
        LifecycleState.STOPPING: {LifecycleState.STOPPED, LifecycleState.ERROR},
        LifecycleState.ERROR: {LifecycleState.STOPPING},
        LifecycleState.STOPPED: set(),
    }

    def test_complete_transition_matrix_and_generation(self) -> None:
        for source in LifecycleState:
            for target in LifecycleState:
                with self.subTest(source=source, target=target):
                    manager = LifecycleManager(source)
                    before = manager.observe()
                    expected = target in self.ALLOWED[source]
                    self.assertIs(expected, manager.can_transition(target))
                    if expected:
                        after = manager.transition(target)
                        self.assertEqual(target, after)
                        self.assertEqual(1, manager.generation)
                    else:
                        with self.assertRaises(InvalidLifecycleTransition) as caught:
                            manager.transition(target)
                        self.assertEqual(source, caught.exception.source)
                        self.assertEqual(target, caught.exception.target)
                        self.assertEqual(before, manager.observe())

    def test_observe_is_atomic_under_bounded_concurrency(self) -> None:
        manager = LifecycleManager()
        route = [LifecycleState.INITIALIZING, LifecycleState.READY,
                 LifecycleState.RUNNING, LifecycleState.PAUSED,
                 LifecycleState.RUNNING, LifecycleState.STOPPING,
                 LifecycleState.STOPPED]
        observed: list[tuple[LifecycleState, int]] = []
        done = threading.Event()

        def writer() -> None:
            for state in route:
                manager.transition(state)
            done.set()

        def reader() -> None:
            while True:
                item = manager.observe()
                observed.append((item.state, item.generation))
                if done.is_set():
                    return

        readers = [threading.Thread(target=reader) for _ in range(4)]
        writer = threading.Thread(target=writer)
        for thread in readers + [writer]:
            thread.start()
        for thread in readers + [writer]:
            thread.join(2)
            self.assertFalse(thread.is_alive(), "bounded lifecycle concurrency deadlocked")
        route_by_generation = {0: LifecycleState.CREATED, **{i + 1: value for i, value in enumerate(route)}}
        self.assertTrue(observed)
        self.assertTrue(all(route_by_generation[generation] is state for state, generation in observed))


class StateManagerTests(unittest.TestCase):
    def test_effective_mutations_and_snapshot_copy(self) -> None:
        manager = StateManager(LifecycleManager())
        initial = manager.snapshot()
        manager.register_module("alpha")
        registered = manager.snapshot()
        self.assertEqual(initial.generation + 1, registered.generation)
        self.assertFalse(manager.set_module_state("alpha", ModuleState.REGISTERED))
        self.assertFalse(manager.clear_error())
        self.assertTrue(manager.record_error("safe error"))
        self.assertFalse(manager.record_error("safe error"))
        self.assertTrue(manager.set_module_state("alpha", ModuleState.READY))
        changed = manager.snapshot()
        self.assertEqual(registered.generation + 2, changed.generation)
        lifecycle = LifecycleManager()
        composite = StateManager(lifecycle)
        before_transition = composite.snapshot()
        lifecycle.transition(LifecycleState.INITIALIZING)
        self.assertEqual(before_transition.generation + 1, composite.snapshot().generation)
        self.assertEqual(ModuleState.REGISTERED, registered.modules["alpha"])
        self.assertIsNot(changed.modules, manager.snapshot().modules)
        with self.assertRaises(TypeError):
            changed.modules["alpha"] = ModuleState.ERROR  # type: ignore[index]

    def test_name_duplicate_and_unknown_validation(self) -> None:
        manager = StateManager(LifecycleManager())
        for invalid in (None, "", " alpha ", 3):
            with self.subTest(invalid=invalid), self.assertRaises(InvalidModuleNameError):
                manager.register_module(invalid)  # type: ignore[arg-type]
        manager.register_module("alpha")
        with self.assertRaises(DuplicateModuleError):
            manager.register_module("alpha")
        with self.assertRaises(UnknownModuleError):
            manager.set_module_state("missing", ModuleState.ERROR)


class SettingsTests(unittest.TestCase):
    def write(self, value: object, directory: str) -> Path:
        path = Path(directory) / "runtime.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def test_accepts_exact_bootstrap_schema(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            loaded = RuntimeSettings.from_bootstrap_json(self.write(VALID_CONFIG, directory))
        self.assertEqual("bootstrap", loaded.mode)
        self.assertIs(loaded.allow_unimplemented_services, False)
        self.assertEqual("INFO", loaded.log_level)
        self.assertEqual("RUNTIME/current_build_state.json", loaded.build_control_state_path)

    def test_all_standard_levels_are_accepted_and_environment_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"CONTINUUM_MODE": "production"}):
            for level in ("CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG", "NOTSET"):
                value = dict(VALID_CONFIG, log_level=level)
                with self.subTest(level=level):
                    self.assertEqual(level, RuntimeSettings.from_bootstrap_json(self.write(value, directory)).log_level)

    def test_rejects_missing_unknown_wrong_type_and_invalid_values(self) -> None:
        mutations = []
        missing = dict(VALID_CONFIG); missing.pop("mode"); mutations.append(missing)
        unknown = dict(VALID_CONFIG, extra=True); mutations.append(unknown)
        for key, bad in (("mode", "production"), ("mode", 1),
                         ("allow_unimplemented_services", True),
                         ("allow_unimplemented_services", 0),
                         ("state_path", "other.json"), ("state_path", None),
                         ("log_level", "TRACE"), ("log_level", 20)):
            value = dict(VALID_CONFIG); value[key] = bad; mutations.append(value)
        mutations.extend(([], None, "object"))
        with tempfile.TemporaryDirectory() as directory:
            for index, value in enumerate(mutations):
                with self.subTest(index=index), self.assertRaises(RuntimeSettingsError):
                    RuntimeSettings.from_bootstrap_json(self.write(value, directory))

    def test_rejects_invalid_json_and_missing_file_with_chaining(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            invalid = Path(directory) / "bad.json"
            invalid.write_text("{", encoding="utf-8")
            for path in (invalid, Path(directory) / "missing.json"):
                with self.subTest(path=path), self.assertRaises(RuntimeSettingsError) as caught:
                    RuntimeSettings.from_bootstrap_json(path)
                self.assertEqual(path, caught.exception.path)
                self.assertIsNotNone(caught.exception.__cause__)


class RegistrationTests(unittest.TestCase):
    class Counted:
        def __init__(self, name: str) -> None:
            self._name = name
            self.accesses = {key: 0 for key in ("name", "initialize", "start", "stop")}

        @property
        def name(self):
            self.accesses["name"] += 1
            return self._name

        def _get(self, key: str, function):
            self.accesses[key] += 1
            return function

        @property
        def initialize(self): return self._get("initialize", lambda context: None)
        @property
        def start(self): return self._get("start", lambda: None)
        @property
        def stop(self): return self._get("stop", lambda: None)

    def test_descriptors_are_read_once_and_cached(self) -> None:
        module = self.Counted("alpha")
        runtime = Runtime(settings(), modules=[module])
        runtime.start(); runtime.shutdown()
        self.assertEqual({key: 1 for key in module.accesses}, module.accesses)

    def test_runtime_module_protocol_is_runtime_checkable(self) -> None:
        self.assertIsInstance(EventModule("alpha"), RuntimeModule)

    def test_iterable_is_materialized_once(self) -> None:
        count = 0
        def source():
            nonlocal count
            count += 1
            yield EventModule("alpha")
        Runtime(settings(), modules=source())
        self.assertEqual(1, count)

    def test_constructor_validation_is_all_or_none_and_safe(self) -> None:
        first = self.Counted("first")
        duplicate = self.Counted("first")
        with self.assertRaises(ModuleRegistrationError) as caught:
            Runtime(settings(), modules=[first, duplicate])
        self.assertEqual("first", caught.exception.module_name)
        self.assertNotIn("object at", str(caught.exception))

    def test_descriptor_failure_is_wrapped_without_repr(self) -> None:
        class Dangerous:
            name = "danger"
            def __repr__(self): raise AssertionError("repr must not run")
            @property
            def initialize(self): raise LookupError("secret")
        with self.assertRaises(ModuleRegistrationError) as caught:
            Runtime(settings(), modules=[Dangerous()])
        self.assertIsInstance(caught.exception.__cause__, LookupError)
        self.assertNotIn("secret", str(caught.exception))

    def test_dynamic_registration_is_created_only(self) -> None:
        runtime = Runtime(settings())
        runtime.register_module(EventModule("alpha"))
        runtime.initialize()
        with self.assertRaises(RuntimeOperationError):
            runtime.register_module(EventModule("beta"))


class RuntimeSuccessTests(unittest.TestCase):
    def test_initialize_start_shutdown_order_context_and_noops(self) -> None:
        events: list[str] = []
        modules = [EventModule(name, events) for name in ("a", "b", "c")]
        runtime = Runtime(settings(), modules=modules)
        initialized = runtime.initialize()
        initialized_noop = runtime.initialize()
        self.assertIsInstance(initialized, RuntimeSnapshot)
        self.assertEqual(LifecycleState.READY, initialized.lifecycle)
        self.assertEqual({name: ModuleState.READY for name in ("a", "b", "c")}, dict(initialized.modules))
        self.assertGreater(initialized.generation, 0)
        self.assertEqual(initialized, initialized_noop)
        self.assertIsNot(initialized, initialized_noop)
        self.assertEqual(["initialize:a", "initialize:b", "initialize:c"], events)
        self.assertIs(modules[0].contexts[0], modules[1].contexts[0])
        started = runtime.start()
        started_noop = runtime.start()
        initialize_running_noop = runtime.initialize()
        self.assertEqual(LifecycleState.RUNNING, started.lifecycle)
        self.assertEqual({name: ModuleState.RUNNING for name in ("a", "b", "c")}, dict(started.modules))
        self.assertGreater(started.generation, initialized.generation)
        self.assertEqual(started, started_noop)
        self.assertEqual(started, initialize_running_noop)
        self.assertIsNot(started, started_noop)
        stopped = runtime.shutdown()
        stopped_noop = runtime.shutdown()
        self.assertEqual(LifecycleState.STOPPED, stopped.lifecycle)
        self.assertEqual({name: ModuleState.STOPPED for name in ("a", "b", "c")}, dict(stopped.modules))
        self.assertGreater(stopped.generation, started.generation)
        self.assertEqual(stopped, stopped_noop)
        self.assertIsNot(stopped, stopped_noop)
        self.assertEqual([
            "initialize:a", "initialize:b", "initialize:c",
            "start:a", "start:b", "start:c",
            "stop:c", "stop:b", "stop:a",
        ], events)
        self.assertEqual(LifecycleState.STOPPED, runtime.state)
        self.assertEqual({name: ModuleState.STOPPED for name in ("a", "b", "c")}, dict(runtime.snapshot().modules))

    def test_start_auto_initializes_and_created_shutdown(self) -> None:
        events: list[str] = []
        runtime = Runtime(settings(), modules=[EventModule("a", events)])
        runtime.start()
        self.assertEqual(["initialize:a", "start:a"], events)
        empty = Runtime(settings())
        empty.shutdown()
        self.assertEqual(LifecycleState.STOPPED, empty.state)

    def test_restart_after_stopped_is_rejected(self) -> None:
        runtime = Runtime(settings()); runtime.shutdown()
        for operation in (runtime.initialize, runtime.start):
            with self.subTest(operation=operation.__name__), self.assertRaises(RuntimeOperationError):
                operation()

    def test_paused_seam_initialize_noop_start_rejected_and_shutdown(self) -> None:
        lifecycle = LifecycleManager()
        module = EventModule("a")
        runtime = Runtime(settings(), modules=[module], lifecycle=lifecycle)
        runtime.start()
        lifecycle.transition(LifecycleState.PAUSED)
        before = list(module.events)
        before_snapshot = runtime.snapshot()
        runtime.initialize()
        with self.assertRaises(RuntimeOperationError) as caught:
            runtime.start()
        self.assertEqual("start", caught.exception.operation)
        self.assertEqual(LifecycleState.PAUSED, caught.exception.state)
        self.assertEqual(before, module.events)
        self.assertEqual(before_snapshot, runtime.snapshot())
        self.assertEqual(LifecycleState.PAUSED, runtime.state)
        runtime.shutdown()
        self.assertEqual(LifecycleState.STOPPED, runtime.state)

    def test_context_and_snapshot_are_frozen_slotted_values(self) -> None:
        module = EventModule("a")
        runtime = Runtime(settings(), modules=[module]); runtime.initialize()
        context = module.contexts[0]
        snapshot = runtime.snapshot()
        self.assertFalse(hasattr(context, "__dict__"))
        self.assertFalse(hasattr(snapshot, "__dict__"))
        with self.assertRaises((AttributeError, TypeError)):
            context.settings = settings()  # type: ignore[misc]
        with self.assertRaises((AttributeError, TypeError)):
            snapshot.lifecycle = LifecycleState.ERROR  # type: ignore[misc]

    def test_in_progress_operations_are_rejected(self) -> None:
        for state in (LifecycleState.INITIALIZING, LifecycleState.STOPPING):
            lifecycle = LifecycleManager(state)
            # Runtime requires a fresh seam, so drive it only after construction.
            fresh = LifecycleManager(); runtime = Runtime(settings(), lifecycle=fresh)
            if state is LifecycleState.INITIALIZING:
                fresh.transition(state)
            else:
                fresh.transition(state)
            for operation in (runtime.initialize, runtime.start, runtime.shutdown):
                with self.subTest(state=state, operation=operation.__name__), self.assertRaises(RuntimeOperationError):
                    operation()


class RuntimeFailureTests(unittest.TestCase):
    def test_reentrant_initialize_and_start_are_wrapped_and_cleanup_once(self) -> None:
        for hook in ("initialize", "start"):
            events: list[str] = []
            holder: dict[str, Runtime] = {}

            class Reentrant(EventModule):
                def initialize(self, context: object) -> None:
                    super().initialize(context)
                    if hook == "initialize":
                        holder["runtime"].shutdown()

                def start(self) -> None:
                    super().start()
                    if hook == "start":
                        holder["runtime"].initialize()

            module = Reentrant("a", events)
            runtime = Runtime(settings(), modules=[module]); holder["runtime"] = runtime
            expected = ModuleInitializationError if hook == "initialize" else RuntimeStartError
            with self.subTest(hook=hook), self.assertRaises(expected) as caught:
                runtime.start()
            self.assertIsInstance(caught.exception.cause, RuntimeOperationError)
            self.assertEqual(1, events.count("stop:a"))
            runtime.shutdown()
            self.assertEqual(1, events.count("stop:a"))

    def test_reentrant_shutdown_is_pending_and_retry_does_not_corrupt_tracking(self) -> None:
        events: list[str] = []
        holder: dict[str, Runtime] = {}

        class ReentrantStop(EventModule):
            calls = 0
            def stop(self) -> None:
                super().stop(); self.calls += 1
                if self.calls == 1:
                    holder["runtime"].register_module(EventModule("late"))

        module = ReentrantStop("a", events)
        runtime = Runtime(settings(), modules=[module]); holder["runtime"] = runtime
        runtime.start()
        with self.assertRaises(RuntimeShutdownError) as caught:
            runtime.shutdown()
        self.assertIsInstance(caught.exception.errors[0][1], RuntimeOperationError)
        runtime.shutdown(); runtime.shutdown()
        self.assertEqual(2, events.count("stop:a"))
        self.assertEqual(ModuleState.STOPPED, runtime.snapshot().modules["a"])

    def test_non_none_initialize_and_start_results_are_failures_with_cleanup(self) -> None:
        for hook in ("initialize", "start"):
            events: list[str] = []
            kwargs = {f"{hook}_result": object()}
            module = EventModule("a", events, **kwargs)
            runtime = Runtime(settings(), modules=[module])
            expected = ModuleInitializationError if hook == "initialize" else RuntimeStartError
            operation = runtime.initialize if hook == "initialize" else runtime.start
            with self.subTest(hook=hook), self.assertRaises(expected) as caught:
                operation()
            self.assertIsInstance(caught.exception.cause, TypeError)
            self.assertEqual(1, events.count("stop:a"))

    def test_non_none_stop_result_is_aggregated_pending_and_retried(self) -> None:
        events: list[str] = []
        runtime = Runtime(settings(), modules=[EventModule("a", events, stop_results=[object(), None])])
        runtime.start()
        with self.assertRaises(RuntimeShutdownError) as caught:
            runtime.shutdown()
        self.assertIsInstance(caught.exception.errors[0][1], TypeError)
        runtime.shutdown(); runtime.shutdown()
        self.assertEqual(2, events.count("stop:a"))
    def test_initialize_failure_every_position_includes_failing_module_cleanup(self) -> None:
        for failure_index in range(3):
            events: list[str] = []
            cause = ValueError("primary")
            modules = [EventModule(str(i), events, initialize_error=cause if i == failure_index else None) for i in range(3)]
            runtime = Runtime(settings(), modules=modules)
            with self.subTest(position=failure_index), self.assertRaises(ModuleInitializationError) as caught:
                runtime.initialize()
            self.assertIs(cause, caught.exception.cause)
            self.assertIs(cause, caught.exception.__cause__)
            expected_stops = [f"stop:{i}" for i in reversed(range(failure_index + 1))]
            self.assertEqual(expected_stops, [event for event in events if event.startswith("stop:")])
            self.assertEqual(LifecycleState.ERROR, runtime.state)

    def test_start_failure_every_position_cleans_all_initialized_reverse(self) -> None:
        for failure_index in range(3):
            events: list[str] = []
            cause = ValueError("primary")
            modules = [EventModule(str(i), events, start_error=cause if i == failure_index else None) for i in range(3)]
            runtime = Runtime(settings(), modules=modules)
            with self.subTest(position=failure_index), self.assertRaises(RuntimeStartError) as caught:
                runtime.start()
            self.assertIs(cause, caught.exception.cause)
            self.assertEqual(["stop:2", "stop:1", "stop:0"], [e for e in events if e.startswith("stop:")])

    def test_primary_failure_aggregates_cleanup_in_reverse_order(self) -> None:
        primary = ValueError("primary")
        stop_b = LookupError("b")
        stop_a = OSError("a")
        modules = [EventModule("a", stop_errors=[stop_a]),
                   EventModule("b", initialize_error=primary, stop_errors=[stop_b])]
        runtime = Runtime(settings(), modules=modules)
        with self.assertRaises(ModuleInitializationError) as caught:
            runtime.initialize()
        self.assertIs(primary, caught.exception.cause)
        self.assertEqual(("b", "a"), tuple(name for name, _ in caught.exception.cleanup_errors))
        self.assertIs(stop_b, caught.exception.cleanup_errors[0][1])
        self.assertIs(stop_a, caught.exception.cleanup_errors[1][1])

    def test_error_retry_only_failed_cleanup_and_never_double_stops(self) -> None:
        events: list[str] = []
        transient = OSError("transient")
        modules = [EventModule("a", events), EventModule("b", events, start_error=ValueError("start"), stop_errors=[transient, None])]
        runtime = Runtime(settings(), modules=modules)
        with self.assertRaises(RuntimeStartError): runtime.start()
        self.assertEqual(["stop:b", "stop:a"], [e for e in events if e.startswith("stop:")])
        runtime.shutdown()
        self.assertEqual(["stop:b", "stop:a", "stop:b"], [e for e in events if e.startswith("stop:")])
        runtime.shutdown()
        self.assertEqual(2, sum(event == "stop:b" for event in events))
        self.assertEqual(1, sum(event == "stop:a" for event in events))

    def test_shutdown_is_best_effort_reverse_and_aggregates(self) -> None:
        events: list[str] = []
        errors = {"a": OSError("a"), "c": LookupError("c")}
        modules = [EventModule(name, events, stop_errors=[errors.get(name)]) for name in ("a", "b", "c")]
        runtime = Runtime(settings(), modules=modules); runtime.start()
        with self.assertRaises(RuntimeShutdownError) as caught:
            runtime.shutdown()
        self.assertEqual(["stop:c", "stop:b", "stop:a"], [e for e in events if e.startswith("stop:")])
        self.assertEqual(("c", "a"), tuple(name for name, _ in caught.exception.errors))
        self.assertEqual(LifecycleState.ERROR, runtime.state)


class FacadeBoundaryAndSafetyTests(unittest.TestCase):
    def test_facade_delegates_and_default_path_is_cwd_independent(self) -> None:
        previous = Path.cwd()
        module = EventModule("a")
        with tempfile.TemporaryDirectory() as directory:
            os.chdir(directory)
            try:
                core = SystemCore.from_bootstrap_config(modules=[module])
            finally:
                os.chdir(previous)
        initialized = core.initialize()
        initialized_noop = core.initialize()
        started = core.start()
        started_noop = core.start()
        initialize_running_noop = core.initialize()
        snapshot = core.snapshot()
        stopped = core.shutdown()
        stopped_noop = core.shutdown()
        self.assertIsInstance(initialized, RuntimeSnapshot)
        self.assertEqual(LifecycleState.READY, initialized.lifecycle)
        self.assertEqual(ModuleState.READY, initialized.modules["a"])
        self.assertEqual(initialized.generation, initialized_noop.generation)
        self.assertIsNot(initialized, initialized_noop)
        self.assertIsInstance(started, RuntimeSnapshot)
        self.assertEqual(LifecycleState.RUNNING, started.lifecycle)
        self.assertEqual(ModuleState.RUNNING, started.modules["a"])
        self.assertGreater(started.generation, initialized.generation)
        self.assertEqual(started.generation, started_noop.generation)
        self.assertEqual(started.generation, initialize_running_noop.generation)
        self.assertIsNot(started, started_noop)
        self.assertIsInstance(stopped, RuntimeSnapshot)
        self.assertEqual(LifecycleState.STOPPED, stopped.lifecycle)
        self.assertEqual(ModuleState.STOPPED, stopped.modules["a"])
        self.assertGreater(stopped.generation, started.generation)
        self.assertEqual(stopped.generation, stopped_noop.generation)
        self.assertIsNot(stopped, stopped_noop)
        self.assertEqual(ModuleState.RUNNING, snapshot.modules["a"])
        self.assertEqual(LifecycleState.STOPPED, core.state)

    def test_actual_bootstrap_empty_runtime_returns_running_then_stopped_snapshots(self) -> None:
        core = SystemCore.from_bootstrap_config()
        running = core.start()
        stopped = core.shutdown()
        self.assertIsInstance(running, RuntimeSnapshot)
        self.assertEqual(LifecycleState.RUNNING, running.lifecycle)
        self.assertEqual({}, dict(running.modules))
        self.assertGreater(running.generation, 0)
        self.assertIsInstance(stopped, RuntimeSnapshot)
        self.assertEqual(LifecycleState.STOPPED, stopped.lifecycle)
        self.assertEqual({}, dict(stopped.modules))
        self.assertGreater(stopped.generation, running.generation)

    def test_facade_register_delegates(self) -> None:
        core = SystemCore(Runtime(settings()))
        core.register_module(EventModule("registered"))
        self.assertEqual(ModuleState.REGISTERED, core.snapshot().modules["registered"])

    def test_facade_does_not_translate_runtime_exception(self) -> None:
        cause = ValueError("failure")
        core = SystemCore(Runtime(settings(), modules=[EventModule("a", initialize_error=cause)]))
        with self.assertRaises(ModuleInitializationError) as caught:
            core.initialize()
        self.assertIs(cause, caught.exception.cause)

    def test_logging_does_not_configure_root_or_render_arbitrary_exception(self) -> None:
        class DangerousError(Exception):
            def __str__(self): raise AssertionError("exception string must not be rendered")
            def __repr__(self): raise AssertionError("exception repr must not be rendered")
        root = logging.getLogger()
        before = (root.level, tuple(root.handlers))
        logger = logging.getLogger("continuum.contract.test")
        logger.handlers.clear(); logger.propagate = False
        runtime = Runtime(settings(), modules=[EventModule("a", initialize_error=DangerousError())], logger=logger)
        with self.assertRaises(ModuleInitializationError): runtime.initialize()
        self.assertEqual(before, (root.level, tuple(root.handlers)))
        self.assertEqual([], logger.handlers)

    def test_logging_emits_safe_structured_levels_and_only_approved_extra_keys(self) -> None:
        records: list[logging.LogRecord] = []

        class Capture(logging.Handler):
            def emit(self, record: logging.LogRecord) -> None:
                records.append(record)

        logger = logging.getLogger("continuum.contract.capture")
        logger.handlers.clear(); logger.propagate = False; logger.addHandler(Capture())
        debug_settings = RuntimeSettings("bootstrap", False, "DEBUG", "RUNTIME/current_build_state.json")
        runtime = Runtime(debug_settings, modules=[EventModule("a")], logger=logger)
        runtime.start(); runtime.start(); runtime.initialize(); runtime.shutdown(); runtime.shutdown()
        failing = Runtime(debug_settings, modules=[EventModule("bad", initialize_error=ValueError("secret"))], logger=logger)
        with self.assertRaises(ModuleInitializationError):
            failing.initialize()
        events = {getattr(record, "event") for record in records}
        self.assertIn("lifecycle_transition", events)
        self.assertIn("module_initialized", events)
        self.assertIn("module_started", events)
        self.assertIn("module_stopped", events)
        self.assertIn("operation_noop", events)
        self.assertIn("module_initialization_failed", events)
        self.assertTrue(any(record.levelno == logging.DEBUG and record.event == "operation_noop" for record in records))
        self.assertTrue(any(record.levelno == logging.ERROR and record.event == "module_initialization_failed" for record in records))
        standard = set(logging.makeLogRecord({}).__dict__)
        allowed = {"event", "operation", "source", "target", "module",
                   "exception_type", "generation"}
        transition = next(record for record in records if record.event == "lifecycle_transition")
        self.assertEqual("CREATED", transition.source)
        self.assertEqual("INITIALIZING", transition.target)
        module_record = next(record for record in records if record.event == "module_initialized")
        self.assertEqual("a", module_record.module)
        for record in records:
            self.assertFalse(hasattr(record, "source_state"))
            self.assertFalse(hasattr(record, "target_state"))
            self.assertFalse(hasattr(record, "module_name"))
        for record in records:
            custom = set(record.__dict__) - standard
            self.assertLessEqual(custom, allowed)
            self.assertNotIn("secret", record.getMessage())

    def test_build_control_bytes_unchanged_and_no_future_imports(self) -> None:
        before = BUILD_STATE.read_bytes()
        runtime = Runtime(settings(), modules=[EventModule("a")])
        runtime.start(); runtime.shutdown()
        self.assertEqual(before, BUILD_STATE.read_bytes())
        forbidden = {"MESSAGE_SYSTEM", "AGENT_SYSTEM", "TASK_SYSTEM", "MEMORY_SYSTEM",
                     "KNOWLEDGE_SYSTEM", "DATABASE", "API", "WORKFLOW_ENGINE",
                     "MODEL_SYSTEM", "SECURITY", "EVOLUTION_ENGINE"}
        for path in (PROJECT_ROOT / "CORE").glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            imported = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import): imported.update(alias.name.split(".")[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module: imported.add(node.module.split(".")[0])
            self.assertFalse(imported & forbidden, f"future import in {path.name}")

    def test_snapshot_concurrency_is_bounded_and_deadlock_free(self) -> None:
        runtime = Runtime(settings(), modules=[EventModule("a")])
        failures: list[BaseException] = []
        barrier = threading.Barrier(5)
        def reader() -> None:
            try:
                barrier.wait()
                for _ in range(500): runtime.snapshot()
            except BaseException as error: failures.append(error)
        threads = [threading.Thread(target=reader) for _ in range(4)]
        for thread in threads: thread.start()
        barrier.wait(); runtime.start(); runtime.shutdown()
        for thread in threads:
            thread.join(3)
            self.assertFalse(thread.is_alive(), "runtime snapshot deadlocked")
        self.assertEqual([], failures)


if __name__ == "__main__":
    unittest.main()
