# STAGE 2 CONTROLLED CONFIGURATION CONTRACT

```text
contract_id: STAGE2_CONTROLLED_CONFIGURATION_CONTRACT
contract_version: 1.3.0
stage: STAGE_2_CONFIGURATION_SYSTEM
proposed_substage: STAGE_2_CONTROLLED_CONFIGURATION
substage_origin: CONTROLLER_DEFINED
source_substage_claim: NONE
scope: DESIGN_ONLY
implementation_authorized: false
supersedes: STAGE2_CONTROLLED_CONFIGURATION_CONTRACT v1.2.0
legacy_14b_resolution: CONTINUUM_PROGRAMMING_TEAM_VIA_00A_00B
```

`STAGE_2_CONTROLLED_CONFIGURATION` oraz wszystkie nowe nazwy kodowe są decyzjami controllera, nie nazwami pochodzącymi z dokumentów źródłowych.

## 1. Scope decision

Stage 2 wymaga minimalnego wykonywalnego loadera/validatora, ponieważ sama obecność trzech placeholderów JSON nie zapewnia centralnie kontrolowanych ustawień.

Zakres:

- walidacja trzech wiążących plików;
- cross-file validation;
- utworzenie niemutowalnego typed bundle;
- fail-closed errors;
- brak zapisu, reloadu, środowiska, sekretów i aktywacji przyszłych systemów.

Poza zakresem:

- Stage 3 database implementation;
- Stage 10 model implementation;
- runtime overrides;
- dynamic configuration;
- Secret Manager;
- environment profiles;
- config persistence, backup, version history i recovery.

## 2. Code location

Nowy plik:

```text
CORE/configuration_loader.py
```

Provenance:

```text
directory: controller-defined integration location
filename: controller-defined implementation detail
source requirement: central configuration management
literal source filename claim: NONE
```

Uzasadnienie:

- `CONFIG/` pozostaje data-only;
- loader jest kodem infrastrukturalnym używanym przez system;
- istniejące cztery pliki Core pozostają chronione i nie są modyfikowane;
- nowy plik jest wyraźnym dodatkiem Stage 2, nie retrospektywną zmianą Stage 1.

## 3. Binding inputs

Produkcyjny loader czyta wyłącznie:

```text
CONFIG/system_config.json
CONFIG/model_config.json
CONFIG/database_config.json
VERSION
```

Nie czyta produkcyjnie:

```text
CONFIG/runtime_config.json
RUNTIME/current_build_state.json
environment variables
.env files
other CONFIG files
future subsystem files
```

Kompatybilność `RuntimeSettings`, `SystemCore` i `main.py` jest sprawdzana wyłącznie przez testy integracyjne/regresyjne. Nie stanowi produkcyjnego invariant loadera.

## 4. JSON schemas

Wspólne zasady:

- UTF-8 bez BOM;
- root musi być JSON object;
- duplicate keys są odrzucane na każdym poziomie;
- `NaN`, `Infinity` i `-Infinity` są odrzucane;
- unknown keys są odrzucane;
- typy są dokładne;
- `bool` nie jest liczbą;
- nie ma defaultów ani automatycznej korekty danych.

Wszystkie porównania kluczy i wartości są case-sensitive. Loader nie wykonuje
Unicode normalization, whitespace normalization ani string coercion.

### `system_config.json`

Exact keys:

```text
project_id
system_id
version
environment
paths
```

Contract:

```text
project_id:
  exact str: SSI_SELF_DEVELOPMENT_ENGINE

system_id:
  exact str: CONTINUUM

version:
  exact str
  ASCII format: MAJOR.MINOR.PATCH
  must equal normalized VERSION value defined below

environment:
  exact str
  required Stage 2 v1 value: development

paths:
  exact object keys: data, logs, runtime

paths.data:
  bootstrap compatibility constant: DATA

paths.logs:
  bootstrap compatibility constant: LOGS

paths.runtime:
  bootstrap compatibility constant: RUNTIME
```

Environment decision:

```text
Stage 2 v1 supports development only.
```

Uzasadnienie: obecny system nie posiada profile loadera, environment precedence ani produkcyjnych/testowych konfiguracji. Akceptowanie `testing` lub `production` sugerowałoby niewdrożone zachowanie. Rozszerzenie enum wymaga późniejszego kontraktu.

Wartości ścieżek są bootstrap compatibility constants, nie ogólnymi polami konfigurowalnymi w v1. Ich zmiana jest odrzucana.

### `model_config.json`

Exact keys:

```text
model_system_enabled
default_model
registry_path
stage_note
```

