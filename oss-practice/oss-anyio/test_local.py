from __future__ import annotations

import json
import math
import sys
import threading
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import anyio
from anyio.streams.text import TextReceiveStream
from examples_local import ex05_compose, ex06_options


class TestRun(unittest.TestCase):
    def test_run_passes_arguments_and_returns_result(self) -> None:
        async def greet(name: str) -> str:
            await anyio.sleep(0)
            return f"你好，{name}！"

        self.assertEqual(anyio.run(greet, "AnyIO"), "你好，AnyIO！")

    def test_run_rejects_unknown_backend(self) -> None:
        with self.assertRaises(LookupError):
            anyio.run(anyio.sleep, 0, backend="unknown")


class TestCoreAPI(unittest.IsolatedAsyncioTestCase):
    async def test_run_rejects_nested_event_loop(self) -> None:
        with self.assertRaises(RuntimeError):
            anyio.run(anyio.sleep, 0)

    async def test_sleep_rejects_invalid_delays(self) -> None:
        for delay in (-1, -math.inf, math.nan):
            with self.subTest(delay=delay), self.assertRaises(ValueError):
                await anyio.sleep(delay)

    async def test_gather_without_coroutines(self) -> None:
        self.assertEqual(await anyio.gather(), ())

    async def test_task_group_waits_for_results(self) -> None:
        async def square(number: int) -> int:
            return number * number

        async with anyio.create_task_group() as group:
            first = group.start_soon(square, 3, name="first")
            second = group.create_task(square(4))

        self.assertEqual(first.name, "first")
        self.assertEqual((first.return_value, second.return_value), (9, 16))

    def test_memory_stream_rejects_invalid_buffer_sizes(self) -> None:
        for size in (-1, 1.5):
            with self.subTest(size=size), self.assertRaises(ValueError):
                anyio.create_memory_object_stream[int](max_buffer_size=size)

    async def test_memory_stream_drains_after_sender_closes(self) -> None:
        sender, receiver = anyio.create_memory_object_stream[str](max_buffer_size=2)
        async with receiver:
            async with sender:
                await sender.send("堂食")
                await sender.send("外带")

            self.assertEqual([item async for item in receiver], ["堂食", "外带"])

    def test_unbuffered_stream_requires_waiting_receiver(self) -> None:
        sender, receiver = anyio.create_memory_object_stream[int](max_buffer_size=0)
        with sender, receiver, self.assertRaises(anyio.WouldBlock):
            sender.send_nowait(1)

    def test_memory_stream_distinguishes_none_from_end(self) -> None:
        sender, receiver = anyio.create_memory_object_stream[int | None](1)
        with receiver:
            with sender:
                sender.send_nowait(None)

            self.assertIsNone(receiver.receive_nowait())
            with self.assertRaises(anyio.EndOfStream):
                receiver.receive_nowait()

    async def test_text_stream_decodes_each_utf8_split(self) -> None:
        message = "你🌏"
        data = message.encode("utf-8")
        for split in range(1, len(data)):
            with self.subTest(split=split):
                sender, receiver = anyio.create_memory_object_stream[bytes](2)
                async with TextReceiveStream(receiver) as stream:
                    with sender:
                        sender.send_nowait(data[:split])
                        sender.send_nowait(data[split:])

                    parts = [part async for part in stream]
                    self.assertEqual("".join(parts), message)

    async def test_text_stream_rejects_truncated_utf8_at_eof(self) -> None:
        for character in ("你", "🌏"):
            with self.subTest(character=character):
                sender, receiver = anyio.create_memory_object_stream[bytes](1)
                async with TextReceiveStream(receiver) as stream:
                    with sender:
                        sender.send_nowait(character.encode("utf-8")[:-1])

                    with self.assertRaises(UnicodeDecodeError):
                        await stream.receive()

    def test_semaphore_rejects_initial_value_above_maximum(self) -> None:
        with self.assertRaises(ValueError):
            anyio.Semaphore(2, max_value=1)

    async def test_fail_after_none_disables_timeout(self) -> None:
        with anyio.fail_after(None):
            self.assertEqual(anyio.current_effective_deadline(), math.inf)

    async def test_fail_after_raises_timeout(self) -> None:
        with self.assertRaises(TimeoutError), anyio.fail_after(0):
            await anyio.lowlevel.checkpoint()

    async def test_run_sync_uses_worker_thread(self) -> None:
        with anyio.fail_after(2):
            worker_id = await anyio.to_thread.run_sync(threading.get_ident)

        self.assertNotEqual(worker_id, threading.get_ident())


class TestExamples(unittest.IsolatedAsyncioTestCase):
    async def test_ex05_batches_only_items_below_target(self) -> None:
        with redirect_stdout(StringIO()) as output:
            await ex05_compose.main()

        batches = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(
            batches,
            [
                [{"商品": "咖啡豆", "补货量": 3}, {"商品": "纸杯", "补货量": 65}],
                [{"商品": "滤纸", "补货量": 12}],
            ],
        )

    async def test_ex06_waits_for_confirmation(self) -> None:
        confirmed = anyio.Event()
        with anyio.fail_after(2):
            async with anyio.create_task_group() as group:
                handle = await group.start(
                    ex06_options.count_items, confirmed, return_handle=True
                )
                self.assertEqual(handle.start_value, 3)
                self.assertIs(handle.status, anyio.TaskHandle.Status.PENDING)
                confirmed.set()
                self.assertEqual(await handle, 35)

    async def test_ex06_reports_boxes_then_items(self) -> None:
        with anyio.fail_after(2), redirect_stdout(StringIO()) as output:
            await ex06_options.main()

        self.assertEqual(
            output.getvalue().splitlines(),
            ["库存盘点已就绪，共 3 箱", "盘点完成，共 35 件"],
        )


if __name__ == "__main__":
    unittest.main()
