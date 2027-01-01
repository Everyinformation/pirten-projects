# Task Lantern handoff

## Current total goal and acceptance standard

Deliver a complete original AstrBot Task Lantern plugin whose standard-library core works without AstrBot, whose adapter is optional, and whose full `unittest` suite passes after security, concurrency, and final audits.

## Completed change list

- `DESIGN.md` defines direction, features, architecture, data model, commands, and configuration.
- `task_lantern/models.py` adds validated workspace/task models, status transitions, tags, and UTC helpers.
- `task_lantern/storage.py` adds SQLite migrations through schema version 2, repositories, transactions, search, stats, events, and replacement import support.
- `task_lantern/service.py` adds application rules, idempotent status changes, permissions, settings, and transfer-facing APIs.
- `task_lantern/commands.py` adds pure `shlex` command parsing, role authorization, and a thread-safe rate limiter.
- `main.py`, `metadata.yaml`, and `_conf_schema.json` add optional AstrBot registration, fallback shims, configuration, and command delegation.
- `task_lantern/scheduling.py` adds zoneinfo parsing, DST-gap rejection, due classification, poll deadlines, and reminder keys.
- `task_lantern/transfer.py` adds bounded validated JSON export/import, backup path confinement, atomic mode-600 writes, and restore modes.
- `task_lantern/i18n.py` adds English and Chinese messages and formatting helpers.
- `cli.py` and `task_lantern/__main__.py` add local command execution and a demo.
- `tests/test_models_storage_service.py` and `tests/test_boundaries.py` add the expanded 22-test unittest suite.
- `README.md` documents installation, configuration, commands, data, and local development.

## Verification and real results

- `python3 -m unittest discover -s tests -v` passes 22 tests.
- `python3 cli.py --db <temporary file> --backup-dir <temporary directory> --demo` completes create, list, done, and stats output.
- `python3 -c 'import main; print(main.ASTRBOT_AVAILABLE)'` prints `False` in the local environment without AstrBot.

## Final audit result and verification

All three requested audits are complete in this session.

- **AUDIT 1 security** hardened JSON type validation, completed-task consistency, symlinked backup components, path confinement, and adapter responses for malformed or unauthorized commands.
- **AUDIT 2 correctness/concurrency** made task creation, status transitions, deletion, and settings events atomic. Concurrent status retries now append one transition event, replacement imports roll back on failure, and settings updates use an in-transaction read.
- **AUDIT 3 final quality** added config validation before database creation, timezone validation, byte/task/input limits, atomic append imports, SQLite error wrapping, async adapter coverage, CLI coverage, and documentation checks.

The final command is:

```bash
python3 -m unittest discover -s tests -v
```

It passes **22 tests**. `python3 -m compileall -q .` and JSON parsing of `_conf_schema.json` also pass. No network calls or secrets are used.

## Key constraints and conclusions already checked

- Core code uses only the Python standard library. AstrBot is imported only inside a guarded adapter block.
- Tests make no network calls and contain no credentials or private data.
- SQL values use parameters. Search wildcards are escaped before `LIKE` queries.
- Transfer paths are relative `.json` paths under the configured backup directory. Absolute paths, parent traversal, null bytes, and symlink targets are rejected.
- A task deletion event cannot reference a deleted row because the service records it as a workspace-level event with the task id in the action text.
- A failed initial combined adapter patch was reapplied as separate files and verified by a successful local import.
- Import without AstrBot reports `ASTRBOT_AVAILABLE=False` and remains usable through the CLI.

## Final file inventory

- `DESIGN.md`
- `README.md`
- `HANDOFF.md`
- `metadata.yaml`
- `_conf_schema.json`
- `main.py`
- `cli.py`
- `task_lantern/__init__.py`
- `task_lantern/__main__.py`
- `task_lantern/models.py`
- `task_lantern/storage.py`
- `task_lantern/service.py`
- `task_lantern/commands.py`
- `task_lantern/scheduling.py`
- `task_lantern/transfer.py`
- `task_lantern/i18n.py`
- `tests/test_models_storage_service.py`
- `tests/test_boundaries.py`
