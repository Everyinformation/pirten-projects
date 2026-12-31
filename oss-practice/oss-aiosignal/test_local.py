"""Local unittest coverage for the aiosignal core API."""

import asyncio
import sys
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

# Make sure this test imports the checkout's local aiosignal package.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from aiosignal import Signal
from examples_local.ex05_compose import Message, MessageBus
from examples_local.ex06_options import Worker


class SignalTests(unittest.TestCase):
    def test_callbacks_run_in_registration_order(self) -> None:
        signal = Signal("order-test")
        calls: list[str] = []

        async def first(value: str) -> None:
            calls.append(f"first:{value}")

        async def second(value: str) -> None:
            calls.append(f"second:{value}")

        signal.append(first)
        signal.append(second)
        signal.freeze()

        asyncio.run(signal.send("ready"))

        self.assertEqual(calls, ["first:ready", "second:ready"])

    def test_send_passes_positional_and_keyword_arguments(self) -> None:
        signal = Signal("arguments-test")
        received: list[tuple[str, int]] = []

        async def callback(name: str, *, count: int) -> None:
            received.append((name, count))

        signal.append(callback)
        signal.freeze()
        asyncio.run(signal.send("item", count=3))

        self.assertEqual(received, [("item", 3)])

    def test_signal_is_a_decorator(self) -> None:
        signal = Signal("decorator-test")
        received: list[str] = []

        @signal
        async def callback(value: str) -> None:
            received.append(value)

        self.assertIs(signal[0], callback)
        signal.freeze()
        asyncio.run(signal.send("decorated"))

        self.assertEqual(received, ["decorated"])

    def test_send_requires_a_frozen_signal(self) -> None:
        signal = Signal("not-frozen-test")

        with self.assertRaisesRegex(RuntimeError, "Cannot send non-frozen signal"):
            asyncio.run(signal.send())

    def test_frozen_signal_rejects_mutations(self) -> None:
        signal = Signal("mutation-test")

        async def callback() -> None:
            return

        signal.append(callback)
        signal.freeze()

        with self.assertRaises(RuntimeError):
            signal.append(callback)
        with self.assertRaises(RuntimeError):
            signal[0] = callback
        with self.assertRaises(RuntimeError):
            del signal[0]

    def test_empty_frozen_signal_can_send(self) -> None:
        signal = Signal("empty-test")
        signal.freeze()

        asyncio.run(signal.send())
        self.assertEqual(len(signal), 0)

    def test_none_owner_and_none_payload(self) -> None:
        signal = Signal(None)
        received: list[object] = []

        async def callback(value: object) -> None:
            received.append(value)

        signal.append(callback)
        signal.freeze()
        asyncio.run(signal.send(None))

        self.assertEqual(received, [None])

    def test_empty_string_and_large_integer_payloads(self) -> None:
        signal = Signal("boundary-values-test")
        received: list[tuple[str, int]] = []

        async def callback(text: str, *, number: int) -> None:
            received.append((text, number))

        signal.append(callback)
        signal.freeze()
        asyncio.run(signal.send("", number=10**100))

        self.assertEqual(received, [("", 10**100)])

    def test_non_callable_callback_raises_type_error(self) -> None:
        signal = Signal("non-callable-test")
        signal.append(None)  # type: ignore[arg-type]
        signal.freeze()

        with self.assertRaises(TypeError):
            asyncio.run(signal.send())

    def test_synchronous_callback_raises_type_error(self) -> None:
        signal = Signal("sync-callback-test")

        def callback() -> str:
            return "not awaitable"

        signal.append(callback)  # type: ignore[arg-type]
        signal.freeze()

        with self.assertRaises(TypeError):
            asyncio.run(signal.send())

    def test_callback_exception_propagates(self) -> None:
        signal = Signal("callback-error-test")

        async def callback() -> None:
            raise LookupError("lookup failed")

        signal.append(callback)
        signal.freeze()

        with self.assertRaisesRegex(LookupError, "lookup failed"):
            asyncio.run(signal.send())

    def test_message_bus_queues_immutable_message(self) -> None:
        bus = MessageBus()
        message = Message("build.finished", "package ready")

        async def enqueue(received: Message) -> None:
            await bus.messages.put(received)

        bus.published.append(enqueue)
        bus.published.freeze()

        async def consume() -> Message:
            await bus.published.send(message)
            received = await bus.messages.get()
            bus.messages.task_done()
            await bus.messages.join()
            return received

        self.assertEqual(asyncio.run(consume()), message)
        with self.assertRaises(FrozenInstanceError):
            message.body = "changed"  # type: ignore[misc]

    def test_typed_signal_with_worker_owner(self) -> None:
        owner = Worker()
        signal = Signal[str, int](owner)
        received: list[tuple[str, int]] = []

        async def report(label: str, count: int) -> None:
            received.append((label, count))

        signal.append(report)
        signal.freeze()
        asyncio.run(signal.send("deploy", 2))

        self.assertTrue(signal.frozen)
        self.assertEqual(received, [("deploy", 2)])
        self.assertEqual(
            repr(Signal[str, int](owner)), "<Signal owner=<Worker>, frozen=False, []>"
        )

    def test_send_multiple_argument_cases(self) -> None:
        cases = (
            ("normal", "item", 3),
            ("empty text", "", 0),
            ("unicode", "雪 ☃", 1),
            ("negative", "retry", -2),
            ("large", "batch", 10**50),
        )

        for case_name, text, number in cases:
            with self.subTest(case=case_name):
                signal = Signal("subtest")
                received: list[tuple[str, int]] = []

                async def callback(value: str, *, count: int) -> None:
                    received.append((value, count))

                signal.append(callback)
                signal.freeze()
                asyncio.run(signal.send(text, count=number))

                self.assertEqual(received, [(text, number)])


if __name__ == "__main__":
    unittest.main()
