import gc
import unittest
import weakref

from blinker import ANY
from blinker import Namespace
from blinker import Signal


class SignalTests(unittest.TestCase):
    def test_send(self):
        started = Signal()

        def log_round(sender, *, round_number):
            return f"{sender} 第 {round_number} 轮"

        def get_round(sender, *, round_number):
            return round_number

        started.connect(log_round)
        started.connect(get_round)
        results = started.send("棋局 A", round_number=2)

        self.assertCountEqual(
            results, [(log_round, "棋局 A 第 2 轮"), (get_round, 2)]
        )

    def test_sender_filter(self):
        started = Signal()
        game_a = object()
        game_b = object()

        def watch_a(sender):
            return sender

        def watch_all(sender):
            return sender

        started.connect(watch_a, sender=game_a)
        started.connect(watch_all, sender=ANY)

        self.assertCountEqual(
            started.send(game_a), [(watch_a, game_a), (watch_all, game_a)]
        )
        self.assertEqual(started.send(game_b), [(watch_all, game_b)])

    def test_disconnect(self):
        started = Signal()
        received = []

        def watch(sender):
            received.append(sender)

        started.connect(watch)
        started.send("棋局 A")
        started.disconnect(watch)

        self.assertEqual(started.send("棋局 B"), [])
        self.assertEqual(received, ["棋局 A"])

    def test_weak_receiver_collected(self):
        class Watcher:
            def watch(self, sender):
                return sender

        started = Signal()
        watcher = Watcher()
        watcher_ref = weakref.ref(watcher)
        started.connect(watcher.watch, weak=True)
        self.assertEqual(len(started.send("棋局 A")), 1)

        del watcher
        gc.collect()

        self.assertIsNone(watcher_ref())
        self.assertFalse(started.has_receivers_for("棋局 A"))
        self.assertEqual(started.send("棋局 A"), [])

    def test_namespace_reuses_named_signal(self):
        games = Namespace()
        other = Namespace()
        started = games.signal("round-started")

        self.assertIs(games.signal("round-started"), started)
        self.assertIsNot(other.signal("round-started"), started)

    def test_send_return_values(self):
        started = Signal()
        token = object()

        def get_token(sender):
            return token

        def notify(sender):
            pass

        started.connect(get_token)
        started.connect(notify)
        results = started.send("棋局 A")

        self.assertIsInstance(results, list)
        self.assertCountEqual(results, [(get_token, token), (notify, None)])

    def test_send_without_receivers(self):
        started = Signal()
        self.assertEqual(started.send("棋局 A"), [])

    def test_duplicate_connect_calls_receiver_once(self):
        started = Signal()
        received = []

        def watch(sender):
            received.append(sender)

        started.connect(watch)
        started.connect(watch)
        results = started.send("棋局 A")

        self.assertEqual(received, ["棋局 A"])
        self.assertEqual(results, [(watch, None)])

    def test_send_propagates_receiver_exception(self):
        started = Signal()
        error = ValueError("轮次无效")

        def reject(sender):
            raise error

        started.connect(reject)
        with self.assertRaises(ValueError) as caught:
            started.send("棋局 A")

        self.assertIs(caught.exception, error)


if __name__ == "__main__":
    unittest.main()