Contract:

```text
model_system_enabled:
  exact bool
  required: false

default_model:
  required: null

registry_path:
  bootstrap compatibility constant:
    MODEL_SYSTEM/model_registry.json

stage_note:
  exact str
  nonempty
  first and last code point must not satisfy str.isspace()
  no code point in Unicode General Categories:
    Cc, Cf, Cs, Co, Cn
```

Treść `stage_note` nie jest pinowana do konkretnego zdania.

`registry_path` nie jest ogólnie konfigurowalnym Stage 2 path. Jest bootstrap compatibility constant zachowującym obecne odroczenie Stage 10.

### `database_config.json`

Exact keys:

```text
database_system_enabled
driver
database_path
stage_note
```

Contract:

```text
database_system_enabled:
  exact bool
  required: false

driver:
  required: null

database_path:
  bootstrap compatibility constant:
    DATA/continuum.db

stage_note:
  exact str
  nonempty
  first and last code point must not satisfy str.isspace()
  no code point in Unicode General Categories:
    Cc, Cf, Cs, Co, Cn
```

Treść `stage_note` nie jest pinowana.

`database_path` jest bootstrap compatibility constant, a nie aktywnym connection setting. Loader nie tworzy ani nie otwiera bazy.

## 5. Cross-input invariants

Bundle jest zwracany tylko, gdy:

1. `system.project_id == SSI_SELF_DEVELOPMENT_ENGINE`.
2. `system.system_id == CONTINUUM`.
3. `system.version == normalized VERSION value`.
4. `system.environment == development`.
5. `system.paths` odpowiadają istniejącym katalogom `DATA`, `LOGS`, `RUNTIME`.
6. Parent `database.database_path` odpowiada `system.paths.data`.
7. Parent model registry odpowiada `MODEL_SYSTEM`.
8. Database gate jest `false`, a driver `null`.
9. Model gate jest `false`, a default model `null`.
10. Wszystkie ścieżki są względne, ograniczone do project root i przechodzą reguły symlink confinement.
11. Wszystkie wymagane notes spełniają ograniczenia tekstowe.
12. Nie wykryto zabronionej nazwy pola sekretu.

Nie ma produkcyjnego invariant dotyczącego `runtime_config.json`.

## 6. Public API

### Types

```python
from dataclasses import dataclass
from pathlib import Path
import logging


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
    driver: None
    database_path: str
    stage_note: str


@dataclass(frozen=True, slots=True)
class ConfigurationBundle:
    system: SystemConfig
    model: ModelConfig
    database: DatabaseConfig

    def get(self, key: str) -> object: ...
```

`project_root` nie jest częścią `ConfigurationBundle` i nie jest dostępny przez `get()`.

### Loader

```python
class ConfigurationLoader:
    def __init__(
        self,
        project_root: Path | None = None,
        *,
        logger: logging.Logger | None = None,
    ) -> None: ...

    @property
    def project_root(self) -> Path: ...

    def load(self) -> ConfigurationBundle: ...


def load_configuration(
    project_root: Path | None = None,
    *,
    logger: logging.Logger | None = None,
) -> ConfigurationBundle: ...
```

Exact behavior:

- `project_root=None` wyznacza root względem `configuration_loader.py`;
- jawny root musi mieć dokładny typ `Path`;
- logger akceptuje `logging.Logger` i jego subclasses przez `isinstance`;
- każdy input ma dokładnie jedno otwarcie/acquisition na wywołanie `load()` i
  jedno kompletne zużycie strumienia bajtów do EOF; kompletne zużycie może
  wymagać wielu kolejnych chunków `os.read`;
- nie ma cache;
- walidacja jest all-or-nothing;
- loader zwraca tylko zwalidowany immutable bundle;
- loader nie udostępnia raw mappings;
- loader nie aktualizuje, nie zapisuje i nie stosuje konfiguracji do Core lub przyszłych systemów.

### `ConfigurationBundle.get()`

Exact key contract:

- `type(key) is str`; inaczej `TypeError`;
- klucz nie jest trimowany;
- klucz nie jest case-normalized;
- klucz musi dokładnie odpowiadać jednej z poniższych wartości:

```text
system.project_id
system.system_id
system.version
system.environment
system.paths.data
system.paths.logs
system.paths.runtime
model.model_system_enabled
model.default_model
model.registry_path
model.stage_note
database.database_system_enabled
database.driver
database.database_path
database.stage_note
```

Pusty, nieznany, inaczej zapisany lub otoczony whitespace klucz powoduje `UnknownConfigurationKeyError`.

