"""SQLite persistence for Group Pulse."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import threading
from typing import Iterator

from .models import Poll, PollOption, PollStatus, Recurrence, Schedule, Vote


SCHEMA_VERSION = 2


def _dt(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


class SQLiteStore:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        self._lock = threading.RLock()
        self.connection = sqlite3.connect(self.path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.execute("PRAGMA busy_timeout = 5000")
        if self.path != ":memory:":
            self.connection.execute("PRAGMA journal_mode = WAL")
        self._migrate()

    def close(self) -> None:
        with self._lock:
            self.connection.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                self.connection.execute("BEGIN IMMEDIATE")
                yield self.connection
                self.connection.commit()
            except Exception:
                self.connection.rollback()
                raise

    def _migrate(self) -> None:
        with self._lock:
            self.connection.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
            current = self.connection.execute("SELECT version FROM schema_version LIMIT 1").fetchone()
            version = int(current[0]) if current else 0
            if version < 1:
                self.connection.executescript(
                    """
                    CREATE TABLE polls (
                        poll_id TEXT PRIMARY KEY,
                        group_id TEXT NOT NULL,
                        creator_id TEXT NOT NULL,
                        question TEXT NOT NULL,
                        anonymous INTEGER NOT NULL DEFAULT 0 CHECK (anonymous IN (0, 1)),
                        status TEXT NOT NULL CHECK (status IN ('open', 'closed', 'expired')),
                        created_at TEXT NOT NULL,
                        deadline TEXT,
                        closed_at TEXT,
                        schedule_id TEXT
                    );
                    CREATE TABLE poll_options (
                        poll_id TEXT NOT NULL REFERENCES polls(poll_id) ON DELETE CASCADE,
                        option_index INTEGER NOT NULL,
                        label TEXT NOT NULL,
                        PRIMARY KEY (poll_id, option_index),
                        UNIQUE (poll_id, label)
                    );
                    CREATE TABLE votes (
                        poll_id TEXT NOT NULL REFERENCES polls(poll_id) ON DELETE CASCADE,
                        group_id TEXT NOT NULL,
                        voter_id TEXT NOT NULL,
                        option_index INTEGER NOT NULL,
                        created_at TEXT NOT NULL,
                        PRIMARY KEY (poll_id, voter_id),
                        FOREIGN KEY (poll_id, option_index) REFERENCES poll_options(poll_id, option_index)
                    );
                    CREATE TABLE schedules (
                        schedule_id TEXT PRIMARY KEY,
                        group_id TEXT NOT NULL,
                        creator_id TEXT NOT NULL,
                        question TEXT NOT NULL,
                        recurrence TEXT NOT NULL CHECK (recurrence IN ('daily', 'weekly')),
                        local_time TEXT NOT NULL,
                        timezone_name TEXT NOT NULL,
                        next_run TEXT NOT NULL,
                        active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
                    );
                    CREATE TABLE schedule_options (
                        schedule_id TEXT NOT NULL REFERENCES schedules(schedule_id) ON DELETE CASCADE,
                        option_index INTEGER NOT NULL,
                        label TEXT NOT NULL,
                        PRIMARY KEY (schedule_id, option_index),
                        UNIQUE (schedule_id, label)
                    );
                    CREATE INDEX polls_group_status ON polls(group_id, status);
                    CREATE INDEX schedules_due ON schedules(active, next_run);
                    """
                )
                self.connection.execute("INSERT INTO schema_version(version) VALUES (1)")
                version = 1
            if version < 2:
                self.connection.execute("CREATE INDEX IF NOT EXISTS votes_poll ON votes(poll_id)")
                self.connection.execute("UPDATE schema_version SET version = 2")
            self.connection.commit()

    @staticmethod
    def _insert_poll(conn: sqlite3.Connection, poll: Poll) -> None:
        conn.execute(
                "INSERT INTO polls VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    poll.poll_id, poll.group_id, poll.creator_id, poll.question, int(poll.anonymous),
                    poll.status.value, poll.created_at.isoformat(),
                    poll.deadline.isoformat() if poll.deadline else None,
                    poll.closed_at.isoformat() if poll.closed_at else None, poll.schedule_id,
                ),
        )
        conn.executemany(
                "INSERT INTO poll_options(poll_id, option_index, label) VALUES (?, ?, ?)",
                [(poll.poll_id, index, option.label) for index, option in enumerate(poll.options)],
            )

    def create_poll(self, poll: Poll) -> None:
        with self.transaction() as conn:
            self._insert_poll(conn, poll)

    def create_poll_and_advance_schedule(
        self, poll: Poll, schedule_id: str, observed_next_run: datetime, replacement: datetime,
    ) -> bool:
        """Insert a scheduled poll and advance its schedule atomically."""
        with self.transaction() as conn:
            result = conn.execute(
                "UPDATE schedules SET next_run = ? WHERE schedule_id = ? AND active = 1 AND next_run = ?",
                (replacement.isoformat(), schedule_id, observed_next_run.isoformat()),
            )
            if result.rowcount != 1:
                return False
            self._insert_poll(conn, poll)
            return True

    def get_poll(self, poll_id: str) -> Poll | None:
        row = self.connection.execute("SELECT * FROM polls WHERE poll_id = ?", (poll_id,)).fetchone()
        if row is None:
            return None
        options = tuple(
            PollOption(item["label"])
            for item in self.connection.execute(
                "SELECT label FROM poll_options WHERE poll_id = ? ORDER BY option_index", (poll_id,)
            )
        )
        return Poll(
            poll_id=row["poll_id"], group_id=row["group_id"], creator_id=row["creator_id"],
            question=row["question"], options=options, anonymous=bool(row["anonymous"]),
            status=PollStatus(row["status"]), created_at=_dt(row["created_at"]),
            deadline=_dt(row["deadline"]), closed_at=_dt(row["closed_at"]), schedule_id=row["schedule_id"],
        )

    def list_polls(self, group_id: str, status: PollStatus | None = None) -> list[Poll]:
        if status:
            rows = self.connection.execute(
                "SELECT poll_id FROM polls WHERE group_id = ? AND status = ? ORDER BY created_at DESC",
                (group_id, status.value),
            )
        else:
            rows = self.connection.execute(
                "SELECT poll_id FROM polls WHERE group_id = ? ORDER BY created_at DESC", (group_id,)
            )
        return [poll for row in rows if (poll := self.get_poll(row[0])) is not None]

    def update_poll_status(self, poll_id: str, status: PollStatus, closed_at: datetime | None) -> None:
        with self.transaction() as conn:
            conn.execute(
                "UPDATE polls SET status = ?, closed_at = ? WHERE poll_id = ?",
                (status.value, closed_at.isoformat() if closed_at else None, poll_id),
            )

    def expire_poll_if_due(self, poll_id: str, now: datetime) -> bool:
        with self.transaction() as conn:
            result = conn.execute(
                """UPDATE polls SET status = 'expired', closed_at = ?
                   WHERE poll_id = ? AND status = 'open' AND deadline IS NOT NULL AND deadline <= ?""",
                (now.isoformat(), poll_id, now.isoformat()),
            )
            return result.rowcount == 1

    def cast_vote(self, vote: Vote, now: datetime) -> str:
        """Record a vote only while the poll is open at commit time."""
        with self.transaction() as conn:
            poll = conn.execute(
                "SELECT group_id, status, deadline FROM polls WHERE poll_id = ?", (vote.poll_id,)
            ).fetchone()
            if poll is None:
                return "missing"
            if poll["group_id"] != vote.group_id:
                return "group"
            if poll["status"] != PollStatus.OPEN.value:
                return poll["status"]
            if poll["deadline"] is not None and poll["deadline"] <= now.isoformat():
                conn.execute(
                    "UPDATE polls SET status = 'expired', closed_at = ? WHERE poll_id = ? AND status = 'open'",
                    (now.isoformat(), vote.poll_id),
                )
                return "expired"
            option = conn.execute(
                "SELECT 1 FROM poll_options WHERE poll_id = ? AND option_index = ?",
                (vote.poll_id, vote.option_index),
            ).fetchone()
            if option is None:
                return "invalid_option"
            conn.execute(
                """INSERT INTO votes(poll_id, group_id, voter_id, option_index, created_at)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(poll_id, voter_id) DO UPDATE SET
                     option_index = excluded.option_index, created_at = excluded.created_at""",
                (vote.poll_id, vote.group_id, vote.voter_id, vote.option_index, vote.created_at.isoformat()),
            )
            return "ok"

    def close_poll(self, poll_id: str, now: datetime) -> str:
        """Close an open poll atomically, returning its resulting status."""
        with self.transaction() as conn:
            row = conn.execute("SELECT status, deadline FROM polls WHERE poll_id = ?", (poll_id,)).fetchone()
            if row is None:
                return "missing"
            if row["status"] != PollStatus.OPEN.value:
                return row["status"]
            if row["deadline"] is not None and row["deadline"] <= now.isoformat():
                conn.execute(
                    "UPDATE polls SET status = 'expired', closed_at = ? WHERE poll_id = ? AND status = 'open'",
                    (now.isoformat(), poll_id),
                )
                return "expired"
            conn.execute(
                "UPDATE polls SET status = 'closed', closed_at = ? WHERE poll_id = ? AND status = 'open'",
                (now.isoformat(), poll_id),
            )
            return "closed"

    def upsert_vote(self, vote: Vote) -> None:
        outcome = self.cast_vote(vote, datetime.now(timezone.utc))
        if outcome != "ok":
            raise ValueError(f"cannot record vote: {outcome}")

    def get_vote(self, poll_id: str, voter_id: str) -> Vote | None:
        row = self.connection.execute(
            "SELECT * FROM votes WHERE poll_id = ? AND voter_id = ?", (poll_id, voter_id)
        ).fetchone()
        if row is None:
            return None
        return Vote(row["poll_id"], row["group_id"], row["voter_id"], row["option_index"], _dt(row["created_at"]))

    def vote_counts(self, poll_id: str) -> dict[int, int]:
        rows = self.connection.execute(
            "SELECT option_index, COUNT(*) AS count FROM votes WHERE poll_id = ? GROUP BY option_index", (poll_id,)
        )
        return {int(row["option_index"]): int(row["count"]) for row in rows}

    def all_votes(self, poll_id: str) -> list[Vote]:
        rows = self.connection.execute("SELECT * FROM votes WHERE poll_id = ? ORDER BY created_at", (poll_id,))
        return [Vote(row["poll_id"], row["group_id"], row["voter_id"], row["option_index"], _dt(row["created_at"])) for row in rows]

    def poll_results(self, poll_id: str) -> tuple[dict[int, int], list[Vote]]:
        """Read counts and voter rows from one SQLite snapshot."""
        with self.transaction() as conn:
            counts = {
                int(row["option_index"]): int(row["count"])
                for row in conn.execute(
                    "SELECT option_index, COUNT(*) AS count FROM votes WHERE poll_id = ? GROUP BY option_index",
                    (poll_id,),
                )
            }
            rows = conn.execute("SELECT * FROM votes WHERE poll_id = ? ORDER BY created_at", (poll_id,)).fetchall()
            votes = [
                Vote(row["poll_id"], row["group_id"], row["voter_id"], row["option_index"], _dt(row["created_at"]))
                for row in rows
            ]
            return counts, votes

    def create_schedule(self, schedule: Schedule) -> None:
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO schedules VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (schedule.schedule_id, schedule.group_id, schedule.creator_id, schedule.question,
                 schedule.recurrence.value, schedule.local_time, schedule.timezone_name,
                 schedule.next_run.isoformat(), int(schedule.active)),
            )
            conn.executemany(
                "INSERT INTO schedule_options(schedule_id, option_index, label) VALUES (?, ?, ?)",
                [(schedule.schedule_id, index, option.label) for index, option in enumerate(schedule.options)],
            )

    def get_schedule(self, schedule_id: str) -> Schedule | None:
        row = self.connection.execute("SELECT * FROM schedules WHERE schedule_id = ?", (schedule_id,)).fetchone()
        if row is None:
            return None
        options = tuple(PollOption(item["label"]) for item in self.connection.execute(
            "SELECT label FROM schedule_options WHERE schedule_id = ? ORDER BY option_index", (schedule_id,)
        ))
        return Schedule(
            schedule_id=row["schedule_id"], group_id=row["group_id"], creator_id=row["creator_id"],
            question=row["question"], options=options, recurrence=Recurrence(row["recurrence"]),
            local_time=row["local_time"], timezone_name=row["timezone_name"], next_run=_dt(row["next_run"]),
            active=bool(row["active"]),
        )

    def list_schedules(self, group_id: str, active_only: bool = False) -> list[Schedule]:
        query = "SELECT schedule_id FROM schedules WHERE group_id = ?"
        params: tuple[object, ...] = (group_id,)
        if active_only:
            query += " AND active = 1"
        query += " ORDER BY next_run"
        return [schedule for row in self.connection.execute(query, params) if (schedule := self.get_schedule(row[0]))]

    def due_schedules(self, now: datetime) -> list[Schedule]:
        rows = self.connection.execute(
            "SELECT schedule_id FROM schedules WHERE active = 1 AND next_run <= ? ORDER BY next_run", (now.isoformat(),)
        )
        return [schedule for row in rows if (schedule := self.get_schedule(row[0]))]

    def claim_due_schedule(self, schedule_id: str, observed_next_run: datetime, replacement: datetime) -> Schedule | None:
        """Atomically claim one due schedule for a worker.

        A second worker that observed the same due row gets ``None`` because the
        conditional update no longer matches. This keeps recurring poll creation
        from duplicating work across scheduler threads or processes.
        """
        with self.transaction() as conn:
            result = conn.execute(
                "UPDATE schedules SET next_run = ? WHERE schedule_id = ? AND active = 1 AND next_run = ?",
                (replacement.isoformat(), schedule_id, observed_next_run.isoformat()),
            )
            if result.rowcount != 1:
                return None
        return self.get_schedule(schedule_id)

    def update_schedule_next_run(self, schedule_id: str, next_run: datetime) -> None:
        with self.transaction() as conn:
            conn.execute("UPDATE schedules SET next_run = ? WHERE schedule_id = ?", (next_run.isoformat(), schedule_id))

    def deactivate_schedule(self, schedule_id: str) -> None:
        with self.transaction() as conn:
            conn.execute("UPDATE schedules SET active = 0 WHERE schedule_id = ?", (schedule_id,))

    def backup(self, destination: str | Path) -> None:
        destination_path = Path(destination)
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        target = sqlite3.connect(str(destination_path))
        try:
            with self._lock:
                self.connection.backup(target)
        finally:
            target.close()

    def snapshot(self) -> dict[str, object]:
        with self.transaction() as conn:
            polls = conn.execute("SELECT * FROM polls ORDER BY poll_id").fetchall()
            schedules = conn.execute("SELECT * FROM schedules ORDER BY schedule_id").fetchall()
            return {
                "schema_version": SCHEMA_VERSION,
                "polls": [
                    {
                        **dict(row),
                        "options": [dict(item)["label"] for item in conn.execute(
                            "SELECT label FROM poll_options WHERE poll_id = ? ORDER BY option_index", (row["poll_id"],)
                        )],
                        "votes": [dict(vote) for vote in conn.execute(
                            "SELECT * FROM votes WHERE poll_id = ? ORDER BY voter_id", (row["poll_id"],)
                        )],
                    } for row in polls
                ],
                "schedules": [
                    {
                        **dict(row),
                        "options": [dict(item)["label"] for item in conn.execute(
                            "SELECT label FROM schedule_options WHERE schedule_id = ? ORDER BY option_index", (row["schedule_id"],)
                        )],
                    } for row in schedules
                ],
            }

    def export_json(self) -> str:
        return json.dumps(self.snapshot(), ensure_ascii=False, sort_keys=True, indent=2)

