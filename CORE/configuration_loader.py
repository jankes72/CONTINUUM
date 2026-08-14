"""Strict, read-only loader for the controlled Stage 2 configuration bundle."""

from __future__ import annotations

import errno
import json
import logging
import os
import re
import stat
import unicodedata
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Callable


class ConfigurationError(Exception):
    """Base class for sanitized configuration failures."""


class ConfigurationRootError(ConfigurationError):
    def __init__(self, reason_code: str, cause: Exception | None = None) -> None:
        self.reason_code = reason_code
        self.cause = cause
        super().__init__(f"configuration root failure: {reason_code}")


class ConfigurationReadError(ConfigurationError):
    def __init__(self, file_id: str, reason_code: str, cause: Exception | None = None) -> None:
        self.file_id = file_id
        self.reason_code = reason_code
        self.cause = cause
        super().__init__(f"configuration read failure: {file_id}: {reason_code}")


class ConfigurationValidationError(ConfigurationError):
    def __init__(self, file_id: str, field: str, reason_code: str) -> None:
        self.file_id = file_id
        self.field = field
        self.reason_code = reason_code
        super().__init__(f"configuration validation failure: {file_id}: {field}: {reason_code}")


class ConfigurationCompatibilityError(ConfigurationError):
    def __init__(self, invariant: str, reason_code: str) -> None:
        self.invariant = invariant
        self.reason_code = reason_code
        super().__init__(f"configuration compatibility failure: {invariant}: {reason_code}")


class UnknownConfigurationKeyError(ConfigurationError):
    def __init__(self, key: str) -> None:
        self.key = key
        super().__init__("unknown configuration key")


@dataclass(frozen=True, slots=True)
class SystemPaths:
    data: str
    logs: str
    runtime: str


@dataclass(frozen=True, slots=True)
class SystemConfig:
    project_id: str
    system_id: str
    version: str
    environment: str
    paths: SystemPaths


@dataclass(frozen=True, slots=True)
class ModelConfig:
    model_system_enabled: bool
    default_model: None
    registry_path: str
    stage_note: str


@dataclass(frozen=True, slots=True)
class DatabaseConfig:
    database_system_enabled: bool
    driver: str
    database_path: str
    stage_note: str


@dataclass(frozen=True, slots=True)
class ConfigurationBundle:
    system: SystemConfig
    model: ModelConfig
    database: DatabaseConfig

    def get(self, key: str) -> object:
        if type(key) is not str:
            raise TypeError("configuration key must have exact type str")
        getters: dict[str, Callable[[], object]] = {
            "system.project_id": lambda: self.system.project_id,
            "system.system_id": lambda: self.system.system_id,
            "system.version": lambda: self.system.version,
            "system.environment": lambda: self.system.environment,
            "system.paths.data": lambda: self.system.paths.data,
            "system.paths.logs": lambda: self.system.paths.logs,
            "system.paths.runtime": lambda: self.system.paths.runtime,
            "model.model_system_enabled": lambda: self.model.model_system_enabled,
            "model.default_model": lambda: self.model.default_model,
            "model.registry_path": lambda: self.model.registry_path,
            "model.stage_note": lambda: self.model.stage_note,
            "database.database_system_enabled": lambda: self.database.database_system_enabled,
            "database.driver": lambda: self.database.driver,
            "database.database_path": lambda: self.database.database_path,
            "database.stage_note": lambda: self.database.stage_note,
        }
        try:
            return getters[key]()
        except KeyError:
            raise UnknownConfigurationKeyError(key) from None


_SYSTEM_KEYS = ("project_id", "system_id", "version", "environment", "paths")
_PATH_KEYS = ("data", "logs", "runtime")
_MODEL_KEYS = ("model_system_enabled", "default_model", "registry_path", "stage_note")
_DATABASE_KEYS = ("database_system_enabled", "driver", "database_path", "stage_note")
_VERSION_RE = re.compile(rb"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\n\Z")
_TEXT_VERSION_RE = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z", re.ASCII)
_FORBIDDEN_TOKENS = frozenset({"secret", "password", "passwd", "token", "credential", "credentials"})
_FORBIDDEN_COMPOUNDS = frozenset({
    "secret", "password", "passwd", "token", "credential", "credentials", "apikey",
    "accesskey", "privatekey", "clientsecret", "accesstoken", "refreshtoken",
})
_BAD_NOTE_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Co", "Cn"})


