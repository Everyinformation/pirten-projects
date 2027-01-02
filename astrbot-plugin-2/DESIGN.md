# Group Pulse design

## Direction

Group Pulse is a group-chat polling and voting plugin. It lets a group create a poll, collect one choice per member, close or expire the poll, inspect results, and optionally schedule recurring polls and reminders. It is deliberately separate from task lists: the primary object is a decision and its votes.

## Architecture

- `group_pulse.models` contains immutable-ish dataclasses and validation for polls, options, votes, schedules, and actor identity.
- `group_pulse.storage` owns SQLite connections, schema migrations, transactions, backup, and export snapshots. It stores UTC timestamps and never depends on AstrBot.
- `group_pulse.service` applies business rules such as membership permissions, one-vote-per-poll, deadlines, and recurrence.
- `group_pulse.commands` parses plain text into command objects and returns localized, permission-aware responses. Rate limiting is injected.
- `group_pulse.scheduling` provides pure timezone-aware deadline and recurrence calculations with an injectable clock.
- `group_pulse.transfer` validates JSON imports and produces portable JSON exports.
- `group_pulse.i18n` contains English and Simplified Chinese messages.
- `main.py` is a thin optional AstrBot adapter. Importing the package and running tests must work when AstrBot is not installed.
- `cli.py` is a standard-library offline command-line client.

## Commands

- `/poll create <question> | <option 1> | <option 2> [--minutes N] [--anonymous]`
- `/poll vote <poll-id> <option-number>`
- `/poll results <poll-id>`
- `/poll close <poll-id>`
- `/poll list [open|closed|expired]`
- `/poll schedule <question> | <option 1> | <option 2> --every DAILY|WEEKLY --at HH:MM [--tz Area/City]`
- `/poll schedules`
- `/poll cancel-schedule <schedule-id>`
- `/poll export [path]`
- `/poll import <path>`
- `/poll help`

## Data model

- `Poll`: id, group id, creator id, question, options, status, anonymous flag, created/deadline/closed timestamps, and optional schedule id.
- `Vote`: poll id, group id, voter id, option index, created/updated timestamps. A unique `(poll_id, voter_id)` constraint enforces one active vote.
- `Schedule`: id, group id, creator id, question, options, recurrence rule, local time, IANA timezone, next run, active flag.
- `Actor`: platform user id, display name, group id, and moderator flag.

## Permission model

- Any group member can create a poll and vote while it is open.
- Only the creator or a moderator can close a poll, cancel a schedule, or import data into a group.
- Results hide voter identities for anonymous polls. Moderators and creators can still see aggregate counts only.
- Export is available to moderators and poll creators. Import rejects records for another group unless the caller is a moderator.
- Commands are rate-limited per actor and group using an injected limiter.

## Persistence and safety

SQLite uses foreign keys, WAL mode where supported, explicit migrations, and UTC ISO-8601 strings. Backup uses SQLite's backup API. JSON transfer validates every field, bounds sizes, and never writes paths supplied by a chat command without the CLI/adaptor explicitly choosing a destination.
