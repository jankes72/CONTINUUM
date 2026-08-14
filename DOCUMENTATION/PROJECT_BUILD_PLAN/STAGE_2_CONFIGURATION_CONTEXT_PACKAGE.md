# Stage 2 Configuration System — Context Package

```text
stage: STAGE_2_CONFIGURATION_SYSTEM
context_status: COMPLETE
implementation_authorized: false
next_action: DESIGN_STAGE_2_CONFIGURATION_CONTRACT
```

This package was prepared through `AI_READING_ORDER.md` and the 00A/00B role
pipeline. Historical Ollama/Llama 14B executor references resolve to the current
Programming Team; literal 14B remains only the technical fallback model.

## Binding scope

The binding Stage 2 section names:

- `CONFIG/system_config.json`
- `CONFIG/model_config.json`
- `CONFIG/database_config.json`

Its objective is central configuration management and its outcome is controlled
settings. The three files already exist as Stage 0 placeholders, so presence
alone does not establish Stage 2 completion.

The binding plan does not define executable configuration filenames, schemas,
public APIs, environment precedence, migration rules, or a substage identifier.

## Current compatibility boundary

`CONFIG/runtime_config.json` is protected by the validated Stage 1
`RuntimeSettings` contract. It has an exact four-key schema and keeps
`RUNTIME/current_build_state.json` as inert build-control metadata. Core never
opens that path operationally.

Any Stage 2 contract must preserve or explicitly migrate:

- `SystemCore.from_bootstrap_config()`;
- `main.py --status`;
- build-control versus operational-state separation;
- disabled database and model gates;
- version and path consistency;
- immutable Stage 0/Stage 1 audit records;
- the 54-test regression baseline.

## Required decisions before implementation

PRIMARY_PROGRAMMER must define and SENIOR_REVIEWER must approve:

1. the exact schemas and cross-file invariants of the three binding JSON files;
2. the measurable meaning of controlled settings;
3. whether executable loader/validator code belongs to Stage 2 and its location;
4. unknown-key and type/value policies;
5. environment, secret, redaction, logging and deterministic error boundaries;
6. backward compatibility with the Stage 1 bootstrap reader;
7. tests, PASS criteria, rollback and STOP conditions.

## Protected scope

Until that contract is approved, do not modify:

- `CONFIG/runtime_config.json`;
- `CORE/`;
- `main.py`;
- build state outside controller transitions;
- validated reports and handoffs;
- future subsystem code or gates;
- secrets or local environment contents.

## STOP conditions

Stop if the task requires inventing a source substage, assuming loader/manager
filenames, enabling database/model systems, adding secret values, implementing
Message/Security/audit infrastructure, or changing the Stage 1 configuration
boundary without a reviewed migration.
