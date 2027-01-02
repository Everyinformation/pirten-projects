import unittest

from group_pulse.commands import CommandProcessor, RateLimiter, parse_command
from group_pulse.models import Actor
from group_pulse.service import PollService
from group_pulse.storage import SQLiteStore


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.service = PollService(SQLiteStore(":memory:"), id_factory=lambda prefix: prefix + "1")
        self.actor = Actor("u1", "g1")

    def test_parse_create_flags(self):
        parsed = parse_command('/poll create "Question" | A | B --minutes 5 --anonymous')
        self.assertEqual(parsed.action, "create")
        self.assertEqual(parsed.flag("minutes"), "5")
        self.assertTrue(parsed.flag("anonymous"))

    def test_parse_preserves_three_options(self):
        parsed = parse_command('/poll create Q | A | B | C')
        self.assertEqual(parsed.parts, ("Q", "A", "B", "C"))

    def test_processor_create_vote_results(self):
        processor = CommandProcessor(self.service)
        created = processor.handle(self.actor, "/poll create Q | A | B")
        self.assertIn("created", created)
        processor.handle(self.actor, "/poll vote p1 1")
        self.assertIn("A: 1", processor.handle(self.actor, "/poll results p1"))

    def test_processor_localizes_chinese(self):
        processor = CommandProcessor(self.service, language="zh")
        self.assertIn("投票命令", processor.handle(self.actor, "/poll help"))

    def test_rate_limiter_is_per_group_and_user(self):
        now = [0.0]
        limiter = RateLimiter(limit=1, window_seconds=10, clock=lambda: now[0])
        self.assertTrue(limiter.allow(self.actor))
        self.assertFalse(limiter.allow(self.actor))
        self.assertTrue(limiter.allow(Actor("other", "g1")))
        now[0] = 11
        self.assertTrue(limiter.allow(self.actor))

    def test_rate_limiter_allows_only_one_concurrent_event(self):
        import threading
        limiter = RateLimiter(limit=1, window_seconds=60, clock=lambda: 0.0)
        outcomes = []
        threads = [threading.Thread(target=lambda: outcomes.append(limiter.allow(self.actor))) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sum(outcomes), 1)

    def test_path_traversal_export_is_rejected(self):
        processor = CommandProcessor(self.service)
        response = processor.handle(self.actor, "/poll export ../outside.json")
        self.assertIn("unsafe path", response)

    def test_path_traversal_import_is_rejected(self):
        processor = CommandProcessor(self.service)
        response = processor.handle(self.actor, "/poll import ../outside.json")
        self.assertIn("unsafe path", response)

    def test_unknown_command_is_error(self):
        processor = CommandProcessor(self.service)
        self.assertIn("unknown command", processor.handle(self.actor, "/poll nope"))

    def test_export_rejects_extra_path_arguments(self):
        processor = CommandProcessor(self.service)
        self.assertIn("usage: export", processor.handle(self.actor, "/poll export one.json two.json"))

    def test_list_accepts_expired_filter(self):
        processor = CommandProcessor(self.service)
        self.assertEqual(processor.handle(self.actor, "/poll list expired"), "(none)")

