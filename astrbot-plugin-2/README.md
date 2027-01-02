# Group Pulse

Group Pulse is a self-written AstrBot plugin for group-chat polls and voting. It supports one-choice votes, anonymous results, deadlines, recurring daily or weekly polls, timezone-aware scheduling, JSON transfer, and an offline CLI. The core uses only the Python standard library. AstrBot is imported only by the thin adapter in `main.py`.

## Install

Copy this directory into the AstrBot plugin directory and configure `data_dir`, `language`, and `rate_limit` in the plugin settings. Python 3.10 or newer is required. For offline use, run `python3 cli.py --help`.

## Commands

```text
/poll create "Where should we eat?" | "Noodles" | "Pizza" --minutes 120
/poll create "Choose a color" | Red | Blue --anonymous
/poll vote POLL_ID 1
/poll results POLL_ID
/poll close POLL_ID
/poll list open
/poll schedule "Weekly sync time?" | Morning | Afternoon --every weekly --at 09:00 --tz America/Denver
/poll schedules
/poll cancel-schedule SCHEDULE_ID
/poll export
/poll import export.json
/poll help
```

Any member can create and vote. Poll creators and moderators can close polls. Schedule creators and moderators can cancel schedules. Anonymous polls expose aggregate counts while hiding voter records.

The list filter accepts `open`, `closed`, or `expired`. Moderators can export or import group data. A non-moderator export contains that member's own records, and a non-moderator import accepts records they created in the current group.

## Configuration

- `data_dir` stores the SQLite database and defaults to `data`.
- `language` accepts `en` or `zh`.
- `rate_limit` controls commands per user and group per minute and accepts values from 1 through 100.

All timestamps are stored as UTC ISO-8601 values. Recurrence uses IANA timezone names and rejects nonexistent local times during daylight-saving transitions.

## Development

Run `python3 -m unittest discover -s tests -v` and `python3 -m compileall .`. The project deliberately has no runtime dependency on AstrBot or third-party packages.

