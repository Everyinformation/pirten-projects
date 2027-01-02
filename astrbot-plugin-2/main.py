"""Optional AstrBot adapter for Group Pulse.

The core package remains usable without AstrBot. This module only imports AstrBot
when it is installed and otherwise exposes a small, testable adapter class.
"""

from __future__ import annotations

from pathlib import Path

from group_pulse.commands import CommandProcessor, RateLimiter
from group_pulse.models import Actor
from group_pulse.service import PollService
from group_pulse.storage import SQLiteStore

try:  # AstrBot is optional for local development and tests.
    from astrbot.api.star import Star as _AstrBotStar  # type: ignore
except ImportError:  # pragma: no cover - exercised when AstrBot is absent
    class _AstrBotStar:
        pass


class GroupPulsePlugin(_AstrBotStar):
    """Thin adapter that delegates all behavior to the standard-library core."""

    def __init__(self, data_dir: str | Path = "data", language: str = "en", rate_limit: int = 10) -> None:
        if isinstance(rate_limit, bool) or not isinstance(rate_limit, int) or not 1 <= rate_limit <= 100:
            raise ValueError("rate_limit must be between 1 and 100")
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.store = SQLiteStore(self.data_dir / "group-pulse.sqlite3")
        self.service = PollService(self.store)
        self.processor = CommandProcessor(self.service, limiter=RateLimiter(limit=rate_limit), language=language)

    def handle_message(self, group_id: str, user_id: str, text: str, display_name: str = "", is_moderator: bool = False) -> str:
        actor = Actor(user_id=user_id, group_id=group_id, display_name=display_name, is_moderator=is_moderator)
        return self.processor.handle(actor, text)

    def close(self) -> None:
        self.store.close()


Main = GroupPulsePlugin