`get()` jest wyłącznie odczytem zwalidowanego outputu. Nie jest parserem, resolverem dowolnych ścieżek ani API aktualizacji.

## 7. Exceptions

```python
class ConfigurationError(Exception): ...


class ConfigurationRootError(ConfigurationError):
    reason_code: str
    cause: Exception | None

    def __init__(
        self,
        reason_code: str,
        cause: Exception | None = None,
    ) -> None: ...


class ConfigurationReadError(ConfigurationError):
    file_id: str
    reason_code: str
    cause: Exception | None

    def __init__(
        self,
        file_id: str,
        reason_code: str,
        cause: Exception | None = None,
    ) -> None: ...


class ConfigurationValidationError(ConfigurationError):
    file_id: str
    field: str
    reason_code: str

    def __init__(
        self,
        file_id: str,
        field: str,
        reason_code: str,
    ) -> None: ...


class ConfigurationCompatibilityError(ConfigurationError):
    invariant: str
    reason_code: str

    def __init__(
        self,
        invariant: str,
        reason_code: str,
    ) -> None: ...


class UnknownConfigurationKeyError(ConfigurationError):
    key: str

    def __init__(self, key: str) -> None: ...
```

Stable reason codes:

```text
ROOT_MISSING
ROOT_NOT_DIRECTORY
ROOT_ACCESS_FAILED
CONFIG_DIRECTORY_MISSING
CONFIG_DIRECTORY_NOT_DIRECTORY
UNSUPPORTED_SAFE_OPEN
MISSING_FILE
SYMLINK_REJECTED
NOT_REGULAR_FILE
READ_FAILED
INVALID_ENCODING
INVALID_JSON
DUPLICATE_KEY
NONFINITE_NUMBER
NON_OBJECT_ROOT
MISSING_KEY
UNKNOWN_KEY
INVALID_TYPE
INVALID_VALUE
INVALID_VERSION
INVALID_NOTE
FORBIDDEN_SECRET_FIELD
UNSAFE_PATH
PATH_OUTSIDE_ROOT
REQUIRED_DIRECTORY_MISSING
INVARIANT_FAILED
```

Errors never contain configuration values, file content, arbitrary object representations or environment contents. System exceptions are chained where applicable.

The exception vocabulary is closed for contract v1.3.

Allowed `file_id` values are exactly:

```text
system_config
model_config
database_config
version
```

Allowed `field` values are exactly:

```text
$
$recursive_key
project_id
system_id
version
environment
paths
paths.data
paths.logs
paths.runtime
model_system_enabled
default_model
registry_path
stage_note
database_system_enabled
driver
database_path
```

`$` denotes the document root. `$recursive_key` is the only field identifier
used by secret-key screening and does not expose the untrusted key or its
location.

Allowed `invariant` values are exactly:

```text
SYSTEM_VERSION_MATCHES_VERSION_FILE
SYSTEM_PATH_DIRECTORIES_EXIST
DATABASE_PATH_PARENT_MATCHES_DATA
MODEL_REGISTRY_PARENT_MATCHES_MODEL_SYSTEM
CONFIGURED_PATHS_CONFINED
DISABLED_FUTURE_GATES
```

An implementation must not synthesize file IDs, field paths, invariant names
or reason codes from untrusted input. Adding vocabulary requires a reviewed
contract revision.

## 8. Filesystem confinement

### Root trust and acquisition boundary

`project_root` is a trusted anchor supplied either by the installed module
location or explicitly by the caller. An explicit caller is responsible for
choosing the intended project. Resolving that anchor may follow symlinks in its
ancestor path; Stage 2 does not claim to authenticate the machine filesystem,
installation owner or caller-selected root.

Default-root trust begins at the resolved location of
`CORE/configuration_loader.py`. Explicit-root trust begins at the caller's
argument. The confinement guarantee begins only after the resolved root has
been successfully opened and verified as a directory descriptor. Replacement
of ancestors before descriptor acquisition is outside the loader's guarantee.
After acquisition, all fixed inputs are reached relative to held descriptors;
renaming a pathname does not redirect those held descriptors.

### Root and fixed inputs

1. Verify safe-open capabilities before reading any project input.
2. Default root is calculated from resolved module location.
3. Explicit root is normalized with `resolve(strict=True)`.
4. Open the resolved root path with directory-only and no-follow flags.
5. Verify root with `fstat` and retain its descriptor.
6. Open literal `CONFIG` relative to the retained root descriptor.
7. Verify `CONFIG` with `fstat` and retain its descriptor.
8. Open the three literal JSON basenames relative to the `CONFIG` descriptor.
9. Open literal `VERSION` relative to the root descriptor.
10. No caller-supplied filename or relative input path is accepted.