class _DuplicateKey(Exception):
    pass


class _NonfiniteNumber(Exception):
    pass


class ConfigurationLoader:
    """Acquire, validate, and return one immutable configuration snapshot."""

    def __init__(self, project_root: Path | None = None, *, logger: logging.Logger | None = None) -> None:
        if project_root is not None and type(project_root) is not type(Path()):
            raise TypeError("project_root must have exact type pathlib.Path")
        if logger is None:
            logger = logging.getLogger("continuum.configuration")
        if not isinstance(logger, logging.Logger):
            raise TypeError("logger must be logging.Logger")
        self._requested_root = project_root
        self._logger = logger
        self._project_root: Path | None = None

    @property
    def project_root(self) -> Path:
        self._check_capabilities()
        if self._project_root is not None:
            return self._project_root
        return self._resolve_root()

    @staticmethod
    def _check_capabilities() -> None:
        names = ("O_RDONLY", "O_CLOEXEC", "O_NOFOLLOW", "O_DIRECTORY")
        if any(not hasattr(os, name) or type(getattr(os, name)) is not int for name in names):
            raise ConfigurationRootError("UNSUPPORTED_SAFE_OPEN")
        if any(getattr(os, name) == 0 for name in ("O_CLOEXEC", "O_NOFOLLOW", "O_DIRECTORY")):
            raise ConfigurationRootError("UNSUPPORTED_SAFE_OPEN")
        if not hasattr(os, "supports_dir_fd") or not all(callable(item) for item in (os.open, os.fstat, os.read, os.close)):
            raise ConfigurationRootError("UNSUPPORTED_SAFE_OPEN")
        if os.open not in os.supports_dir_fd:
            raise ConfigurationRootError("UNSUPPORTED_SAFE_OPEN")

    def _resolve_root(self) -> Path:
        try:
            candidate = self._requested_root
            if candidate is None:
                candidate = Path(__file__).resolve(strict=True).parents[1]
            return candidate.resolve(strict=True)
        except FileNotFoundError as error:
            raise ConfigurationRootError("ROOT_MISSING", error) from error
        except NotADirectoryError as error:
            raise ConfigurationRootError("ROOT_NOT_DIRECTORY", error) from error
        except RuntimeError as error:
            raise ConfigurationRootError("SYMLINK_REJECTED", error) from error
        except OSError as error:
            code = "ROOT_MISSING" if error.errno == errno.ENOENT else (
                "ROOT_NOT_DIRECTORY" if error.errno == errno.ENOTDIR else (
                    "SYMLINK_REJECTED" if error.errno == errno.ELOOP else "ROOT_ACCESS_FAILED"
                )
            )
            raise ConfigurationRootError(code, error) from error

    @staticmethod
    def _root_open_error(error: OSError) -> ConfigurationRootError:
        code = "ROOT_MISSING" if error.errno == errno.ENOENT else (
            "ROOT_NOT_DIRECTORY" if error.errno == errno.ENOTDIR else (
                "SYMLINK_REJECTED" if error.errno == errno.ELOOP else "ROOT_ACCESS_FAILED"
            )
        )
        return ConfigurationRootError(code, error)

    @staticmethod
    def _config_open_error(error: OSError) -> ConfigurationRootError:
        code = "CONFIG_DIRECTORY_MISSING" if error.errno == errno.ENOENT else (
            "CONFIG_DIRECTORY_NOT_DIRECTORY" if error.errno == errno.ENOTDIR else (
                "SYMLINK_REJECTED" if error.errno == errno.ELOOP else "ROOT_ACCESS_FAILED"
            )
        )
        return ConfigurationRootError(code, error)

    @staticmethod
    def _file_error(file_id: str, error: OSError) -> ConfigurationReadError:
        code = "MISSING_FILE" if error.errno == errno.ENOENT else (
            "SYMLINK_REJECTED" if error.errno == errno.ELOOP else (
                "NOT_REGULAR_FILE" if error.errno == errno.ENOTDIR else "READ_FAILED"
            )
        )
        return ConfigurationReadError(file_id, code, error)

    @staticmethod
    def _read_file(directory_fd: int, basename: str, file_id: str) -> bytes:
        flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
        descriptor: int | None = None
        try:
            try:
                descriptor = os.open(basename, flags, dir_fd=directory_fd)
                if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                    raise ConfigurationReadError(file_id, "NOT_REGULAR_FILE")
                chunks: list[bytes] = []
                while True:
                    chunk = os.read(descriptor, 65536)
                    if chunk == b"":
                        return b"".join(chunks)
                    chunks.append(chunk)
            except ConfigurationReadError:
                raise
            except OSError as error:
                mapped = ConfigurationLoader._file_error(file_id, error)
                raise mapped from error
        finally:
            if descriptor is not None:
                try:
                    os.close(descriptor)
                except OSError:
                    pass

    @staticmethod
    def _pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
        output: dict[str, object] = {}
        for key, value in pairs:
            if key in output:
                raise _DuplicateKey
            output[key] = value
        return output

    @staticmethod
    def _constant(_: str) -> object:
        raise _NonfiniteNumber

    @classmethod
    def _parse_json(cls, content: bytes, file_id: str) -> object:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ConfigurationReadError(file_id, "INVALID_ENCODING", error) from error
        try:
            return json.loads(text, object_pairs_hook=cls._pairs, parse_constant=cls._constant)
        except _DuplicateKey as error:
            raise ConfigurationReadError(file_id, "DUPLICATE_KEY", error) from error
        except _NonfiniteNumber as error:
            raise ConfigurationReadError(file_id, "NONFINITE_NUMBER", error) from error
        except json.JSONDecodeError as error:
            raise ConfigurationReadError(file_id, "INVALID_JSON", error) from error
        except Exception as error:
            raise ConfigurationReadError(file_id, "INVALID_JSON", error) from error

    @staticmethod
    def _secret_name(name: str) -> bool:
        expanded = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", name)
        expanded = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", expanded).casefold()
        tokens = tuple(item for item in re.split(r"[^\w]+|_+", expanded, flags=re.UNICODE) if item)
        alphanumeric = "".join(character for character in expanded if character.isalnum())
        return bool(set(tokens) & _FORBIDDEN_TOKENS) or alphanumeric in _FORBIDDEN_COMPOUNDS

    @classmethod
    def _screen_secrets(cls, value: object, file_id: str) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                if cls._secret_name(key):
                    raise ConfigurationValidationError(file_id, "$recursive_key", "FORBIDDEN_SECRET_FIELD")
                cls._screen_secrets(child, file_id)
        elif isinstance(value, list):
            for child in value:
                cls._screen_secrets(child, file_id)

    @staticmethod
    def _object(value: object, file_id: str) -> dict[str, object]:
        if not isinstance(value, dict):
            raise ConfigurationValidationError(file_id, "$", "NON_OBJECT_ROOT")
        return value

    @staticmethod
    def _schema(value: dict[str, object], keys: tuple[str, ...], file_id: str, field: str = "$") -> None:
        for key in keys:
            if key not in value:
                raise ConfigurationValidationError(file_id, key if field == "$" else f"{field}.{key}", "MISSING_KEY")
        if set(value) != set(keys):
            raise ConfigurationValidationError(file_id, field, "UNKNOWN_KEY")

    @staticmethod
    def _exact(value: object, expected_type: type, file_id: str, field: str) -> None:
        if type(value) is not expected_type:
            raise ConfigurationValidationError(file_id, field, "INVALID_TYPE")

    @staticmethod
    def _value(condition: bool, file_id: str, field: str) -> None:
        if not condition:
            raise ConfigurationValidationError(file_id, field, "INVALID_VALUE")

    @staticmethod
    def _note(value: object, file_id: str) -> str:
        ConfigurationLoader._exact(value, str, file_id, "stage_note")
        note = value
        if not note or note[0].isspace() or note[-1].isspace() or any(
            unicodedata.category(character) in _BAD_NOTE_CATEGORIES for character in note
        ):
            raise ConfigurationValidationError(file_id, "stage_note", "INVALID_NOTE")
        return note

    @classmethod
    def _system(cls, raw: object) -> SystemConfig:
        file_id = "system_config"
        cls._screen_secrets(raw, file_id)
        value = cls._object(raw, file_id); cls._schema(value, _SYSTEM_KEYS, file_id)
        cls._exact(value["project_id"], str, file_id, "project_id")
        cls._value(value["project_id"] == "SSI_SELF_DEVELOPMENT_ENGINE", file_id, "project_id")
        cls._exact(value["system_id"], str, file_id, "system_id")
        cls._value(value["system_id"] == "CONTINUUM", file_id, "system_id")
        cls._exact(value["version"], str, file_id, "version")
        if _TEXT_VERSION_RE.fullmatch(value["version"]) is None:
            raise ConfigurationValidationError(file_id, "version", "INVALID_VERSION")
        cls._exact(value["environment"], str, file_id, "environment")
        cls._value(value["environment"] == "development", file_id, "environment")
        cls._exact(value["paths"], dict, file_id, "paths")
        paths = value["paths"]; cls._schema(paths, _PATH_KEYS, file_id, "paths")
        for key, expected in zip(_PATH_KEYS, ("DATA", "LOGS", "RUNTIME")):
            field = f"paths.{key}"; cls._exact(paths[key], str, file_id, field); cls._value(paths[key] == expected, file_id, field)
        return SystemConfig(value["project_id"], value["system_id"], value["version"], value["environment"],
                            SystemPaths(paths["data"], paths["logs"], paths["runtime"]))

    @classmethod
    def _model(cls, raw: object) -> ModelConfig:
        file_id = "model_config"
        cls._screen_secrets(raw, file_id)
        value = cls._object(raw, file_id); cls._schema(value, _MODEL_KEYS, file_id)
        cls._exact(value["model_system_enabled"], bool, file_id, "model_system_enabled")
        cls._value(value["model_system_enabled"] is False, file_id, "model_system_enabled")
        cls._value(value["default_model"] is None, file_id, "default_model")
        cls._exact(value["registry_path"], str, file_id, "registry_path")
        cls._value(value["registry_path"] == "MODEL_SYSTEM/model_registry.json", file_id, "registry_path")
        note = cls._note(value["stage_note"], file_id)
        return ModelConfig(False, None, value["registry_path"], note)

    @classmethod
    def _database(cls, raw: object) -> DatabaseConfig:
        file_id = "database_config"
        cls._screen_secrets(raw, file_id)
        value = cls._object(raw, file_id); cls._schema(value, _DATABASE_KEYS, file_id)
        cls._exact(value["database_system_enabled"], bool, file_id, "database_system_enabled")
        cls._value(value["database_system_enabled"] is True, file_id, "database_system_enabled")
        cls._exact(value["driver"], str, file_id, "driver")
        cls._value(value["driver"] == "sqlite3", file_id, "driver")
        cls._exact(value["database_path"], str, file_id, "database_path")
        cls._value(value["database_path"] == "DATA/continuum.db", file_id, "database_path")
        note = cls._note(value["stage_note"], file_id)
        return DatabaseConfig(True, "sqlite3", value["database_path"], note)

    @staticmethod
    def _version(content: bytes) -> str:
        if _VERSION_RE.fullmatch(content) is None:
            raise ConfigurationValidationError("version", "version", "INVALID_VERSION")
        return content[:-1].decode("ascii")

    @staticmethod
    def _safe_syntax(value: str, invariant: str) -> tuple[str, ...]:
        if not value or "\\" in value or "\x00" in value or value.startswith("/"):
            raise ConfigurationCompatibilityError(invariant, "UNSAFE_PATH")
        parts = tuple(value.split("/"))
        if any(part in {"", ".", ".."} for part in parts) or PurePosixPath(value).is_absolute():
            raise ConfigurationCompatibilityError(invariant, "UNSAFE_PATH")
        return parts

    @staticmethod
    def _inspect(root: Path, parts: tuple[str, ...], *, require_directory: bool) -> Path:
        current = root
        try:
            for part in parts:
                current = current / part
                info = current.lstat()
                if stat.S_ISLNK(info.st_mode):
                    raise ConfigurationCompatibilityError("CONFIGURED_PATHS_CONFINED", "PATH_OUTSIDE_ROOT")
            resolved = current.resolve(strict=True)
        except ConfigurationCompatibilityError:
            raise
        except RuntimeError as error:
            raise ConfigurationCompatibilityError("CONFIGURED_PATHS_CONFINED", "PATH_OUTSIDE_ROOT") from error
        except (FileNotFoundError, NotADirectoryError, OSError) as error:
            raise ConfigurationCompatibilityError("SYSTEM_PATH_DIRECTORIES_EXIST", "REQUIRED_DIRECTORY_MISSING") from error
        try:
            resolved.relative_to(root)
        except ValueError:
            raise ConfigurationCompatibilityError("CONFIGURED_PATHS_CONFINED", "PATH_OUTSIDE_ROOT") from None
        if require_directory and not resolved.is_dir():
            raise ConfigurationCompatibilityError("SYSTEM_PATH_DIRECTORIES_EXIST", "REQUIRED_DIRECTORY_MISSING")
        return resolved

    @staticmethod
    def _inspect_optional_target(root: Path, parts: tuple[str, ...]) -> None:
        """Validate an existing final target, while allowing final ENOENT only."""
        current = root
        try:
            for part in parts[:-1]:
                current = current / part
                info = current.lstat()
                if stat.S_ISLNK(info.st_mode):
                    raise ConfigurationCompatibilityError("CONFIGURED_PATHS_CONFINED", "PATH_OUTSIDE_ROOT")
            target = current / parts[-1]
            try:
                info = target.lstat()
            except FileNotFoundError:
                return
            if stat.S_ISLNK(info.st_mode):
                raise ConfigurationCompatibilityError("CONFIGURED_PATHS_CONFINED", "PATH_OUTSIDE_ROOT")
            resolved = target.resolve(strict=True)
            resolved.relative_to(root)
        except ConfigurationCompatibilityError:
            raise
        except RuntimeError as error:
            raise ConfigurationCompatibilityError("CONFIGURED_PATHS_CONFINED", "PATH_OUTSIDE_ROOT") from error
        except ValueError as error:
            raise ConfigurationCompatibilityError("CONFIGURED_PATHS_CONFINED", "PATH_OUTSIDE_ROOT") from error
        except (FileNotFoundError, NotADirectoryError, OSError) as error:
            raise ConfigurationCompatibilityError("SYSTEM_PATH_DIRECTORIES_EXIST", "REQUIRED_DIRECTORY_MISSING") from error

    def _compatibility(self, root: Path, system: SystemConfig, model: ModelConfig,
                       database: DatabaseConfig, version: str) -> None:
        configured = (system.paths.data, system.paths.logs, system.paths.runtime,
                      database.database_path, model.registry_path)
        syntaxes = tuple(self._safe_syntax(item, "CONFIGURED_PATHS_CONFINED") for item in configured)
        data = self._inspect(root, syntaxes[0], require_directory=True)
        self._inspect(root, syntaxes[1], require_directory=True)
        self._inspect(root, syntaxes[2], require_directory=True)
        database_parent = self._inspect(root, syntaxes[3][:-1], require_directory=True)
        model_parent = self._inspect(root, syntaxes[4][:-1], require_directory=True)
        self._inspect_optional_target(root, syntaxes[3])
        self._inspect_optional_target(root, syntaxes[4])
        if system.version != version:
            raise ConfigurationCompatibilityError("SYSTEM_VERSION_MATCHES_VERSION_FILE", "INVARIANT_FAILED")
        if database_parent != data:
            raise ConfigurationCompatibilityError("DATABASE_PATH_PARENT_MATCHES_DATA", "INVARIANT_FAILED")
        expected_model = self._inspect(root, ("MODEL_SYSTEM",), require_directory=True)
        if model_parent != expected_model:
            raise ConfigurationCompatibilityError("MODEL_REGISTRY_PARENT_MATCHES_MODEL_SYSTEM", "INVARIANT_FAILED")
        if not database.database_system_enabled or database.driver != "sqlite3":
            raise ConfigurationCompatibilityError("ACTIVE_DATABASE_GATE", "INVARIANT_FAILED")
        if model.model_system_enabled or model.default_model is not None:
            raise ConfigurationCompatibilityError("DISABLED_MODEL_GATE", "INVARIANT_FAILED")

    def _log_failed(self, error: ConfigurationError) -> None:
        fields: dict[str, object] = {"event": "configuration.load_failed"}
        for name in ("file_id", "field", "reason_code"):
            if hasattr(error, name): fields[name] = getattr(error, name)
        self._logger.error("configuration.load_failed", extra=fields)

    def load(self) -> ConfigurationBundle:
        root_fd: int | None = None
        config_fd: int | None = None
        try:
            self._check_capabilities()
            root = self._resolve_root()
            root_flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_DIRECTORY
            try:
                root_fd = os.open(root, root_flags)
                if not stat.S_ISDIR(os.fstat(root_fd).st_mode):
                    raise ConfigurationRootError("ROOT_NOT_DIRECTORY")
            except ConfigurationRootError:
                raise
            except OSError as error:
                mapped = self._root_open_error(error); raise mapped from error
            self._project_root = root
            self._logger.debug("configuration.load_begin", extra={"event": "configuration.load_begin"})
            try:
                config_fd = os.open("CONFIG", root_flags, dir_fd=root_fd)
                if not stat.S_ISDIR(os.fstat(config_fd).st_mode):
                    raise ConfigurationRootError("CONFIG_DIRECTORY_NOT_DIRECTORY")
            except ConfigurationRootError:
                raise
            except OSError as error:
                mapped = self._config_open_error(error); raise mapped from error
            system = self._system(self._parse_json(
                self._read_file(config_fd, "system_config.json", "system_config"), "system_config"
            ))
            self._logger.info("configuration.file_validated", extra={"event": "configuration.file_validated", "file_id": "system_config"})
            model = self._model(self._parse_json(
                self._read_file(config_fd, "model_config.json", "model_config"), "model_config"
            ))
            self._logger.info("configuration.file_validated", extra={"event": "configuration.file_validated", "file_id": "model_config"})
            database = self._database(self._parse_json(
                self._read_file(config_fd, "database_config.json", "database_config"), "database_config"
            ))
            self._logger.info("configuration.file_validated", extra={"event": "configuration.file_validated", "file_id": "database_config"})
            version = self._version(self._read_file(root_fd, "VERSION", "version"))
            self._logger.info("configuration.file_validated", extra={"event": "configuration.file_validated", "file_id": "version"})
            self._compatibility(root, system, model, database, version)
            self._logger.info("configuration.compatibility_validated", extra={"event": "configuration.compatibility_validated"})
            bundle = ConfigurationBundle(system, model, database)
            self._logger.info("configuration.load_success", extra={"event": "configuration.load_success"})
            return bundle
        except ConfigurationError as error:
            self._log_failed(error)
            raise
        finally:
            for descriptor in (config_fd, root_fd):
                if descriptor is not None:
                    try: os.close(descriptor)
                    except OSError: pass


def load_configuration(project_root: Path | None = None, *, logger: logging.Logger | None = None) -> ConfigurationBundle:
    """Load one new controlled configuration bundle."""
    return ConfigurationLoader(project_root, logger=logger).load()
