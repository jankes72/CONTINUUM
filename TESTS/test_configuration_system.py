"""Stage 2 contract tests for the controlled configuration loader."""

from __future__ import annotations

import ast
import copy
import errno
import json
import logging
import os
import shutil
import tempfile
import unittest
import unicodedata
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import patch

from CORE.configuration_loader import (
    ConfigurationBundle,
    ConfigurationCompatibilityError,
    ConfigurationLoader,
    ConfigurationReadError,
    ConfigurationRootError,
    ConfigurationValidationError,
    DatabaseConfig,
    ModelConfig,
    SystemConfig,
    SystemPaths,
    UnknownConfigurationKeyError,
    load_configuration,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SYSTEM = {
    "project_id": "SSI_SELF_DEVELOPMENT_ENGINE",
    "system_id": "CONTINUUM",
    "version": "0.1.0",
    "environment": "development",
    "paths": {"data": "DATA", "logs": "LOGS", "runtime": "RUNTIME"},
}
MODEL = {
    "model_system_enabled": False,
    "default_model": None,
    "registry_path": "MODEL_SYSTEM/model_registry.json",
    "stage_note": "Model integration is deferred.",
}
DATABASE = {
    "database_system_enabled": True,
    "driver": "sqlite3",
    "database_path": "DATA/continuum.db",
    "stage_note": "SQLite database foundation is enabled for controlled local persistence.",
}


class ProjectFixture:
    def __init__(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        for name in ("CONFIG", "DATA", "LOGS", "RUNTIME", "MODEL_SYSTEM"):
            (self.root / name).mkdir()
        self.write("system_config", SYSTEM)
        self.write("model_config", MODEL)
        self.write("database_config", DATABASE)
        (self.root / "VERSION").write_bytes(b"0.1.0\n")

    def write(self, file_id: str, value: object) -> None:
        (self.root / "CONFIG" / f"{file_id}.json").write_text(json.dumps(value), encoding="utf-8")

    def close(self) -> None:
        self.temp.cleanup()


class FixtureTest(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture = ProjectFixture()

    def tearDown(self) -> None:
        self.fixture.close()

    def load(self) -> ConfigurationBundle:
        return load_configuration(self.fixture.root)


class BundleAndApiTests(FixtureTest):
    def test_current_inputs_produce_typed_frozen_slotted_bundle(self) -> None:
        bundle = self.load()
        self.assertIsInstance(bundle, ConfigurationBundle)
        self.assertEqual("SSI_SELF_DEVELOPMENT_ENGINE", bundle.system.project_id)
        self.assertEqual("MODEL_SYSTEM/model_registry.json", bundle.model.registry_path)
        self.assertEqual("DATA/continuum.db", bundle.database.database_path)
        for value in (bundle, bundle.system, bundle.system.paths, bundle.model, bundle.database):
            self.assertFalse(hasattr(value, "__dict__"))
            with self.assertRaises((FrozenInstanceError, AttributeError, TypeError)):
                value.extra = 1  # type: ignore[attr-defined]

    def test_every_load_is_new_and_existing_bundle_does_not_change(self) -> None:
        first = self.load(); second = self.load()
        self.assertEqual(first, second); self.assertIsNot(first, second)
        self.fixture.write("model_config", dict(MODEL, stage_note="Alternate clean prose."))
        third = self.load()
        self.assertEqual("Model integration is deferred.", first.model.stage_note)
        self.assertEqual("Alternate clean prose.", third.model.stage_note)

    def test_exact_get_keys(self) -> None:
        bundle = self.load()
        expected = {
            "system.project_id": bundle.system.project_id, "system.system_id": bundle.system.system_id,
            "system.version": bundle.system.version, "system.environment": bundle.system.environment,
            "system.paths.data": "DATA", "system.paths.logs": "LOGS", "system.paths.runtime": "RUNTIME",
            "model.model_system_enabled": False, "model.default_model": None,
            "model.registry_path": MODEL["registry_path"], "model.stage_note": MODEL["stage_note"],
            "database.database_system_enabled": True, "database.driver": "sqlite3",
            "database.database_path": DATABASE["database_path"], "database.stage_note": DATABASE["stage_note"],
        }
        for key, value in expected.items():
            with self.subTest(key=key): self.assertEqual(value, bundle.get(key))
        for key in ("", "SYSTEM.version", " system.version", "system.version ", "project_root", "other"):
            with self.subTest(key=key), self.assertRaises(UnknownConfigurationKeyError) as caught:
                bundle.get(key)
            self.assertEqual(key, caught.exception.key)
        for key in (None, 1, True):
            with self.subTest(key=key), self.assertRaises(TypeError): bundle.get(key)  # type: ignore[arg-type]

    def test_default_root_is_cwd_independent(self) -> None:
        previous = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            os.chdir(directory)
            try: bundle = load_configuration()
            finally: os.chdir(previous)
        self.assertEqual("CONTINUUM", bundle.system.system_id)

    def test_explicit_root_is_resolved_and_exact_path_required(self) -> None:
        loader = ConfigurationLoader(self.fixture.root / ".")
        self.assertEqual(self.fixture.root.resolve(), loader.project_root)
        with self.assertRaises(TypeError): ConfigurationLoader(str(self.fixture.root))  # type: ignore[arg-type]

    def test_public_project_root_is_capability_first(self) -> None:
        loader = ConfigurationLoader(self.fixture.root)
        with patch("CORE.configuration_loader.os.read", None), patch("CORE.configuration_loader.Path.resolve") as resolve:
            with self.assertRaises(ConfigurationRootError) as caught: _ = loader.project_root
        self.assertEqual("UNSUPPORTED_SAFE_OPEN", caught.exception.reason_code)
        resolve.assert_not_called()

    def test_scalar_secret_like_values_are_not_screened(self) -> None:
        self.fixture.write("model_config", dict(MODEL, stage_note="password token"))
        self.assertEqual("password token", self.load().model.stage_note)


class ParsingAndSchemaTests(FixtureTest):
    FILES = ("system_config", "model_config", "database_config")

    def test_invalid_utf8_malformed_duplicate_nested_and_nonfinite(self) -> None:
        cases = (
            (b"\xff", "INVALID_ENCODING"), (b"{", "INVALID_JSON"),
            (b'{"project_id":1,"project_id":2}', "DUPLICATE_KEY"),
            (b'{"x":{"a":1,"a":2}}', "DUPLICATE_KEY"),
            (b'{"x":NaN}', "NONFINITE_NUMBER"),
            (b'{"x":Infinity}', "NONFINITE_NUMBER"), (b'{"x":-Infinity}', "NONFINITE_NUMBER"),
        )
        path = self.fixture.root / "CONFIG/system_config.json"
        for content, reason in cases:
            path.write_bytes(content)
            with self.subTest(reason=reason), self.assertRaises(ConfigurationReadError) as caught:
                self.load()
            self.assertEqual(("system_config", reason), (caught.exception.file_id, caught.exception.reason_code))

    def test_parser_first_actual_error_wins(self) -> None:
        path = self.fixture.root / "CONFIG/system_config.json"
        for content, reason in (
            (b'{"x":1,"x":2,', "INVALID_JSON"),
            (b'{"x":NaN,', "NONFINITE_NUMBER"),
        ):
            path.write_bytes(content)
            with self.subTest(reason=reason), self.assertRaises(ConfigurationReadError) as caught: self.load()
            self.assertEqual(reason, caught.exception.reason_code)

    def test_non_object_roots(self) -> None:
        for file_id in self.FILES:
            fixture = ProjectFixture()
            try:
                fixture.write(file_id, [])
                with self.subTest(file_id=file_id), self.assertRaises(ConfigurationValidationError) as caught:
                    load_configuration(fixture.root)
                self.assertEqual((file_id, "$", "NON_OBJECT_ROOT"),
                                 (caught.exception.file_id, caught.exception.field, caught.exception.reason_code))
            finally: fixture.close()

    def test_every_missing_key_and_unknown_key(self) -> None:
        schemas = (("system_config", SYSTEM), ("model_config", MODEL), ("database_config", DATABASE))
        for file_id, source in schemas:
            for key in source:
                fixture = ProjectFixture()
                try:
                    value = dict(source); value.pop(key); fixture.write(file_id, value)
                    with self.subTest(file_id=file_id, missing=key), self.assertRaises(ConfigurationValidationError) as caught:
                        load_configuration(fixture.root)
                    self.assertEqual((key, "MISSING_KEY"), (caught.exception.field, caught.exception.reason_code))
                finally: fixture.close()
            fixture = ProjectFixture()
            try:
                value = dict(source, zzz=1); fixture.write(file_id, value)
                with self.subTest(file_id=file_id), self.assertRaises(ConfigurationValidationError) as caught:
                    load_configuration(fixture.root)
                self.assertEqual(("$", "UNKNOWN_KEY"), (caught.exception.field, caught.exception.reason_code))
            finally: fixture.close()

    def test_nested_paths_missing_and_unknown_order(self) -> None:
        for missing in ("data", "logs", "runtime"):
            value = copy.deepcopy(SYSTEM); value["paths"].pop(missing); self.fixture.write("system_config", value)
            with self.subTest(missing=missing), self.assertRaises(ConfigurationValidationError) as caught: self.load()
            self.assertEqual((f"paths.{missing}", "MISSING_KEY"), (caught.exception.field, caught.exception.reason_code))
            self.fixture.write("system_config", SYSTEM)
        value = copy.deepcopy(SYSTEM); value["paths"]["extra"] = "x"; self.fixture.write("system_config", value)
        with self.assertRaises(ConfigurationValidationError) as caught: self.load()
        self.assertEqual(("paths", "UNKNOWN_KEY"), (caught.exception.field, caught.exception.reason_code))

    def test_exact_types_bool_is_not_number_and_constants(self) -> None:
        cases = (
            ("system_config", "project_id", 1, "INVALID_TYPE"),
            ("system_config", "project_id", "WRONG_PROJECT", "INVALID_VALUE"),
            ("system_config", "system_id", 1, "INVALID_TYPE"),
            ("system_config", "system_id", "WRONG_SYSTEM", "INVALID_VALUE"),
            ("system_config", "version", 1, "INVALID_TYPE"),
            ("system_config", "environment", 1, "INVALID_TYPE"),
            ("system_config", "environment", "testing", "INVALID_VALUE"),
            ("system_config", "environment", "production", "INVALID_VALUE"),
            ("system_config", "environment", "arbitrary", "INVALID_VALUE"),
            ("system_config", "paths", [], "INVALID_TYPE"),
            ("model_config", "model_system_enabled", 0, "INVALID_TYPE"),
            ("model_config", "model_system_enabled", True, "INVALID_VALUE"),
            ("model_config", "default_model", "x", "INVALID_VALUE"),
            ("model_config", "registry_path", 1, "INVALID_TYPE"),
            ("model_config", "registry_path", "other", "INVALID_VALUE"),
            ("model_config", "stage_note", 1, "INVALID_TYPE"),
            ("database_config", "database_system_enabled", 0, "INVALID_TYPE"),
            ("database_config", "database_system_enabled", False, "INVALID_VALUE"),
            ("database_config", "driver", None, "INVALID_TYPE"),
            ("database_config", "driver", "sqlite", "INVALID_VALUE"),
            ("database_config", "database_path", 1, "INVALID_TYPE"),
            ("database_config", "database_path", "other", "INVALID_VALUE"),
            ("database_config", "stage_note", 1, "INVALID_TYPE"),
        )
        sources = {"system_config": SYSTEM, "model_config": MODEL, "database_config": DATABASE}
        for file_id, field, bad, reason in cases:
            fixture = ProjectFixture()
            try:
                value = dict(sources[file_id]); value[field] = bad; fixture.write(file_id, value)
                with self.subTest(file_id=file_id, field=field), self.assertRaises(ConfigurationValidationError) as caught:
                    load_configuration(fixture.root)
                self.assertEqual((field, reason), (caught.exception.field, caught.exception.reason_code))
            finally: fixture.close()

    def test_system_path_exact_types_and_constants(self) -> None:
        for key in ("data", "logs", "runtime"):
            for bad, reason in ((1, "INVALID_TYPE"), ("other", "INVALID_VALUE")):
                value = copy.deepcopy(SYSTEM); value["paths"][key] = bad; self.fixture.write("system_config", value)
                with self.subTest(key=key, bad=bad), self.assertRaises(ConfigurationValidationError) as caught: self.load()
                self.assertEqual((f"paths.{key}", reason), (caught.exception.field, caught.exception.reason_code))
                self.fixture.write("system_config", SYSTEM)

    def test_recursive_normalized_secret_keys_precede_unknown(self) -> None:
        variants = ("secret", "Password", "pass_word", "passwd", "auth-token", "credential",
                    "credentials", "apiKey", "api_key", "access.key", "privateKey",
                    "client_secret", "accessToken", "refresh-token", "APIKey", "AccessToken",
                    "ClientSecret", "RefreshToken", "PrivateKey")
        for key in variants:
            value = copy.deepcopy(SYSTEM); value["unknown"] = [{key: "scalar"}]
            self.fixture.write("system_config", value)
            with self.subTest(key=key), self.assertRaises(ConfigurationValidationError) as caught: self.load()
            self.assertEqual(("system_config", "$recursive_key", "FORBIDDEN_SECRET_FIELD"),
                             (caught.exception.file_id, caught.exception.field, caught.exception.reason_code))
        self.fixture.write("system_config", SYSTEM)
        self.assertEqual(MODEL["registry_path"], self.load().model.registry_path)


class VersionAndNoteTests(FixtureTest):
    def test_version_exact_bytes_and_invalid_variants(self) -> None:
        invalid = (b"0.1.0", b"0.1.0\r\n", b"\xef\xbb\xbf0.1.0\n", b" 0.1.0\n", b"0.1.0 \n",
                   b"00.1.0\n", b"0.1.0\n\n", b"0.1.0\n1.0.0\n", "٠.١.٠\n".encode(), b"x\n")
        for content in invalid:
            (self.fixture.root / "VERSION").write_bytes(content)
            with self.subTest(content=content), self.assertRaises(ConfigurationValidationError) as caught: self.load()
            self.assertEqual(("version", "version", "INVALID_VERSION"),
                             (caught.exception.file_id, caught.exception.field, caught.exception.reason_code))

    def test_json_invalid_version_distinguished_from_valid_mismatch(self) -> None:
        value = dict(SYSTEM, version="01.0.0"); self.fixture.write("system_config", value)
        with self.assertRaises(ConfigurationValidationError) as caught: self.load()
        self.assertEqual(("system_config", "version", "INVALID_VERSION"),
                         (caught.exception.file_id, caught.exception.field, caught.exception.reason_code))
        value["version"] = "1.0.0"; self.fixture.write("system_config", value)
        with self.assertRaises(ConfigurationCompatibilityError) as caught2: self.load()
        self.assertEqual(("SYSTEM_VERSION_MATCHES_VERSION_FILE", "INVARIANT_FAILED"),
                         (caught2.exception.invariant, caught2.exception.reason_code))

    def test_stage_notes_unicode_policy_and_clean_alternates(self) -> None:
        invalid = ("", " leading", "trailing ", "x\nq", "x\u200bq", "x\ud800q", "x\ue000q", "x\u0378q")
        for file_id, source in (("model_config", MODEL), ("database_config", DATABASE)):
            for note in invalid:
                value = dict(source, stage_note=note); self.fixture.write(file_id, value)
                with self.subTest(file_id=file_id, category=unicodedata.category(note[1]) if len(note) > 1 else "empty"), self.assertRaises(ConfigurationValidationError) as caught:
                    self.load()
                self.assertEqual((file_id, "stage_note", "INVALID_NOTE"),
                                 (caught.exception.file_id, caught.exception.field, caught.exception.reason_code))
                self.fixture.write(file_id, source)
        self.fixture.write("model_config", dict(MODEL, stage_note="Clean\u00a0interior prose."))
        self.assertEqual("Clean\u00a0interior prose.", self.load().model.stage_note)


class FilesystemTests(FixtureTest):
    def test_ancestor_symlink_is_resolved_before_root_acquisition(self) -> None:
        ancestor = self.fixture.root.parent / f"{self.fixture.root.name}-ancestor-link"
        ancestor.symlink_to(self.fixture.root, target_is_directory=True)
        try:
            loader = ConfigurationLoader(ancestor)
            bundle = loader.load()
            self.assertEqual(self.fixture.root.resolve(), loader.project_root)
            self.assertEqual("CONTINUUM", bundle.system.system_id)
        finally:
            ancestor.unlink()

    def test_final_root_replacement_before_descriptor_acquisition_is_outside_guarantee(self) -> None:
        original = self.fixture.root
        moved = original.parent / f"{original.name}-moved-before-open"
        real_resolve = Path.resolve
        replaced = False
        def replace_after_resolve(path: Path, *args, **kwargs):
            nonlocal replaced
            result = real_resolve(path, *args, **kwargs)
            if path == original and not replaced:
                replaced = True
                original.rename(moved); original.mkdir()
            return result
        try:
            with patch("CORE.configuration_loader.Path.resolve", autospec=True, side_effect=replace_after_resolve):
                with self.assertRaises(ConfigurationRootError) as caught: load_configuration(original)
            self.assertEqual("CONFIG_DIRECTORY_MISSING", caught.exception.reason_code)
        finally:
            if original.exists(): original.rmdir()
            if moved.exists(): moved.rename(original)

    def test_held_root_descriptor_reads_fixed_inputs_after_root_rename(self) -> None:
        original = self.fixture.root
        moved = original.parent / f"{original.name}-moved-after-open"
        real_open = os.open
        replaced = False
        records: list[logging.LogRecord] = []
        class Capture(logging.Handler):
            def emit(self, record): records.append(record)
        logger = logging.getLogger("stage2.held-root"); logger.handlers.clear(); logger.addHandler(Capture()); logger.propagate = False
        logger.setLevel(logging.INFO)
        def rename_after_root_open(path, flags, *args, **kwargs):
            nonlocal replaced
            descriptor = real_open(path, flags, *args, **kwargs)
            if not replaced and os.fspath(path) == os.fspath(original):
                replaced = True
                original.rename(moved); original.mkdir()
            return descriptor
        try:
            with patch("CORE.configuration_loader.os.open", side_effect=rename_after_root_open) as mocked_open, \
                 patch("CORE.configuration_loader.os.supports_dir_fd", {mocked_open}):
                with self.assertRaises(ConfigurationCompatibilityError) as caught:
                    load_configuration(original, logger=logger)
            self.assertEqual("REQUIRED_DIRECTORY_MISSING", caught.exception.reason_code)
            validated = [record.file_id for record in records if getattr(record, "event", None) == "configuration.file_validated"]
            self.assertEqual(["system_config", "model_config", "database_config", "version"], validated)
        finally:
            if original.exists(): original.rmdir()
            if moved.exists(): moved.rename(original)

    def test_capability_requirements_fail_closed_independently(self) -> None:
        cases = [
            patch("CORE.configuration_loader.os.O_CLOEXEC", 0),
            patch("CORE.configuration_loader.os.O_NOFOLLOW", 0),
            patch("CORE.configuration_loader.os.O_DIRECTORY", 0),
            patch("CORE.configuration_loader.os.O_RDONLY", "0"),
            patch("CORE.configuration_loader.os.fstat", None),
            patch("CORE.configuration_loader.os.read", None),
            patch("CORE.configuration_loader.os.close", None),
            patch("CORE.configuration_loader.os.open", None),
            patch("CORE.configuration_loader.os.supports_dir_fd", set()),
        ]
        for index, context in enumerate(cases):
            with self.subTest(index=index), context, patch("CORE.configuration_loader.Path.resolve") as resolve:
                with self.assertRaises(ConfigurationRootError) as caught: self.load()
                self.assertEqual("UNSUPPORTED_SAFE_OPEN", caught.exception.reason_code)
                resolve.assert_not_called()

    def test_zero_o_rdonly_is_supported(self) -> None:
        self.assertEqual(0, os.O_RDONLY)
        self.assertEqual("CONTINUUM", self.load().system.system_id)

    def test_root_resolution_cycle_is_sanitized_chained_and_not_logged_before_resolution(self) -> None:
        records: list[logging.LogRecord] = []
        class Capture(logging.Handler):
            def emit(self, record): records.append(record)
        logger = logging.getLogger("stage2.cycle"); logger.handlers.clear(); logger.addHandler(Capture()); logger.propagate = False
        cause = RuntimeError("/sensitive/root/cycle")
        with patch("CORE.configuration_loader.Path.resolve", side_effect=cause):
            with self.assertRaises(ConfigurationRootError) as caught:
                load_configuration(self.fixture.root, logger=logger)
        self.assertEqual("SYMLINK_REJECTED", caught.exception.reason_code)
        self.assertIs(cause, caught.exception.cause); self.assertIs(cause, caught.exception.__cause__)
        self.assertNotIn("/sensitive", str(caught.exception))
        self.assertFalse(any(getattr(record, "event", None) == "configuration.load_begin" for record in records))

    def test_default_module_anchor_resolution_failure_is_sanitized(self) -> None:
        cause = RuntimeError("/private/module/path")
        with patch("CORE.configuration_loader.Path.resolve", side_effect=cause):
            with self.assertRaises(ConfigurationRootError) as caught: ConfigurationLoader().load()
        self.assertEqual("SYMLINK_REJECTED", caught.exception.reason_code)
        self.assertIs(cause, caught.exception.cause); self.assertIs(cause, caught.exception.__cause__)
        self.assertNotIn("/private", str(caught.exception))

    def test_exact_errno_mapping_helpers_and_sanitized_causes(self) -> None:
        root_expected = {errno.ENOENT: "ROOT_MISSING", errno.ENOTDIR: "ROOT_NOT_DIRECTORY",
                         errno.ELOOP: "SYMLINK_REJECTED", errno.EACCES: "ROOT_ACCESS_FAILED", errno.EIO: "ROOT_ACCESS_FAILED"}
        config_expected = {errno.ENOENT: "CONFIG_DIRECTORY_MISSING", errno.ENOTDIR: "CONFIG_DIRECTORY_NOT_DIRECTORY",
                           errno.ELOOP: "SYMLINK_REJECTED", errno.EACCES: "ROOT_ACCESS_FAILED", errno.EIO: "ROOT_ACCESS_FAILED"}
        file_expected = {errno.ENOENT: "MISSING_FILE", errno.ENOTDIR: "NOT_REGULAR_FILE",
                         errno.ELOOP: "SYMLINK_REJECTED", errno.EACCES: "READ_FAILED", errno.EIO: "READ_FAILED"}
        for code in root_expected:
            error = OSError(code, "localized secret")
            root = ConfigurationLoader._root_open_error(error)
            config = ConfigurationLoader._config_open_error(error)
            fixed = ConfigurationLoader._file_error("system_config", error)
            self.assertEqual(root_expected[code], root.reason_code); self.assertIs(error, root.cause)
            self.assertEqual(config_expected[code], config.reason_code); self.assertIs(error, config.cause)
            self.assertEqual(file_expected[code], fixed.reason_code); self.assertIs(error, fixed.cause)
            self.assertNotIn("localized secret", str(root)); self.assertNotIn("localized secret", str(fixed))

    def test_actual_root_open_errno_is_mapped_and_chained(self) -> None:
        for code, reason in ((errno.ENOENT, "ROOT_MISSING"), (errno.ENOTDIR, "ROOT_NOT_DIRECTORY"),
                             (errno.ELOOP, "SYMLINK_REJECTED"), (errno.EACCES, "ROOT_ACCESS_FAILED"), (errno.EIO, "ROOT_ACCESS_FAILED")):
            cause = OSError(code, "private")
            with patch("CORE.configuration_loader.os.open", side_effect=cause) as mocked_open, \
                 patch("CORE.configuration_loader.os.supports_dir_fd", {mocked_open}):
                with self.subTest(code=code), self.assertRaises(ConfigurationRootError) as caught: self.load()
            self.assertEqual(reason, caught.exception.reason_code); self.assertIs(cause, caught.exception.cause)
            self.assertIs(cause, caught.exception.__cause__)

    def test_actual_config_and_fixed_open_errno_are_mapped_and_chained(self) -> None:
        real_open = os.open
        tables = (
            ("CONFIG", ConfigurationRootError,
             {errno.ENOENT: "CONFIG_DIRECTORY_MISSING", errno.ENOTDIR: "CONFIG_DIRECTORY_NOT_DIRECTORY",
              errno.ELOOP: "SYMLINK_REJECTED", errno.EACCES: "ROOT_ACCESS_FAILED", errno.EIO: "ROOT_ACCESS_FAILED"}),
            ("system_config.json", ConfigurationReadError,
             {errno.ENOENT: "MISSING_FILE", errno.ENOTDIR: "NOT_REGULAR_FILE",
              errno.ELOOP: "SYMLINK_REJECTED", errno.EACCES: "READ_FAILED", errno.EIO: "READ_FAILED"}),
        )
        for target, exception_type, mapping in tables:
            for code, reason in mapping.items():
                cause = OSError(code, "private")
                def failing(path, flags, *args, **kwargs):
                    if os.fspath(path) == target: raise cause
                    return real_open(path, flags, *args, **kwargs)
                with patch("CORE.configuration_loader.os.open", side_effect=failing) as mocked_open, \
                     patch("CORE.configuration_loader.os.supports_dir_fd", {mocked_open}):
                    with self.subTest(target=target, code=code), self.assertRaises(exception_type) as caught: self.load()
                self.assertEqual(reason, caught.exception.reason_code); self.assertIs(cause, caught.exception.cause)
                self.assertIs(cause, caught.exception.__cause__)

    def test_all_acquired_descriptors_are_closed_once_on_success_and_failure(self) -> None:
        real_close = os.close; closed: list[int] = []
        def observed(fd: int) -> None: closed.append(fd); real_close(fd)
        with patch("CORE.configuration_loader.os.close", side_effect=observed): self.load()
        self.assertEqual(6, len(closed))
        closed.clear(); (self.fixture.root / "CONFIG/system_config.json").write_bytes(b"{")
        with patch("CORE.configuration_loader.os.close", side_effect=observed):
            with self.assertRaises(ConfigurationReadError): self.load()
        self.assertEqual(3, len(closed))

    def test_missing_nonregular_and_symlink_fixed_inputs(self) -> None:
        target = self.fixture.root / "CONFIG/system_config.json"
        target.unlink()
        with self.assertRaises(ConfigurationReadError) as caught: self.load()
        self.assertEqual(("system_config", "MISSING_FILE"), (caught.exception.file_id, caught.exception.reason_code))
        target.mkdir()
        with self.assertRaises(ConfigurationReadError) as caught2: self.load()
        self.assertEqual("NOT_REGULAR_FILE", caught2.exception.reason_code)
        target.rmdir(); target.symlink_to(self.fixture.root / "VERSION")
        with self.assertRaises(ConfigurationReadError) as caught3: self.load()
        self.assertEqual("SYMLINK_REJECTED", caught3.exception.reason_code)

    def test_missing_non_directory_and_symlink_config(self) -> None:
        shutil.rmtree(self.fixture.root / "CONFIG")
        with self.assertRaises(ConfigurationRootError) as caught: self.load()
        self.assertEqual("CONFIG_DIRECTORY_MISSING", caught.exception.reason_code)
        (self.fixture.root / "CONFIG").write_text("x")
        with self.assertRaises(ConfigurationRootError) as caught2: self.load()
        self.assertEqual("CONFIG_DIRECTORY_NOT_DIRECTORY", caught2.exception.reason_code)
        (self.fixture.root / "CONFIG").unlink(); outside = self.fixture.root / "outside"; outside.mkdir()
        (self.fixture.root / "CONFIG").symlink_to(outside, target_is_directory=True)
        with self.assertRaises(ConfigurationRootError) as caught3: self.load()
        self.assertIn(caught3.exception.reason_code, {"SYMLINK_REJECTED", "CONFIG_DIRECTORY_NOT_DIRECTORY"})

    def test_root_missing_and_not_directory(self) -> None:
        missing = self.fixture.root / "missing"
        with self.assertRaises(ConfigurationRootError) as caught: load_configuration(missing)
        self.assertEqual("ROOT_MISSING", caught.exception.reason_code)
        regular = self.fixture.root / "regular"; regular.write_text("x")
        with self.assertRaises(ConfigurationRootError) as caught2: load_configuration(regular)
        self.assertEqual("ROOT_NOT_DIRECTORY", caught2.exception.reason_code)

    def test_required_directories_and_parents(self) -> None:
        for name in ("DATA", "LOGS", "RUNTIME", "MODEL_SYSTEM"):
            fixture = ProjectFixture()
            try:
                (fixture.root / name).rmdir()
                with self.subTest(name=name), self.assertRaises(ConfigurationCompatibilityError) as caught:
                    load_configuration(fixture.root)
                self.assertEqual("REQUIRED_DIRECTORY_MISSING", caught.exception.reason_code)
            finally: fixture.close()

    def test_symlinked_configured_component_is_rejected(self) -> None:
        outside = self.fixture.root / "outside"; outside.mkdir()
        (self.fixture.root / "DATA").rmdir(); (self.fixture.root / "DATA").symlink_to(outside, target_is_directory=True)
        with self.assertRaises(ConfigurationCompatibilityError) as caught: self.load()
        self.assertEqual(("CONFIGURED_PATHS_CONFINED", "PATH_OUTSIDE_ROOT"),
                         (caught.exception.invariant, caught.exception.reason_code))

    def test_optional_final_database_and_model_targets_are_inspected_but_never_opened(self) -> None:
        database = self.fixture.root / "DATA/continuum.db"
        registry = self.fixture.root / "MODEL_SYSTEM/model_registry.json"
        database.write_text("not opened"); registry.write_text("not opened")
        real_open = os.open; opened: list[str] = []
        def observed(path, flags, *args, **kwargs): opened.append(os.fspath(path)); return real_open(path, flags, *args, **kwargs)
        with patch("CORE.configuration_loader.os.open", side_effect=observed) as mocked_open, \
             patch("CORE.configuration_loader.os.supports_dir_fd", {mocked_open}): self.load()
        self.assertNotIn("continuum.db", opened); self.assertNotIn("model_registry.json", opened)
        database.unlink(); database.symlink_to(self.fixture.root / "VERSION")
        with self.assertRaises(ConfigurationCompatibilityError) as caught: self.load()
        self.assertEqual(("CONFIGURED_PATHS_CONFINED", "PATH_OUTSIDE_ROOT"),
                         (caught.exception.invariant, caught.exception.reason_code))
        database.unlink(); registry.unlink(); registry.symlink_to(self.fixture.root / "VERSION")
        with self.assertRaises(ConfigurationCompatibilityError) as caught2: self.load()
        self.assertEqual("PATH_OUTSIDE_ROOT", caught2.exception.reason_code)

    def test_optional_target_failure_precedes_later_version_and_model_checks(self) -> None:
        value = dict(SYSTEM, version="1.0.0"); self.fixture.write("system_config", value)
        database = self.fixture.root / "DATA/continuum.db"
        database.symlink_to(self.fixture.root / "VERSION")
        with self.assertRaises(ConfigurationCompatibilityError) as caught: self.load()
        self.assertEqual(("CONFIGURED_PATHS_CONFINED", "PATH_OUTSIDE_ROOT"),
                         (caught.exception.invariant, caught.exception.reason_code))
        database.unlink()
        registry = self.fixture.root / "MODEL_SYSTEM/model_registry.json"
        registry.symlink_to(self.fixture.root / "VERSION")
        with self.assertRaises(ConfigurationCompatibilityError) as caught2: self.load()
        self.assertEqual("CONFIGURED_PATHS_CONFINED", caught2.exception.invariant)

    def test_defensive_cross_invariant_branches_via_typed_seam(self) -> None:
        loader = ConfigurationLoader(self.fixture.root)
        system = SystemConfig("SSI_SELF_DEVELOPMENT_ENGINE", "CONTINUUM", "0.1.0", "development",
                              SystemPaths("DATA", "LOGS", "RUNTIME"))
        model = ModelConfig(False, None, "MODEL_SYSTEM/model_registry.json", "Clean note.")
        database = DatabaseConfig(True, "sqlite3", "DATA/continuum.db", "Clean note.")
        cases = (
            (model, DatabaseConfig(True, "sqlite3", "LOGS/continuum.db", "Clean note."),
             "DATABASE_PATH_PARENT_MATCHES_DATA"),
            (ModelConfig(False, None, "DATA/model_registry.json", "Clean note."), database,
             "MODEL_REGISTRY_PARENT_MATCHES_MODEL_SYSTEM"),
            (ModelConfig(True, None, "MODEL_SYSTEM/model_registry.json", "Clean note."), database,
             "DISABLED_MODEL_GATE"),
            (model, DatabaseConfig(False, "sqlite3", "DATA/continuum.db", "Clean note."),
             "ACTIVE_DATABASE_GATE"),
        )
        for candidate_model, candidate_database, invariant in cases:
            with self.subTest(invariant=invariant), self.assertRaises(ConfigurationCompatibilityError) as caught:
                loader._compatibility(self.fixture.root, system, candidate_model, candidate_database, "0.1.0")
            self.assertEqual((invariant, "INVARIANT_FAILED"),
                             (caught.exception.invariant, caught.exception.reason_code))

    def test_configured_path_resolve_cycle_maps_to_closed_compatibility_error(self) -> None:
        cause = RuntimeError("/secret/path/cycle")
        with patch("CORE.configuration_loader.Path.resolve", side_effect=cause):
            with self.assertRaises(ConfigurationCompatibilityError) as caught:
                ConfigurationLoader._inspect(self.fixture.root, ("DATA",), require_directory=True)
        self.assertEqual(("CONFIGURED_PATHS_CONFINED", "PATH_OUTSIDE_ROOT"),
                         (caught.exception.invariant, caught.exception.reason_code))
        self.assertIs(cause, caught.exception.__cause__); self.assertNotIn("secret", str(caught.exception))

    def test_all_rejected_configured_path_syntaxes(self) -> None:
        invalid = ("", "/absolute", ".", "..", "DATA/.", "DATA/..", "DATA//file",
                   "DATA\\file", "DATA/\x00file", "../escape", "DATA/../../escape")
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ConfigurationCompatibilityError) as caught:
                ConfigurationLoader._safe_syntax(value, "CONFIGURED_PATHS_CONFINED")
            self.assertEqual(("CONFIGURED_PATHS_CONFINED", "UNSAFE_PATH"),
                             (caught.exception.invariant, caught.exception.reason_code))

    def test_each_input_opened_once_and_reads_to_real_eof(self) -> None:
        real_open, real_read = os.open, os.read
        opened: list[object] = []; reads: dict[int, int] = {}
        def observed_open(path, flags, *args, **kwargs):
            descriptor = real_open(path, flags, *args, **kwargs); opened.append(path); return descriptor
        def short_read(fd: int, size: int) -> bytes:
            reads[fd] = reads.get(fd, 0) + 1
            return real_read(fd, min(size, 3))
        with patch("CORE.configuration_loader.os.open", side_effect=observed_open) as mocked_open, \
             patch("CORE.configuration_loader.os.read", side_effect=short_read), \
             patch("CORE.configuration_loader.os.supports_dir_fd", {mocked_open}): self.load()
        for name in ("system_config.json", "model_config.json", "database_config.json", "VERSION"):
            self.assertEqual(1, opened.count(name))
        self.assertTrue(all(count >= 2 for count in reads.values()))

    def test_exact_flags_and_dir_fd_relationships(self) -> None:
        real_open = os.open; calls: list[tuple[object, int, object]] = []
        def observed(path, flags, *args, **kwargs):
            calls.append((path, flags, kwargs.get("dir_fd"))); return real_open(path, flags, *args, **kwargs)
        with patch("CORE.configuration_loader.os.open", side_effect=observed) as mocked_open, \
             patch("CORE.configuration_loader.os.supports_dir_fd", {mocked_open}): self.load()
        directory_flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_DIRECTORY
        file_flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
        self.assertEqual(directory_flags, calls[0][1]); self.assertIsNone(calls[0][2])
        self.assertEqual(("CONFIG", directory_flags), calls[1][:2]); self.assertIsNotNone(calls[1][2])
        for _, flags, directory_fd in calls[2:]: self.assertEqual(file_flags, flags); self.assertIsNotNone(directory_fd)

    def test_unsupported_safe_open_precedes_root_access(self) -> None:
        with patch("CORE.configuration_loader.os.read", new=None), patch("CORE.configuration_loader.Path.resolve") as resolve:
            with self.assertRaises(ConfigurationRootError) as caught: self.load()
        self.assertEqual("UNSUPPORTED_SAFE_OPEN", caught.exception.reason_code); resolve.assert_not_called()

    def test_fixed_failure_precedence(self) -> None:
        (self.fixture.root / "CONFIG/system_config.json").write_bytes(b"{")
        (self.fixture.root / "CONFIG/model_config.json").unlink()
        with self.assertRaises(ConfigurationReadError) as caught: self.load()
        self.assertEqual(("system_config", "INVALID_JSON"), (caught.exception.file_id, caught.exception.reason_code))


class LoggingAndBoundaryTests(FixtureTest):
    def test_tested_failures_use_only_closed_contract_vocabularies(self) -> None:
        file_ids = {"system_config", "model_config", "database_config", "version"}
        fields = {"$", "$recursive_key", "project_id", "system_id", "version", "environment", "paths",
                  "paths.data", "paths.logs", "paths.runtime", "model_system_enabled", "default_model",
                  "registry_path", "stage_note", "database_system_enabled", "driver", "database_path"}
        invariants = {"SYSTEM_VERSION_MATCHES_VERSION_FILE", "SYSTEM_PATH_DIRECTORIES_EXIST",
                      "DATABASE_PATH_PARENT_MATCHES_DATA", "MODEL_REGISTRY_PARENT_MATCHES_MODEL_SYSTEM",
                      "CONFIGURED_PATHS_CONFINED", "ACTIVE_DATABASE_GATE", "DISABLED_MODEL_GATE"}
        reasons = {"ROOT_MISSING", "ROOT_NOT_DIRECTORY", "ROOT_ACCESS_FAILED", "CONFIG_DIRECTORY_MISSING",
                   "CONFIG_DIRECTORY_NOT_DIRECTORY", "UNSUPPORTED_SAFE_OPEN", "MISSING_FILE", "SYMLINK_REJECTED",
                   "NOT_REGULAR_FILE", "READ_FAILED", "INVALID_ENCODING", "INVALID_JSON", "DUPLICATE_KEY",
                   "NONFINITE_NUMBER", "NON_OBJECT_ROOT", "MISSING_KEY", "UNKNOWN_KEY", "INVALID_TYPE",
                   "INVALID_VALUE", "INVALID_VERSION", "INVALID_NOTE", "FORBIDDEN_SECRET_FIELD", "UNSAFE_PATH",
                   "PATH_OUTSIDE_ROOT", "REQUIRED_DIRECTORY_MISSING", "INVARIANT_FAILED"}
        errors: list[Exception] = []
        scenarios = (
            lambda: load_configuration(self.fixture.root / "missing"),
            lambda: ConfigurationLoader._parse_json(b"{", "system_config"),
            lambda: ConfigurationLoader._system(dict(SYSTEM, environment="arbitrary")),
            lambda: ConfigurationLoader._safe_syntax("../escape", "CONFIGURED_PATHS_CONFINED"),
        )
        for operation in scenarios:
            try: operation()
            except Exception as error: errors.append(error)
        self.assertEqual(4, len(errors))
        for error in errors:
            if hasattr(error, "file_id"): self.assertIn(error.file_id, file_ids)
            if hasattr(error, "field"): self.assertIn(error.field, fields)
            if hasattr(error, "invariant"): self.assertIn(error.invariant, invariants)
            if hasattr(error, "reason_code"): self.assertIn(error.reason_code, reasons)

    def test_normal_logging_events_subclass_and_no_leakage(self) -> None:
        records: list[logging.LogRecord] = []
        class Logger(logging.Logger): pass
        class Capture(logging.Handler):
            def emit(self, record): records.append(record)
        logger = Logger("stage2", logging.DEBUG); logger.addHandler(Capture()); logger.propagate = False
        bundle = load_configuration(self.fixture.root, logger=logger)
        self.assertEqual("CONTINUUM", bundle.system.system_id)
        events = [record.event for record in records]
        self.assertEqual("configuration.load_begin", events[0])
        self.assertEqual(4, events.count("configuration.file_validated"))
        self.assertEqual("configuration.load_success", events[-1])
        allowed = {"event", "file_id", "field", "reason_code"}
        standard = set(logging.makeLogRecord({}).__dict__)
        for record in records:
            self.assertLessEqual(set(record.__dict__) - standard, allowed)
            text = record.getMessage()
            self.assertNotIn(str(self.fixture.root), text); self.assertNotIn("CONTINUUM", text)

    def test_failure_logging_sanitized_and_root_unchanged(self) -> None:
        records: list[logging.LogRecord] = []
        class Capture(logging.Handler):
            def emit(self, record): records.append(record)
        logger = logging.getLogger("stage2.failure"); logger.handlers.clear(); logger.addHandler(Capture()); logger.propagate = False
        root = logging.getLogger(); before = (root.level, tuple(root.handlers))
        value = dict(SYSTEM, evil_unknown="sensitive-value"); self.fixture.write("system_config", value)
        with self.assertRaises(ConfigurationValidationError): load_configuration(self.fixture.root, logger=logger)
        self.assertEqual(before, (root.level, tuple(root.handlers)))
        failed = records[-1]; self.assertEqual("configuration.load_failed", failed.event)
        self.assertEqual("UNKNOWN_KEY", failed.reason_code)
        self.assertNotIn("evil_unknown", failed.getMessage()); self.assertNotIn("sensitive-value", failed.getMessage())

    def test_failure_logging_classes_are_closed_and_all_or_nothing(self) -> None:
        cases = (
            ("root", ConfigurationRootError, "ROOT_MISSING"),
            ("read", ConfigurationReadError, "INVALID_JSON"),
            ("validation", ConfigurationValidationError, "INVALID_VALUE"),
            ("compatibility", ConfigurationCompatibilityError, "INVARIANT_FAILED"),
        )
        for kind, exception_type, reason in cases:
            fixture = ProjectFixture(); records: list[logging.LogRecord] = []
            class Capture(logging.Handler):
                def emit(self, record): records.append(record)
            logger = logging.getLogger(f"stage2.closed.{kind}"); logger.handlers.clear(); logger.addHandler(Capture()); logger.propagate = False
            try:
                root = fixture.root
                if kind == "root": root = root / "missing"
                elif kind == "read": (root / "CONFIG/system_config.json").write_bytes(b"{")
                elif kind == "validation": fixture.write("system_config", dict(SYSTEM, environment="testing"))
                else: fixture.write("system_config", dict(SYSTEM, version="1.0.0"))
                loader = ConfigurationLoader(root, logger=logger)
                with self.subTest(kind=kind), self.assertRaises(exception_type) as caught: loader.load()
                self.assertEqual(reason, caught.exception.reason_code)
                self.assertEqual("configuration.load_failed", records[-1].event)
                self.assertEqual(reason, records[-1].reason_code)
                self.assertNotIn("configuration.load_success", [getattr(record, "event", None) for record in records])
            finally: fixture.close()

    def test_no_forbidden_imports_or_write_apis(self) -> None:
        path = PROJECT_ROOT / "CORE/configuration_loader.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import): imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module: imported.add(node.module.split(".")[0])
        forbidden = {"runtime", "system_core", "DATABASE", "MODEL_SYSTEM", "MESSAGE_SYSTEM", "AGENT_SYSTEM",
                     "TASK_SYSTEM", "MEMORY_SYSTEM", "KNOWLEDGE_SYSTEM", "API", "WORKFLOW_ENGINE", "SECURITY", "EVOLUTION_ENGINE"}
        self.assertFalse(imported & forbidden)
        source = path.read_text(encoding="utf-8")
        for name in ("write_text", "write_bytes", "os.environ", "getenv", "basicConfig"):
            self.assertNotIn(name, source)

    def test_only_fixed_production_files_are_acquired(self) -> None:
        real_open = os.open; paths: list[str] = []
        def observed(path, flags, *args, **kwargs): paths.append(os.fspath(path)); return real_open(path, flags, *args, **kwargs)
        with patch("CORE.configuration_loader.os.open", side_effect=observed) as mocked_open, \
             patch("CORE.configuration_loader.os.supports_dir_fd", {mocked_open}): self.load()
        names = [Path(path).name for path in paths]
        self.assertNotIn("runtime_config.json", names); self.assertNotIn("current_build_state.json", names)
        self.assertEqual(1, names.count("system_config.json")); self.assertEqual(1, names.count("VERSION"))
        self.assertFalse((self.fixture.root / "DATA/continuum.db").exists())
        self.assertFalse((self.fixture.root / "MODEL_SYSTEM/model_registry.json").exists())


if __name__ == "__main__":
    unittest.main()