Required POSIX behavior:

```text
os.open:
  O_RDONLY
  O_CLOEXEC
  O_NOFOLLOW
  O_DIRECTORY where directory expected

os.fstat:
  directory for root and CONFIG
  regular file for JSON and VERSION
```

Capability detection is exact and occurs before root resolution or logging a
load-begin event:

```text
hasattr(os, "O_RDONLY")
hasattr(os, "O_CLOEXEC")
hasattr(os, "O_NOFOLLOW")
hasattr(os, "O_DIRECTORY")
hasattr(os, "supports_dir_fd")
callable(os.open)
os.open in os.supports_dir_fd
callable(os.fstat)
callable(os.read)
callable(os.close)
```

All four flag attributes must have exact type `int`. `O_CLOEXEC`,
`O_NOFOLLOW` and `O_DIRECTORY` must be nonzero; `O_RDONLY` may validly be zero.

`O_RDONLY` is always included even when its numeric value is zero. Directory
flags are exactly `O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_DIRECTORY`. Regular
file flags are exactly `O_RDONLY | O_CLOEXEC | O_NOFOLLOW`. Relative opens use
the `dir_fd=` keyword. A failed capability check raises
`ConfigurationRootError("UNSUPPORTED_SAFE_OPEN")`; the loader must not probe by
performing an unsafe fallback open.

If the runtime platform cannot provide the required safe-open behavior, loader fails closed with `UNSUPPORTED_SAFE_OPEN`. There is no unsafe path-based fallback.

Every acquired descriptor is closed exactly once in `finally`, including all
failure paths. A descriptor is never converted back into a pathname for input
selection.

The input files and `CONFIG` directory must not be symlinks. Final file type is checked with `fstat` after open and immediately before the first `os.read`.

Regular-file bytes are acquired only with repeated
`os.read(file_descriptor, 65536)` calls until the first `b""`. Chunks are
concatenated in encounter order. A short nonempty read is not EOF. No buffered
path-based reopen is permitted.

### Fixed read and validation order

The first failure in this exact sequence is reported:

```text
1. capability detection
2. trusted-root resolution and root descriptor acquisition
3. CONFIG descriptor acquisition
4. system_config: open -> fstat -> read -> UTF-8 -> JSON -> screening -> schema -> fields
5. model_config: open -> fstat -> read -> UTF-8 -> JSON -> screening -> schema -> fields
6. database_config: open -> fstat -> read -> UTF-8 -> JSON -> screening -> schema -> fields
7. VERSION: open -> fstat -> byte read -> normalization
8. configured path syntax, in order:
   paths.data, paths.logs, paths.runtime, database_path, registry_path
9. configured filesystem checks, in order:
   DATA, LOGS, RUNTIME, database parent, MODEL_SYSTEM parent
10. cross-input invariants in their closed vocabulary order
```

Within an object, missing keys are checked in documented schema order before
unknown keys. If no key is missing, the lexicographically smallest unknown key
causes `UNKNOWN_KEY`, but that key is never placed in the exception or log.
Field values are validated in documented schema order.

### Exact OS-error mapping

Root resolution/open:

```text
FileNotFoundError or errno ENOENT -> ConfigurationRootError(ROOT_MISSING)
NotADirectoryError or errno ENOTDIR -> ConfigurationRootError(ROOT_NOT_DIRECTORY)
RuntimeError raised by Path.resolve(strict=True) for a symlink cycle
  -> ConfigurationRootError(SYMLINK_REJECTED)
errno ELOOP -> ConfigurationRootError(SYMLINK_REJECTED)
all other OSError -> ConfigurationRootError(ROOT_ACCESS_FAILED)
```

The `RuntimeError` from a `Path.resolve(strict=True)` symlink cycle is stored as
`cause` and chained. Its text and involved pathname are never copied into the
sanitized `ConfigurationRootError` message or any log record.

`CONFIG` descriptor acquisition:

```text
errno ENOENT -> ConfigurationRootError(CONFIG_DIRECTORY_MISSING)
errno ENOTDIR -> ConfigurationRootError(CONFIG_DIRECTORY_NOT_DIRECTORY)
errno ELOOP -> ConfigurationRootError(SYMLINK_REJECTED)
all other OSError -> ConfigurationRootError(ROOT_ACCESS_FAILED)
```

Fixed JSON or VERSION open/read:

