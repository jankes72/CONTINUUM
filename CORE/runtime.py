"""Synchronous minimal runtime with deterministic cleanup semantics."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from threading import RLock
from typing import Callable, Iterable, Protocol, runtime_checkable

from .lifecycle import LifecycleManager, LifecycleState
from .state_manager import ModuleState, RuntimeSnapshot, StateManager


@runtime_checkable
class RuntimeModule(Protocol):
    @property
    def name(self) -> str: ...

    def initialize(self, context: "RuntimeContext") -> None: ...
    def start(self) -> None: ...
    def stop(self) -> None: ...


class RuntimeCoreError(Exception):
    """Base class for runtime failures."""


class RuntimeSettingsError(RuntimeCoreError):
    def __init__(self, path: Path, reason: str) -> None:
        self.path = path
        self.reason = reason
        super().__init__(f"invalid runtime settings at {path}: {reason}")


class RuntimeOperationError(RuntimeCoreError):
    def __init__(self, operation: str, state: LifecycleState) -> None:
        self.operation = operation
        self.state = state
        super().__init__(f"operation {operation} is invalid in state {state.value}")


class ModuleRegistrationError(RuntimeCoreError):
    def __init__(self, module_name: str, reason: str) -> None:
        self.module_name = module_name
        self.reason = reason
        super().__init__(f"cannot register {module_name}: {reason}")


class ModuleInitializationError(RuntimeCoreError):
    def __init__(self, module_name: str, cause: Exception, cleanup_errors: tuple[tuple[str, Exception], ...]) -> None:
        self.module_name = module_name
        self.cause = cause
        self.cleanup_errors = cleanup_errors
        super().__init__(f"module initialization failed: {module_name}; cleanup failures: {len(cleanup_errors)}")


class RuntimeStartError(RuntimeCoreError):
    def __init__(self, module_name: str, cause: Exception, cleanup_errors: tuple[tuple[str, Exception], ...]) -> None:
        self.module_name = module_name
        self.cause = cause
        self.cleanup_errors = cleanup_errors
        super().__init__(f"module start failed: {module_name}; cleanup failures: {len(cleanup_errors)}")


class RuntimeShutdownError(RuntimeCoreError):
    def __init__(self, errors: tuple[tuple[str, Exception], ...]) -> None:
        self.errors = errors
        super().__init__(f"runtime shutdown failed for {len(errors)} module(s)")


_BOOTSTRAP_KEYS = frozenset({"mode", "allow_unimplemented_services", "state_path", "log_level"})
_LOG_LEVELS = {"CRITICAL": logging.CRITICAL, "ERROR": logging.ERROR, "WARNING": logging.WARNING,
               "INFO": logging.INFO, "DEBUG": logging.DEBUG, "NOTSET": logging.NOTSET}
_BUILD_STATE_PATH = "RUNTIME/current_build_state.json"


@dataclass(frozen=True)
class RuntimeSettings:
    mode: str
    allow_unimplemented_services: bool
    log_level: str
    build_control_state_path: str

    @classmethod
    def from_bootstrap_json(cls, path: Path) -> "RuntimeSettings":
        if not isinstance(path, Path):
            raise TypeError("path must be pathlib.Path")
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise RuntimeSettingsError(path, f"unreadable or invalid JSON ({type(error).__name__})") from error
        if not isinstance(value, dict):
            raise RuntimeSettingsError(path, "top-level value must be an object")
        keys = set(value)
        if keys != _BOOTSTRAP_KEYS:
            raise RuntimeSettingsError(path, "settings must contain exactly the bootstrap keys")
        if type(value["mode"]) is not str or value["mode"] != "bootstrap":
            raise RuntimeSettingsError(path, "mode must be 'bootstrap'")
        if type(value["allow_unimplemented_services"]) is not bool or value["allow_unimplemented_services"] is not False:
            raise RuntimeSettingsError(path, "allow_unimplemented_services must be false")
        if type(value["state_path"]) is not str or value["state_path"] != _BUILD_STATE_PATH:
            raise RuntimeSettingsError(path, "state_path must identify the current build-control file")
        if type(value["log_level"]) is not str or value["log_level"] not in _LOG_LEVELS:
            raise RuntimeSettingsError(path, "log_level must be a standard logging level")
        return cls("bootstrap", False, value["log_level"], value["state_path"])


@dataclass(frozen=True, slots=True)
class RuntimeContext:
    settings: RuntimeSettings
    logger: logging.Logger


@dataclass(frozen=True)
class _RegisteredModule:
    name: str
    initialize: Callable[[RuntimeContext], None]
    start: Callable[[], None]
    stop: Callable[[], None]


class Runtime:
    """Coordinate registered synchronous modules under one lifecycle."""

    def __init__(self, settings: RuntimeSettings, *, modules: Iterable[RuntimeModule] = (),
                 logger: logging.Logger | None = None, lifecycle: LifecycleManager | None = None) -> None:
        if not isinstance(settings, RuntimeSettings):
            raise TypeError("settings must be RuntimeSettings")
        if lifecycle is None:
            lifecycle = LifecycleManager()
        if type(lifecycle) is not LifecycleManager or lifecycle.observe().state is not LifecycleState.CREATED or lifecycle.generation != 0:
            raise ValueError("injected lifecycle must be an exact fresh LifecycleManager")
        if logger is None:
            logger = logging.getLogger(__name__)
        if not isinstance(logger, logging.Logger):
            raise TypeError("logger must be logging.Logger")
        logger.setLevel(_LOG_LEVELS[settings.log_level])
        self._lock = RLock()
        self._lifecycle = lifecycle
        self._state_manager = StateManager(lifecycle)
        self._settings = settings
        self._logger = logger
        self._context = RuntimeContext(settings, logger)
        self._modules: dict[str, _RegisteredModule] = {}
        self._initialized: set[str] = set()
        self._started: set[str] = set()
        self._cleanup_pending: set[str] = set()
        self._successfully_stopped: set[str] = set()
        self._operation: str | None = None
        try:
            supplied = tuple(modules)
        except Exception as error:
            raise ModuleRegistrationError("module iterable", f"materialization failed ({type(error).__name__})") from error
        validated = self._validate_batch(supplied, frozenset())
        for descriptor in validated:
            self._modules[descriptor.name] = descriptor
            self._state_manager.register_module(descriptor.name)

    @property
    def state(self) -> LifecycleState:
        with self._lock:
            return self._lifecycle.state

    @staticmethod
    def _read_module(module: object, index: int) -> _RegisteredModule:
        label = f"module[{index}]"
        try:
            name = getattr(module, "name")
        except Exception as error:
            raise ModuleRegistrationError(label, f"name access failed ({type(error).__name__})") from error
        if not isinstance(name, str) or not name or name.strip() != name:
            raise ModuleRegistrationError(label, "name must be a non-empty string without surrounding whitespace")
        callables: list[Callable[..., None]] = []
        for attribute in ("initialize", "start", "stop"):
            try:
                candidate = getattr(module, attribute)
            except Exception as error:
                raise ModuleRegistrationError(name, f"{attribute} access failed ({type(error).__name__})") from error
            if not callable(candidate):
                raise ModuleRegistrationError(name, f"{attribute} must be callable")
            callables.append(candidate)
        return _RegisteredModule(name, callables[0], callables[1], callables[2])

    @classmethod
    def _validate_batch(cls, modules: tuple[object, ...], existing: frozenset[str]) -> tuple[_RegisteredModule, ...]:
        result: list[_RegisteredModule] = []
        names = set(existing)
        for index, module in enumerate(modules):
            descriptor = cls._read_module(module, index)
            if descriptor.name in names:
                raise ModuleRegistrationError(descriptor.name, "duplicate module name")
            names.add(descriptor.name)
            result.append(descriptor)
        return tuple(result)

    def _log(self, level: int, event: str, **fields: object) -> None:
        if not self._logger.isEnabledFor(level):
            return
        module = fields.pop("module", None)
        record = self._logger.makeRecord(
            self._logger.name,
            level,
            "",
            0,
            event,
            (),
            None,
            extra={"event": event, **fields},
        )
        if module is not None:
            # ``module`` is a standard LogRecord field, so it cannot be passed
            # through ``extra``.  Set the approved semantic value locally;
            # this does not alter the logger, root configuration, or factory.
            record.module = module
        self._logger.handle(record)

    def _transition(self, target: LifecycleState, operation: str) -> None:
        source = self._lifecycle.observe()
        self._lifecycle.transition(target)
        self._log(logging.INFO, "lifecycle_transition", operation=operation,
                  source=source.state.value, target=target.value,
                  generation=source.generation + 1)

    def _begin_operation(self, operation: str) -> None:
        if self._operation is not None:
            raise RuntimeOperationError(operation, self._lifecycle.state)
        self._operation = operation

    def _end_operation(self) -> None:
        self._operation = None

    @staticmethod
    def _require_none(value: object, hook: str) -> None:
        if value is not None:
            raise TypeError(f"module {hook} hook must return exactly None")

    def register_module(self, module: RuntimeModule) -> None:
        with self._lock:
            self._begin_operation("register_module")
            try:
                state = self._lifecycle.state
                if state is not LifecycleState.CREATED:
                    raise RuntimeOperationError("register_module", state)
                descriptor = self._validate_batch((module,), frozenset(self._modules))[0]
                self._modules[descriptor.name] = descriptor
                self._state_manager.register_module(descriptor.name)
                self._log(logging.INFO, "module_registered", operation="register_module",
                          module=descriptor.name, generation=self.snapshot().generation)
            finally:
                self._end_operation()

    def initialize(self) -> RuntimeSnapshot:
        with self._lock:
            self._begin_operation("initialize")
            try:
                self._initialize_impl("initialize")
                return self.snapshot()
            finally:
                self._end_operation()

    def _initialize_impl(self, operation: str) -> None:
        state = self._lifecycle.state
        if state in {LifecycleState.READY, LifecycleState.RUNNING, LifecycleState.PAUSED}:
            self._log(logging.DEBUG, "operation_noop", operation="initialize",
                      source=state.value, generation=self._lifecycle.generation)
            return
        if state is not LifecycleState.CREATED:
            raise RuntimeOperationError("initialize", state)
        self._transition(LifecycleState.INITIALIZING, operation)
        for descriptor in self._modules.values():
            name = descriptor.name
            self._initialized.add(name)
            self._cleanup_pending.add(name)
            self._state_manager.set_module_state(name, ModuleState.INITIALIZING)
            self._log(logging.INFO, "module_initializing", operation="initialize", module=name,
                      generation=self.snapshot().generation)
            try:
                self._require_none(descriptor.initialize(self._context), "initialize")
            except Exception as error:
                self._state_manager.set_module_state(name, ModuleState.ERROR)
                self._state_manager.record_error(f"initialize failed for {name} ({type(error).__name__})")
                self._transition(LifecycleState.ERROR, operation)
                cleanup = self._cleanup(tuple(self._initialized), operation)
                self._log(logging.ERROR, "module_initialization_failed", operation="initialize",
                          module=name, exception_type=type(error).__name__,
                          generation=self.snapshot().generation)
                raise ModuleInitializationError(name, error, cleanup) from error
            self._cleanup_pending.discard(name)
            self._state_manager.set_module_state(name, ModuleState.READY)
            self._log(logging.INFO, "module_initialized", operation="initialize", module=name,
                      generation=self.snapshot().generation)
        self._state_manager.clear_error()
        self._transition(LifecycleState.READY, operation)

    def start(self) -> RuntimeSnapshot:
        with self._lock:
            self._begin_operation("start")
            try:
                self._start_impl()
                return self.snapshot()
            finally:
                self._end_operation()

    def _start_impl(self) -> None:
        state = self._lifecycle.state
        if state is LifecycleState.RUNNING:
            self._log(logging.DEBUG, "operation_noop", operation="start",
                      source=state.value, generation=self._lifecycle.generation)
            return
        if state is LifecycleState.CREATED:
            self._initialize_impl("start")
            state = self._lifecycle.state
        if state is not LifecycleState.READY:
            raise RuntimeOperationError("start", state)
        for descriptor in self._modules.values():
            name = descriptor.name
            self._cleanup_pending.add(name)
            self._state_manager.set_module_state(name, ModuleState.STARTING)
            self._log(logging.INFO, "module_starting", operation="start", module=name,
                      generation=self.snapshot().generation)
            try:
                self._require_none(descriptor.start(), "start")
            except Exception as error:
                self._state_manager.set_module_state(name, ModuleState.ERROR)
                self._state_manager.record_error(f"start failed for {name} ({type(error).__name__})")
                self._transition(LifecycleState.ERROR, "start")
                cleanup = self._cleanup(tuple(self._initialized), "start")
                self._log(logging.ERROR, "module_start_failed", operation="start", module=name,
                          exception_type=type(error).__name__, generation=self.snapshot().generation)
                raise RuntimeStartError(name, error, cleanup) from error
            self._started.add(name)
            self._cleanup_pending.discard(name)
            self._state_manager.set_module_state(name, ModuleState.RUNNING)
            self._log(logging.INFO, "module_started", operation="start", module=name,
                      generation=self.snapshot().generation)
        self._state_manager.clear_error()
        self._transition(LifecycleState.RUNNING, "start")

    def _cleanup(self, candidates: tuple[str, ...], operation: str) -> tuple[tuple[str, Exception], ...]:
        wanted = set(candidates)
        errors: list[tuple[str, Exception]] = []
        for descriptor in reversed(tuple(self._modules.values())):
            name = descriptor.name
            if name not in wanted or name in self._successfully_stopped:
                continue
            self._cleanup_pending.add(name)
            self._state_manager.set_module_state(name, ModuleState.STOPPING)
            self._log(logging.INFO, "module_stopping", operation=operation, module=name,
                      generation=self.snapshot().generation)
            try:
                self._require_none(descriptor.stop(), "stop")
            except Exception as error:
                self._state_manager.set_module_state(name, ModuleState.ERROR)
                errors.append((name, error))
                self._log(logging.ERROR, "module_cleanup_failed", operation=operation, module=name,
                          exception_type=type(error).__name__, generation=self.snapshot().generation)
            else:
                self._initialized.discard(name)
                self._started.discard(name)
                self._cleanup_pending.discard(name)
                self._successfully_stopped.add(name)
                self._state_manager.set_module_state(name, ModuleState.STOPPED)
                self._log(logging.INFO, "module_stopped", operation=operation, module=name,
                          generation=self.snapshot().generation)
        return tuple(errors)

    def shutdown(self) -> RuntimeSnapshot:
        with self._lock:
            self._begin_operation("shutdown")
            try:
                state = self._lifecycle.state
                if state is LifecycleState.STOPPED:
                    self._log(logging.DEBUG, "operation_noop", operation="shutdown",
                              source=state.value, generation=self._lifecycle.generation)
                    return self.snapshot()
                allowed = {LifecycleState.CREATED, LifecycleState.READY, LifecycleState.RUNNING,
                           LifecycleState.PAUSED, LifecycleState.ERROR}
                if state not in allowed:
                    raise RuntimeOperationError("shutdown", state)
                retrying = state is LifecycleState.ERROR
                self._transition(LifecycleState.STOPPING, "shutdown")
                candidates = tuple(self._cleanup_pending if retrying else self._initialized)
                errors = self._cleanup(candidates, "shutdown")
                if errors:
                    self._state_manager.record_error(f"shutdown cleanup failed for {len(errors)} module(s)")
                    self._transition(LifecycleState.ERROR, "shutdown")
                    raise RuntimeShutdownError(errors) from errors[0][1]
                self._state_manager.clear_error()
                self._transition(LifecycleState.STOPPED, "shutdown")
                return self.snapshot()
            finally:
                self._end_operation()

    def snapshot(self) -> RuntimeSnapshot:
        with self._lock:
            return self._state_manager.snapshot()
