# Group Pulse audit

## Final verification

- Test command: `python3 -m unittest discover -s tests -v`
- Result: **52 tests passed**, 0 failures, 0 errors after Audits 4 through 6 and final hardening.
- Compile command: `python3 -m compileall -q .`
- Result: **passed**.
- CLI end-to-end smoke: created a poll in a temporary database, voted from a second user, checked results, exported JSON, imported into a fresh temporary database, and checked imported results.
- Result: **passed** with `CLI_E2E_OK`.
- SQLite concurrency probes used two connections. Close-then-vote rejected the vote, and vote-then-close preserved one vote with a closed poll.
- Optional adapter smoke test: imported `main.py` without AstrBot installed and handled a create command successfully.

## Security audit

- SQL uses bound parameters and SQLite foreign keys. No shell execution or dynamic SQL identifiers are used.
- Actor and group identifiers are validated before persistence. Every service lookup checks group ownership.
- Close and schedule cancellation require the creator or moderator. Import and export are creator-scoped for members and group-wide for moderators.
- Import and export command paths reject absolute paths, drive-qualified paths, parent traversal, NUL bytes, and overlong values.
- JSON transfer validates schema version, record counts, model fields, timestamps, timezone names, option indexes, group membership, and duplicate identifiers before writes. Writes run in one transaction.
- The command processor applies a per-group, per-user rate limiter before parsing every command. A regression test covers window expiry and separate identities.
- Rate limiter state updates are protected by a lock, and a concurrent-event regression test confirms the configured limit cannot be bypassed within one process.
- Anonymous polls return aggregate counts and suppress vote records in service results.

## Correctness audit

- All persisted timestamps are normalized to UTC. Naive timestamps are rejected.
- Recurrence calculations use `zoneinfo`, reject nonexistent DST local times, and have tests for daily, weekly, UTC, and DST behavior.
- Voting and closing now use atomic SQLite transactions. A vote cannot commit after a close has committed, and close cannot erase a committed vote.
- Counts and voter rows are read from one SQLite snapshot so results do not mix two concurrent states.
- Exports use a transactional snapshot, and transfer validation rejects duplicate voters before database insertion.
- Scheduled poll insertion and schedule advancement are one transaction. A poll insert failure rolls back the schedule update.
- Delayed weekly runs advance from the prior scheduled occurrence and preserve the original weekday.
- Schema migrations track versions and upgrade version 1 databases to version 2. A migration regression test checks the new index.
- Votes use a primary key on `(poll_id, voter_id)` and upsert, so a member has one current choice.
- The legacy storage `upsert_vote` entry point now delegates to the same open-poll enforcement as the service path.
- Transfer validation is completed before the transaction begins, and duplicate or conflicting writes roll back atomically.

## Audit 6 documentation and configuration consistency

- README commands match parser actions, including `list expired`.
- README examples use `python3`, matching the verified local commands.
- `_conf_schema.json` fields match `GroupPulsePlugin` arguments. `rate_limit` is validated and applied to the adapter's limiter.
- README permissions describe creator-scoped member transfer and moderator group transfer.
- A consistency probe matched all README command actions to the parser and all configuration schema fields to adapter constructor fields.

## Known limits

- The AstrBot adapter is intentionally thin and exposes `handle_message`; host-specific event decorators or scheduler hooks may need to be mapped to that method for a particular AstrBot release.
- The scheduler must be invoked by the host periodically through `PollService.run_due_schedules`.
- The in-memory rate limiter resets when the process restarts and is not shared across multiple plugin processes.
- Export uses exclusive file creation and does not overwrite an existing file. Operators should choose a new filename for each export.