```text
errno ENOENT -> ConfigurationReadError(file_id, MISSING_FILE)
errno ELOOP -> ConfigurationReadError(file_id, SYMLINK_REJECTED)
errno ENOTDIR -> ConfigurationReadError(file_id, NOT_REGULAR_FILE)
fstat non-regular -> ConfigurationReadError(file_id, NOT_REGULAR_FILE)
all other OSError from open/fstat/read -> ConfigurationReadError(file_id, READ_FAILED)
```

JSON decoding only:

```text
UnicodeDecodeError -> ConfigurationReadError(file_id, INVALID_ENCODING)
```

VERSION is never generally UTF-8-decoded before its ASCII byte-pattern check;
any non-ASCII or otherwise nonmatching VERSION bytes map to `INVALID_VERSION`,
not `INVALID_ENCODING`.

The original OS/Unicode exception is stored as `cause` and chained. Error
mapping is based on exception type/`errno`, never localized error text.

### Configured paths

For each configured path:

- exact string syntax is checked first;
- absolute paths, empty components, `.`, `..`, backslashes and NUL are rejected;
- every existing component below project root is inspected;
- symlink components are rejected;
- required existing directories and existing parents are resolved immediately before invariant validation;
- resolved targets/parents must remain within the opened project root.

Specific requirements:

```text
DATA: existing real directory
LOGS: existing real directory
RUNTIME: existing real directory
MODEL_SYSTEM: existing real directory
database target: may not exist; DATA parent must exist and be real
model registry target: may not exist; MODEL_SYSTEM parent must exist and be real
```

### Residual TOCTOU statement

Directory-descriptor-relative no-follow opening and post-open `fstat` protect fixed loader inputs. Validation of configured future target paths cannot eliminate every race after validation because Stage 2 does not open or reserve those future targets. The bundle proves validity at load time only.

Consumers in Stage 3/Stage 10 must independently reopen their target securely and must not rely on Stage 2 validation as a permanent security capability.

The loader also does not claim that directory entries inspected for configured
paths remain unchanged after validation. Component checks are validation-time
evidence only.

Unlike fixed inputs, configured-path component inspection is validation-only
and may consult the resolved root pathname. If that pathname is renamed or
replaced after root descriptor acquisition, the loader may fail closed; it does
not claim descriptor-relative secure opening of future Stage 3/Stage 10
targets.

## 9. Parser behavior

Text decoding and JSON parsing occur only after the safe file descriptor has passed `fstat`.

Duplicate detection:

- use `object_pairs_hook`;
- maintain a set per JSON object;
- reject the second occurrence of a key before converting that object to dict;
- applies recursively because `object_pairs_hook` is invoked for every object;
- duplicate comparison uses exact JSON key strings.

Nonfinite values:

- `parse_constant` rejects `NaN`, `Infinity`, `-Infinity`;
- converted to `ConfigurationReadError(file_id, "NONFINITE_NUMBER")`.

Parser exception precedence and mapping are exact:

```text
custom duplicate-key signal -> DUPLICATE_KEY
custom parse_constant signal -> NONFINITE_NUMBER
json.JSONDecodeError -> INVALID_JSON
any other exception raised internally by object_pairs_hook/parse_constant
  -> INVALID_JSON with chained cause
```

The first exception actually raised by `json.loads` wins. Tests containing an
early duplicate/nonfinite token plus a later syntax error pin the stdlib parser
behavior used by the supported Python version; the loader does not rescan text
to invent a different precedence.

Validation ordering:

1. safe open/type check;
2. UTF-8 decode;
3. JSON syntax/duplicate/nonfinite handling;
4. recursive secret-key screening;
5. root object check;
6. exact schema/unknown-key validation;
7. field validation;
8. cross-input invariants.

### VERSION byte contract

`VERSION` is treated as bytes before normalization. Accepted bytes match
exactly this ASCII regular expression:

```text
rb"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\n"
```

Consequences:

- exactly one version line;
- exactly one terminal LF byte;
- no CRLF;
- no BOM;
- no leading/trailing spaces;
- no leading zero in a multi-digit component;
- ASCII digits only;
- no extra blank line or trailing byte.

Normalization removes exactly the single terminal LF byte and decodes the
remaining ASCII bytes. It does not call `strip()`, `rstrip()` or Unicode
normalization. The resulting `str` is compared exactly to `system.version`.

VERSION mapping:

