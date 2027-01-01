# Task Lantern

Task Lantern is an AstrBot plugin for small groups that need a dependable, low-friction task list inside chat. A user can create a task, assign it to a person, set a timezone-aware due time, list open work, complete or reopen tasks, and export a workspace for backup. The design favors predictable text commands and a local SQLite database so an installation remains useful without an external service.

## Features

- Per-chat workspaces with isolated task data.
- Create tasks with an optional assignee, tags, due date, and free-form description.
- List, search, inspect, complete, reopen, and delete tasks.
- Show overdue work and a compact statistics summary.
- Rate-limited commands and role-aware destructive actions.
- JSON export/import with validation, optional replacement, and timestamped backup files.
- Background-safe due-task polling through a pure scheduling module.
- Chinese and English user-facing messages.
- A local CLI demo that exercises the same core service used by AstrBot.

## Architecture

The package is split into a standard-library core and a thin optional AstrBot adapter.

- `task_lantern/models.py` contains immutable-ish dataclasses and validation for tasks, users, and workspace settings.
- `task_lantern/storage.py` owns SQLite connections, migrations, transactions, and JSON-safe row access.
- `task_lantern/service.py` contains application rules and composes models, storage, permissions, and scheduling.
- `task_lantern/commands.py` parses text and evaluates rate limits and permissions without AstrBot objects.
- `task_lantern/scheduling.py` provides timezone-aware due calculations and polling helpers.
- `task_lantern/transfer.py` handles validated JSON export/import and backups.
- `task_lantern/i18n.py` centralizes Chinese and English messages and output formatting.
- `main.py` is the adapter. It tries to import AstrBot and exposes plugin handlers when available. Importing this package without AstrBot installed remains safe.

## Data model

SQLite stores three principal tables.

- `workspaces(id, chat_id, locale, timezone, created_at, updated_at)` identifies a chat and its presentation settings.
- `tasks(id, workspace_id, title, details, assignee, creator, tags_json, due_at, status, created_at, updated_at, completed_at)` stores task state. `due_at` is an ISO-8601 UTC string or null. Status is `open` or `done`.
- `events(id, workspace_id, task_id, actor, action, created_at)` is an append-only audit trail for user-visible changes.

Task identifiers are positive integers scoped to a workspace. User and chat identifiers are treated as opaque text. Titles and details are length-limited before they reach SQLite.

## Command list

The command prefix is configurable and defaults to `/task`.

- `/task add <title> [due=<local datetime>] [for=@user] [tags=a,b] [-- <details>]`
- `/task list [all|open|done|overdue] [mine] [query text]`
- `/task show <id>`
- `/task done <id>`
- `/task reopen <id>`
- `/task delete <id>`
- `/task stats`
- `/task export [path]`
- `/task import <path> [replace]`
- `/task settings [locale=zh|en] [timezone=Area/City]`
- `/task help`

The adapter also accepts `!task` when configured to do so, but the core parser is prefix-agnostic.

## Configuration

The default configuration is represented by `_conf_schema.json` and includes:

- `database_path`, default `data/task_lantern.sqlite3`
- `backup_dir`, default `data/backups`
- `default_locale`, default `en`
- `default_timezone`, default `UTC`
- `command_prefix`, default `/task`
- `allow_member_delete`, default `false`
- `rate_limit_count`, default `20`
- `rate_limit_window_seconds`, default `60`
- `poll_interval_seconds`, default `30`

AstrBot-specific message and event objects are only used in `main.py`. Every core module can be imported and tested with the Python standard library alone.
