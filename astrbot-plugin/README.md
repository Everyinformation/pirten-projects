# Task Lantern AstrBot plugin

Task Lantern is an original, local-first task tracker for AstrBot chats. It keeps one task workspace per chat in SQLite and provides reminders, assignment, search, completion history, bilingual output, and JSON backup without requiring a remote service.

## Install

1. Copy this directory into the AstrBot plugins directory.
2. Keep the directory name and `main.py`, `metadata.yaml`, and `_conf_schema.json` together.
3. Enable **Task Lantern** in AstrBot and restart or reload plugins.
4. The plugin creates its SQLite database and backup directory on first use.

The core can also be used without AstrBot. Run `python3 cli.py --demo` from this directory for a local demonstration. The package uses only the Python standard library.

## Configuration

The default configuration is available in `_conf_schema.json`.

| Setting | Default | Purpose |
| --- | --- | --- |
| `database_path` | `data/task_lantern.sqlite3` | SQLite file path |
| `backup_dir` | `data/backups` | Directory for JSON exports and imports |
| `default_locale` | `en` | Locale for new chats, either `en` or `zh` |
| `default_timezone` | `UTC` | IANA timezone for new chats |
| `command_prefix` | `/task` | Prefix accepted by the parser |
| `allow_member_delete` | `false` | Let members delete tasks they created |
| `rate_limit_count` | `20` | Commands per actor in the rate window |
| `rate_limit_window_seconds` | `60` | Rate-limit window length |
| `poll_interval_seconds` | `30` | Suggested interval for a host reminder poller |

Relative paths are resolved from the AstrBot process working directory. Export and import filenames are confined to `backup_dir` and must end in `.json`.

## Commands

Use quoted values when a title contains spaces.

```text
/task add "Prepare release" due="2027-01-03 09:00" for=@alex tags=release,urgent -- include release notes
/task list open
/task list all mine roadmap
/task list overdue
/task show 4
/task done 4
/task reopen 4
/task delete 4
/task stats
/task settings locale=zh timezone=Asia/Shanghai
/task export weekly.json
/task import weekly.json
/task import weekly.json replace
/task help
```

Due times without an explicit offset use the workspace timezone. ISO-8601 values with an offset are accepted as well. A date-only value means midnight in the workspace timezone. Daylight-saving gaps are rejected instead of silently shifting a deadline.

Members can create, list, inspect, complete, reopen, and export tasks. Deletion is limited to the creator unless `allow_member_delete` is enabled. Import and settings require an administrator role in the adapter.

## Data and backup

The database contains workspaces, tasks, and an append-only event trail. Stored due times are canonical UTC ISO-8601 strings. Export files are versioned JSON documents. Writes use a temporary file, `fsync`, and an atomic rename with restrictive permissions. Imports validate the entire document before replacing or appending tasks.

## Development and tests

```bash
python3 -m unittest discover -s tests -v
python3 cli.py --db /tmp/task-lantern.sqlite3 --backup-dir /tmp/task-lantern-backups --demo
```

AstrBot is optional for local development. `import main` succeeds when AstrBot is not installed, and all core modules remain usable with the standard library alone.