```text
open/fstat/read failure -> normal fixed-file mapping for file_id=version
bytes not matching exact regex -> ConfigurationValidationError(
    file_id="version", field="version", reason_code="INVALID_VERSION"
)
system JSON version has wrong syntax -> ConfigurationValidationError(
    file_id="system_config", field="version", reason_code="INVALID_VERSION"
)
both syntactically valid but unequal -> ConfigurationCompatibilityError(
    invariant="SYSTEM_VERSION_MATCHES_VERSION_FILE",
    reason_code="INVARIANT_FAILED"
)
```

The current accepted bytes are exactly `b"0.1.0\n"`; the contract does not pin
the semantic version to `0.1.0`, only its exact encoding and cross-input match.

## 10. Secret-key screening

Stage 2 guarantees only:

```text
known secret-like key names are rejected
```

It does not guarantee that arbitrary values are secret-free.

Screening runs recursively over every dict/list before unknown-key validation. This ensures secret-like keys cannot be hidden inside an otherwise unknown structure.

Normalization:

1. Unicode `casefold`;
2. split camel-case boundaries;
3. treat `_`, `-`, `.`, whitespace and all non-alphanumeric separators as token boundaries;
4. create both token list and concatenated alphanumeric form.

Rejected normalized names include:

```text
secret
password
passwd
token
credential
credentials
apikey
api_key
accesskey
access_key
privatekey
private_key
clientsecret
client_secret
accesstoken
access_token
refreshtoken
refresh_token
```

A key is rejected if:

- an individual normalized token is `secret`, `password`, `passwd`, `token`, `credential` or `credentials`; or
- its concatenated form exactly matches one of the defined compound names.

The screening does not inspect or classify scalar values. No key or value is included in logs or exception messages; exceptions expose only a schema field identifier or generic recursive location.

A detected key always raises
`ConfigurationValidationError(file_id, "$recursive_key",
"FORBIDDEN_SECRET_FIELD")`. The untrusted key and traversal path are discarded.

## 10A. Exact stage-note Unicode policy

For both `stage_note` fields, validation occurs after exact type validation:

1. length must be greater than zero;
2. `value[0].isspace()` and `value[-1].isspace()` must both be false;
3. for every code point, `unicodedata.category(character)` must not be one of:

```text
Cc  Control
Cf  Format
Cs  Surrogate
Co  Private Use
Cn  Unassigned
```

Any failure maps to `ConfigurationValidationError(file_id, "stage_note",
"INVALID_NOTE")`. Interior Unicode separators such as category `Zs` are
allowed when they are not at either boundary. The loader does not normalize
NFC/NFKC and does not rewrite notes.

## 11. Logging

Default logger:

```python
logging.getLogger("continuum.configuration")
```

Rules:

- logger subclasses accepted;
- use normal `logger.debug/info/error(..., extra=...)` APIs;
- no direct `makeRecord()`/`handle()` construction;
- no `basicConfig`;
- no handler installation/removal;
- no root logger mutation;
- loader does not change logger level.

Events:

```text
configuration.load_begin
configuration.file_validated
configuration.compatibility_validated
configuration.load_success
configuration.load_failed
```

Allowed custom fields:

```text
event
file_id
field
reason_code
```

Forbidden:

- configuration values;
- JSON keys from untrusted input;
- JSON content;
- absolute paths;
- environment;
- exception string or repr;
- bundle/object repr.

## 12. Immutability and update policy

- all output dataclasses are frozen and slotted;
- no raw dict/list is retained in output;
- no setter;
- no update/save/reload/watch API;
- every load returns a new immutable snapshot;
- later disk changes do not mutate an existing bundle;
- configuration application is outside this loader.

A controlled disk change requires a separate reviewed build task followed by complete reload validation and regression testing.

## 13. Compatibility boundary

Production dependencies:

```text
VERSION
CONFIG/system_config.json
CONFIG/model_config.json
CONFIG/database_config.json
        ↓
CORE/configuration_loader.py
        ↓
ConfigurationBundle
```

Regression-only boundary:

```text
CONFIG/runtime_config.json
        ↓
Stage 1 RuntimeSettings
        ↓
SystemCore start/shutdown

main.py --status
```

`configuration_loader.py` must not import:

```text
CORE.runtime
CORE.system_core
DATABASE
MODEL_SYSTEM
MESSAGE_SYSTEM
AGENT_SYSTEM
TASK_SYSTEM
MEMORY_SYSTEM
KNOWLEDGE_SYSTEM
API
WORKFLOW_ENGINE
SECURITY
EVOLUTION_ENGINE
```

## 14. Tests

New implementation test:

```text
TESTS/test_configuration_system.py
```

Coverage:

1. Current fixed inputs produce a valid immutable bundle.
2. Default root is `cwd`-independent.
3. Explicit isolated project root.
4. Exact three JSON and VERSION inputs only.
5. One open/acquisition and one complete byte-stream consumption per input per
   load; tests permit and require multiple `os.read` calls when chunking is
   necessary.
6. Missing/nonregular/symlink inputs.
7. Symlinked `CONFIG`.
8. Unsupported safe-open behavior fails closed.
9. Invalid UTF-8.
10. Malformed JSON.
11. Duplicate root and nested keys.
12. Nonfinite constants.
13. Non-object roots.
14. Every missing/unknown key.
15. Every invalid exact type/value.
16. `development` accepted; `testing`, `production` and arbitrary values rejected.
17. VERSION exact current bytes, missing LF, CRLF, BOM, spaces, leading zeros,
    multiple lines, non-ASCII digits, extra LF, malformed version and valid
    mismatch mappings.
18. System JSON version syntax error is distinguished from valid mismatch.
19. Closed `file_id`, `field`, `invariant` and `reason_code` vocabularies are
    used on every tested failure path.
20. Root trust tests cover default anchor, explicit resolved anchor, ancestor
    symlink resolution before acquisition, final-root replacement boundary and
    held-descriptor behavior after acquisition; an explicit
    `Path.resolve(strict=True)` symlink-cycle `RuntimeError` maps to sanitized
    `ConfigurationRootError(SYMLINK_REJECTED)` with cause/chaining and no path
    leakage.
21. Capability tests independently remove each required flag/support/callable
    and assert `UNSUPPORTED_SAFE_OPEN` before project input access.
22. Exact directory/file flags and `dir_fd` relationships are observed through
    mocks without permitting fallback opens.
23. Errno table tests cover ENOENT, ENOTDIR, ELOOP, EACCES and generic EIO for
    root, CONFIG and fixed files.
24. Fixed multi-file failure precedence and per-schema key/field validation
    ordering.
25. Combined duplicate/nonfinite plus later syntax-error parser precedence.
26. `stage_note`: empty and boundary whitespace rejected; every category Cc,
    Cf, Cs, Co and representative Cn rejected; clean alternate prose and
    allowed interior Zs accepted.
27. Bootstrap path constants reject changes.
28. Absolute, dot, dot-dot, backslash, NUL and root-escape paths.
29. Symlinked configured components.
30. Missing required directories/parents.
31. Database/model parent invariants.
32. Recursive secret screening before unknown-key failure.
33. Compound/normalized secret key variants.
34. Secret failure uses only `$recursive_key`; benign `registry_path` does not
    cause a false positive.
35. Scalar values are not claimed to be secret-screened.
36. All-or-nothing behavior.
37. No environment or `.env` access.
38. No cache.
39. Frozen/slotted nested output.
40. Exact `get()` keys.
41. Non-str, whitespace, case variants, empty and unknown `get()` failures.
42. Logger subclass accepted.
43. Normal logger API events with no key/value/path leakage.
44. Root logger and handlers unchanged.
45. No forbidden imports.
46. No writes or future target creation.

Regression tests:

- `RuntimeSettings.from_bootstrap_json(runtime_config.json)`;
- `SystemCore.from_bootstrap_config().start()/shutdown()`;
- `main.py --status`;
- Core does not alter build-control bytes;
- database/model gates remain disabled;
- complete existing test suite.

## 15. Existing-test evolution

`TESTS/test_project_foundation.py::test_exact_configuration_file_set` remains semantically correct because `CONFIG/` stays data-only and contains exactly the four JSON files. It must not be weakened.

No Stage 0 exact-file-set migration is needed after relocating executable code to Core.

A new assertion may separately require:

```text
CORE/configuration_loader.py
```

as a Stage 2 artifact, but historical Stage 0 tests must not claim it existed during Stage 0.

Controller creates:

```text
TESTS/test_stage2_transition.py
```

It validates live activation before implementation and final controller state after validation. Historical Stage 0/Stage 1 tests remain historical.

## 16. Data migration

Current three JSON values satisfy the proposed schema.

```text
binding JSON content migration: NONE EXPECTED
runtime_config migration: NONE
Core Stage 1 migration: NONE
```

No `schema_version` or additional fields are introduced without evidence.

Pre-implementation hashes of all four JSON, four original Core files, `main.py`, `VERSION` and Stage 1 audit artifacts must be recorded.

## 17. Dependency DAG

```text
Python stdlib
    ↓
CORE/configuration_loader.py
    ↑
    ├── safe CONFIG dirfd
    │      ├── system_config.json
    │      ├── model_config.json
    │      └── database_config.json
    └── safe root dirfd
           └── VERSION
    ↓
immutable ConfigurationBundle
    ↓
Stage 2 tests only

RuntimeSettings/SystemCore/main ── regression-only, no production edge
Database/Model systems ────────── no dependency activation
```

## 18. Allowed and protected files

Implementation-allowed:

```text
CORE/configuration_loader.py
TESTS/test_configuration_system.py
```

Controller-owned:

```text
DOCUMENTATION/PROJECT_BUILD_PLAN/STAGE_2_CONTROLLED_CONFIGURATION_CONTRACT.md
RUNTIME/current_build_state.json
README.md current-state section
TESTS/test_stage2_transition.py
Stage 2 Result Package
Stage 2 Working Handoff
```

Protected:

```text
CONFIG/*
CORE/lifecycle.py
CORE/state_manager.py
CORE/runtime.py
CORE/system_core.py
main.py
VERSION
requirements.txt
validated reports/handoffs
master documentation
future subsystem implementation
```

## 19. Task decomposition

1. Controller persists proposed substage and explicit implementation authorization.
2. Persist reviewer-approved v1.3 contract.
3. Record protected-baseline hashes.
4. Add controller transition test.
5. Implement `CORE/configuration_loader.py`.
6. Implement `TESTS/test_configuration_system.py`.
7. Run targeted parser/schema/confinement tests.
8. Run Stage 1 compatibility tests.
9. Run full regression.
10. Verify protected hashes and no filesystem writes.
11. Create Result Package.
12. Independent validation.
13. Controller updates Stage 2 state.
14. Run full post-update regression.
15. Create Working Handoff.
16. Assess Stage 2 completion separately.

## 20. PASS criteria

PASS requires:

- safe, confined reading of exactly three JSON files and VERSION;
- strict schemas and development-only policy;
- bootstrap path constants enforced;
- typed immutable bundle;
- deterministic fail-closed errors;
- duplicate/nonfinite/unknown values rejected;
- recursive secret-like key screening with explicitly narrow guarantee;
- no key/value logging;
- no writes, cache, environment or `.env`;
- no Core Stage 1 modification;
- no DB/model activation;
- Stage 1 RuntimeSettings/SystemCore compatibility regression PASS;
- `main.py --status` PASS;
- protected hashes unchanged;
- targeted and complete suite PASS;
- reviewer approval;
- Result Package with actual hashes and exit codes.

Controlled settings means:

```text
Only safely read, complete, strictly typed, schema-exact,
cross-input-compatible immutable data is returned.
Invalid input produces a deterministic safe failure.
```

## 21. STOP criteria

STOP if:

- substage and authorization are not persisted;
- platform lacks required safe-open semantics;
- `CONFIG`, existing Core files, `main.py` or runtime config require modification;
- a binding JSON fails the approved schema and needs migration;
- environment, `.env`, secret values or runtime overrides become necessary;
- loader must write or apply configuration;
- DB/model gate must be enabled;
- future target must be created or opened;
- Stage 3/Stage 10 behavior enters scope;
- validated audit artifacts or master docs require changes;
- reviewer decision is not `APPROVED`.

## 22. Rollback

Implementation rollback removes only:

```text
CORE/configuration_loader.py
TESTS/test_configuration_system.py
```

Controller-owned transition/test/report rollback uses its separate recorded baseline.

Forbidden rollback methods:

```text
git reset --hard
rewriting validated historical artifacts
modifying CONFIG to compensate for loader failure
```

Protected files should require no restoration because implementation cannot modify them.

## 23. Review request

```text
REVIEW_TARGET: STAGE2_CONTROLLED_CONFIGURATION_CONTRACT v1.3.0
DESIGN_DECISION: READ_ONLY_EXECUTABLE_LOADER_VALIDATOR_REQUIRED
CODE_LOCATION: CORE/configuration_loader.py
CODE_LOCATION_PROVENANCE: CONTROLLER_DEFINED
PROPOSED_SUBSTAGE: STAGE_2_CONTROLLED_CONFIGURATION
DESIGN_STATUS: PASS
IMPLEMENTATION_STATUS: NOT_STARTED
IMPLEMENTATION_AUTHORIZED: NO
RESOLVED_REVIEW_FINDINGS: V1.2_F1 V1.2_F2 V1.2_F3 V1.2_F4 V1.2_F5
NEXT_ALLOWED_ACTION: SENIOR_REVIEWER_DECISION
```
