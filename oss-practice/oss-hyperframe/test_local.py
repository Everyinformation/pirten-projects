"""在项目根目录运行 python3 -B -m unittest -v test_local。"""

import codecs
import gzip
import sys
import unittest
from contextlib import redirect_stdout
from importlib.metadata import PackageNotFoundError
from io import BytesIO, StringIO
from itertools import product
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))
try:
    from hyperframe import frame as hf
except PackageNotFoundError as exc:
    if exc.name != "hyperframe":
        raise
    # 未构建且未安装时，只在内存中补上开发版本号。
    version_module = ModuleType("hyperframe._version")
    version_module.version = "0.0.0-dev"
    sys.modules[version_module.__name__] = version_module
    from hyperframe import frame as hf
finally:
    sys.path.pop(0)

from hyperframe import exceptions

if Path(hf.__file__).resolve() != SRC / "hyperframe" / "frame.py":
    raise ImportError("测试需要使用当前项目的 src/hyperframe/frame.py")

# 示例会自行插入 src 路径，导入后恢复测试进程原有的搜索路径。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local import ex05_compose, ex06_options


class FrameTests(unittest.TestCase):
    def round_trip(self, outgoing):
        wire = memoryview(outgoing.serialize())
        incoming, length = hf.Frame.parse_frame_header(wire[:9])
        self.assertIs(type(incoming), type(outgoing))
        self.assertEqual(incoming.stream_id, outgoing.stream_id)
        self.assertEqual(incoming.flags, outgoing.flags)
        self.assertEqual(length, len(wire) - 9)
        incoming.parse_body(wire[9:])
        self.assertEqual(incoming.body_len, length)
        self.assertEqual(incoming.serialize(), wire.tobytes())
        return incoming

    def test_data_serialization(self):
        frame = hf.DataFrame(1, data=b"hello")
        frame.flags.add("END_STREAM")
        header = bytes.fromhex("00 00 05 00 01 00 00 00 01")
        self.assertEqual(frame.serialize_body(), b"hello")
        self.assertEqual(frame.serialize(), header + b"hello")
        self.assertEqual(frame.body_len, 5)

    def test_parse_padded_data(self):
        header = memoryview(bytes.fromhex("00 00 06 00 09 00 00 00 05"))
        frame, length = hf.Frame.parse_frame_header(header)
        self.assertIsInstance(frame, hf.DataFrame)
        self.assertEqual((frame.stream_id, length), (5, 6))
        self.assertEqual(frame.flags, {"END_STREAM", "PADDED"})
        frame.parse_body(memoryview(b"\x02abc\x00\x00"))
        self.assertEqual(frame.data, b"abc")
        self.assertEqual(frame.pad_length, 2)
        self.assertEqual(frame.flow_controlled_length, 6)

    def test_padding_exceeds_body(self):
        frame = hf.DataFrame(1, flags=["PADDED"])
        with self.assertRaises(exceptions.InvalidPaddingError):
            frame.parse_body(memoryview(b"\x02\x00"))

    def test_empty_data_with_padding_limits(self):
        for size in (0, 255):
            with self.subTest(size=size):
                frame = hf.DataFrame(1, data=b"", flags=["PADDED"], pad_length=size)
                parsed = self.round_trip(frame)
                self.assertEqual(parsed.data, b"")
                self.assertEqual(parsed.pad_length, size)
                # 即使填充为零，长度字段仍占一个字节。
                self.assertEqual(parsed.flow_controlled_length, 1 + size)
                self.assertEqual(parsed.body_len, 1 + size)

    def test_padding_length_out_of_range(self):
        for size in (-1, 256):
            with self.subTest(size=size), self.assertRaises(exceptions.InvalidDataError):
                hf.DataFrame(1, flags=["PADDED"], pad_length=size).serialize()

    def test_missing_padding_length(self):
        with self.assertRaises(exceptions.InvalidFrameError):
            hf.DataFrame(1, flags=["PADDED"]).parse_body(memoryview(b""))

    def test_empty_and_binary_data(self):
        for data in (b"", b"\x00\r\n\xff"):
            with self.subTest(data=data):
                parsed = self.round_trip(hf.DataFrame(1, data=data))
                self.assertEqual(parsed.data, data)
                self.assertEqual(parsed.flow_controlled_length, len(data))

    def test_utf8_data_frame_combinations(self):
        # 覆盖 1 至 4 字节的 UTF-8 码点，以及跨帧和单帧传输。
        texts = ("HTTP/2", "café", "中文", "你好🌍！")
        for text, size, padded in product(texts, (1, 2, 3, 4, 16), (False, True)):
            with self.subTest(text=text, size=size, padded=padded):
                payload = text.encode("utf-8")
                decoder = codecs.getincrementaldecoder("utf-8")()
                parts = []
                for start in range(0, len(payload), size):
                    chunk = payload[start : start + size]
                    frame = hf.DataFrame(1, data=chunk)
                    if padded:
                        frame.flags.add("PADDED")
                        frame.pad_length = 2
                    if start + len(chunk) == len(payload):
                        frame.flags.add("END_STREAM")

                    parsed = self.round_trip(frame)
                    self.assertEqual(parsed.data, chunk)
                    # 填充长度字段和两个填充字节计入流量控制，但不参与解码。
                    expected_size = len(chunk) + (3 if padded else 0)
                    self.assertEqual(parsed.body_len, expected_size)
                    self.assertEqual(parsed.flow_controlled_length, expected_size)
                    parts.append(decoder.decode(parsed.data, final="END_STREAM" in parsed.flags))

                self.assertEqual("".join(parts), text)

    def test_flags(self):
        frame = hf.DataFrame(1)
        self.assertEqual(frame.parse_flags(0x81), {"END_STREAM"})
        self.assertEqual(frame.flag_byte, 0x81)
        frame.flags.discard("END_STREAM")
        self.assertFalse(frame.flags)
        with self.assertRaises(ValueError):
            frame.flags.add("ACK")

    def test_stream_id_rules(self):
        with self.assertRaises(exceptions.InvalidDataError):
            hf.DataFrame(0)
        with self.assertRaises(exceptions.InvalidDataError):
            hf.SettingsFrame(stream_id=1)

    def test_body_size_limit(self):
        frame = hf.DataFrame(1, data=b"abc")
        self.assertEqual(len(frame.serialize(max_size=3)), 9 + 3)
        with self.assertRaises(exceptions.InvalidFrameError):
            frame.serialize(max_size=2)

    def test_header_requires_nine_bytes(self):
        for size in (0, 8, 10):
            with self.subTest(size=size), self.assertRaises(exceptions.InvalidFrameError):
                hf.Frame.parse_frame_header(memoryview(bytes(size)))

    def test_maximum_header_fields(self):
        # 只解析帧头即可验证 24 位长度、31 位流 ID 和最高保留位。
        header = memoryview(bytes.fromhex("ff ff ff 00 00 ff ff ff ff"))
        frame, length = hf.Frame.parse_frame_header(header)
        self.assertIsInstance(frame, hf.DataFrame)
        self.assertEqual(length, 2**24 - 1)
        self.assertEqual(frame.stream_id, 2**31 - 1)

    def test_headers_with_priority(self):
        frame = hf.HeadersFrame(
            3,
            data=b"\x88",
            flags=["PRIORITY", "END_HEADERS"],
            depends_on=1,
            stream_weight=15,
            exclusive=True,
        )
        parsed = self.round_trip(frame)
        self.assertEqual(parsed.data, b"\x88")
        self.assertEqual(parsed.depends_on, 1)
        self.assertEqual(parsed.stream_weight, 15)
        self.assertTrue(parsed.exclusive)

    def test_settings(self):
        settings = {
            hf.SettingsFrame.MAX_CONCURRENT_STREAMS: 100,
            hf.SettingsFrame.INITIAL_WINDOW_SIZE: 65536,
        }
        frame = hf.SettingsFrame(settings=settings)
        self.assertEqual(frame.serialize_body(), bytes.fromhex("0003 00000064 0004 00010000"))
        self.assertEqual(self.round_trip(frame).settings, settings)

    def test_settings_ack(self):
        ack = self.round_trip(hf.SettingsFrame(flags=["ACK"]))
        self.assertEqual(ack.settings, {})
        self.assertEqual(ack.body_len, 0)
        with self.assertRaises(exceptions.InvalidDataError):
            hf.SettingsFrame(flags=["ACK"], settings={hf.SettingsFrame.ENABLE_PUSH: 0})

    def test_none_collections_encode_empty_bodies(self):
        settings = self.round_trip(hf.SettingsFrame(settings=None))
        self.assertEqual(settings.settings, {})
        self.assertEqual(settings.body_len, 0)
        origins = self.round_trip(hf.OriginFrame(origin_entries=None))
        self.assertEqual(origins.origin_entries, [])
        self.assertEqual(origins.body_len, 0)

    def test_max_frame_size_setting_boundaries(self):
        key = hf.SettingsFrame.MAX_FRAME_SIZE
        for size in (2**14, 2**24 - 1):
            with self.subTest(size=size):
                parsed = self.round_trip(hf.SettingsFrame(settings={key: size}))
                self.assertEqual(parsed.settings, {key: size})
        for size in (2**14 - 1, 2**24):
            with self.subTest(size=size), self.assertRaises(exceptions.InvalidDataError):
                hf.SettingsFrame(settings={key: size}).serialize()

    def test_incomplete_settings_entry(self):
        # 每项需要 6 字节，完整条目之后也不能有残缺条目。
        for size in (1, 5, 7):
            with self.subTest(size=size), self.assertRaises(exceptions.InvalidFrameError):
                hf.SettingsFrame().parse_body(memoryview(bytes(size)))

    def test_ping(self):
        parsed = self.round_trip(hf.PingFrame(opaque_data=b"ping"))
        self.assertEqual(parsed.opaque_data, b"ping\x00\x00\x00\x00")

    def test_ping_payload_limits(self):
        for data in (b"", b"12345678"):
            with self.subTest(data=data):
                parsed = self.round_trip(hf.PingFrame(opaque_data=data))
                self.assertEqual(parsed.opaque_data, data.ljust(8, b"\x00"))
        with self.assertRaises(exceptions.InvalidFrameError):
            hf.PingFrame(opaque_data=b"123456789").serialize()

    def test_ping_requires_exactly_eight_received_bytes(self):
        for size in (0, 7, 9):
            with self.subTest(size=size), self.assertRaises(exceptions.InvalidFrameError):
                hf.PingFrame().parse_body(memoryview(bytes(size)))

    def test_window_update(self):
        for stream_id in (0, 1):
            with self.subTest(stream_id=stream_id):
                frame = hf.WindowUpdateFrame(stream_id, window_increment=1024)
                self.assertEqual(self.round_trip(frame).window_increment, 1024)

    def test_window_increment_boundaries(self):
        for value in (1, 2**31 - 1):
            with self.subTest(value=value):
                frame = hf.WindowUpdateFrame(0, window_increment=value)
                self.assertEqual(self.round_trip(frame).window_increment, value)
        for value in (-1, 0, 2**31):
            with self.subTest(value=value), self.assertRaises(exceptions.InvalidDataError):
                hf.WindowUpdateFrame(0, window_increment=value).serialize()

    def test_window_increment_zero_after_masking_reserved_bit(self):
        for value in (0, 0x80000000):
            with self.subTest(value=value), self.assertRaises(exceptions.InvalidDataError):
                hf.WindowUpdateFrame(0).parse_body(memoryview(value.to_bytes(4, "big")))

    def test_other_registered_frames(self):
        frames = [
            hf.PriorityFrame(3, depends_on=1, stream_weight=10),
            hf.RstStreamFrame(1, error_code=8),
            hf.PushPromiseFrame(1, promised_stream_id=2, data=b"\x82"),
            hf.GoAwayFrame(last_stream_id=3, additional_data=b"done"),
            hf.ContinuationFrame(1, data=b"\x84", flags=["END_HEADERS"]),
            hf.AltSvcFrame(1, field=b'h2=":443"'),
            hf.OriginFrame(origin_entries=["https://example.test"]),
            hf.PriorityUpdateFrame(prioritized_stream_id=1, priority_field_value="u=3"),
        ]
        for frame in frames:
            with self.subTest(frame=type(frame).__name__):
                self.assertIs(hf.FRAMES[frame.type], type(frame))
                self.round_trip(frame)

    def test_unknown_frame_preserves_bytes(self):
        frame = hf.ExtensionFrame(type=0xFE, stream_id=1, flag_byte=0xA5, body=b"xyz")
        parsed = self.round_trip(frame)
        self.assertEqual((parsed.type, parsed.flag_byte, parsed.body), (0xFE, 0xA5, b"xyz"))

    def test_strict_mode_rejects_unknown_frame(self):
        header = memoryview(bytes.fromhex("00 00 03 fe a5 00 00 00 01"))
        with self.assertRaises(exceptions.UnknownFrameError) as caught:
            hf.Frame.parse_frame_header(header, strict=True)
        self.assertEqual(caught.exception.frame_type, 0xFE)
        self.assertEqual(caught.exception.length, 3)


class FrameErrorTests(unittest.TestCase):
    def test_header_rejects_invalid_stream_association(self):
        headers = (
            "00 00 00 00 00 80 00 00 00",  # DATA 清除保留位后流 ID 为 0
            "00 00 00 04 00 00 00 00 01",  # SETTINGS 不能指定流 1
        )
        for header in headers:
            with self.subTest(header=header), self.assertRaises(exceptions.InvalidDataError):
                hf.Frame.parse_frame_header(memoryview(bytes.fromhex(header)))

    def test_truncated_required_fields(self):
        cases = (
            (hf.HeadersFrame(1, flags=["PRIORITY"]), 4),
            (hf.PushPromiseFrame(1), 3),
            (hf.RstStreamFrame(1), 3),
            (hf.GoAwayFrame(), 7),
            (hf.PriorityUpdateFrame(), 3),
        )
        for frame, size in cases:
            with self.subTest(frame=type(frame).__name__):
                with self.assertRaises(exceptions.InvalidFrameError):
                    frame.parse_body(memoryview(bytes(size)))

    def test_padding_cannot_overlap_required_fields(self):
        # 扣除优先级字段或承诺流 ID 后，只剩 1 字节，无法填充 2 字节。
        cases = (
            (hf.HeadersFrame(1, flags=["PADDED", "PRIORITY"]), "02 00000000 0f 00"),
            (hf.PushPromiseFrame(1, flags=["PADDED"]), "02 00000002 00"),
        )
        for frame, body in cases:
            with self.subTest(frame=type(frame).__name__):
                with self.assertRaises(exceptions.InvalidPaddingError):
                    frame.parse_body(memoryview(bytes.fromhex(body)))

    def test_settings_ack_rejects_received_payload(self):
        ack = hf.SettingsFrame(flags=["ACK"])
        with self.assertRaises(exceptions.InvalidDataError):
            ack.parse_body(memoryview(bytes.fromhex("0002 00000001")))

    def test_settings_ack_revalidates_after_mutation(self):
        ack = hf.SettingsFrame(flags=["ACK"])
        ack.settings[hf.SettingsFrame.ENABLE_PUSH] = 1
        with self.assertRaises(exceptions.InvalidDataError):
            ack.serialize()

    def test_invalid_settings_report_protocol_error_codes(self):
        cases = (
            (hf.SettingsFrame.ENABLE_PUSH, 2, 0x1),  # PROTOCOL_ERROR
            (hf.SettingsFrame.INITIAL_WINDOW_SIZE, 2**31, 0x3),  # FLOW_CONTROL_ERROR
        )
        for key, value, code in cases:
            with self.subTest(key=key):
                body = key.to_bytes(2, "big") + value.to_bytes(4, "big")
                with self.assertRaises(exceptions.InvalidDataError) as received:
                    hf.SettingsFrame().parse_body(memoryview(body))
                self.assertEqual(received.exception.error_code, code)

                outgoing = hf.SettingsFrame(settings={key: value})
                with self.assertRaises(exceptions.InvalidDataError) as sent:
                    outgoing.serialize()
                self.assertEqual(sent.exception.error_code, code)

    def test_invalid_promised_stream_id(self):
        # 承诺流 ID 必须是非零偶数，且不能与当前流 ID 相同。
        for stream_id, promised_id in ((1, 0), (1, 3), (2, 2), (2, 0x80000002)):
            with self.subTest(stream_id=stream_id, promised_id=promised_id):
                frame = hf.PushPromiseFrame(stream_id)
                with self.assertRaises(exceptions.InvalidDataError):
                    frame.parse_body(memoryview(promised_id.to_bytes(4, "big")))

    def test_altsvc_rejects_text_instead_of_bytes(self):
        with self.assertRaises(exceptions.InvalidDataError):
            hf.AltSvcFrame(0, origin="https://example.test")
        with self.assertRaises(exceptions.InvalidDataError):
            hf.AltSvcFrame(1, field='h2=":443"')

    def test_priority_update_rejects_non_ascii_value(self):
        body = b"\x00\x00\x00\x01u=\xff"
        with self.assertRaises(exceptions.InvalidFrameError):
            hf.PriorityUpdateFrame().parse_body(memoryview(body))

    def test_origin_rejects_truncated_length_or_value(self):
        for body in (b"\x00", b"\x00\x04abc"):
            with self.subTest(body=body), self.assertRaises(exceptions.InvalidFrameError):
                hf.OriginFrame().parse_body(memoryview(body))

    def test_origin_skips_non_ascii_entry_and_keeps_next(self):
        origin = b"https://example.test"
        body = b"\x00\x01\xff" + len(origin).to_bytes(2, "big") + origin
        frame = hf.OriginFrame()
        frame.parse_body(memoryview(body))
        self.assertEqual(frame.origin_entries, ["https://example.test"])
        self.assertEqual(frame.body_len, len(body))


class ExampleTests(unittest.TestCase):
    def run_ex05(self):
        # 保留示例实际写出的字节流，独立检查每一帧。
        wire = BytesIO()
        output = StringIO()
        with patch.object(ex05_compose, "BytesIO", return_value=wire), redirect_stdout(output):
            ex05_compose.main()

        wire.seek(0)
        frames = []
        while header := wire.read(9):
            frame, length = hf.Frame.parse_frame_header(memoryview(header))
            self.assertIsInstance(frame, hf.DataFrame)
            self.assertEqual(frame.stream_id, 1)
            body = wire.read(length)
            self.assertEqual(len(body), length)
            frame.parse_body(memoryview(body))
            frames.append(frame)
        return frames, output.getvalue()

    def test_ex05_chunk_sizes_and_end_stream(self):
        frames, _ = self.run_ex05()
        self.assertGreater(len(frames), 1)
        for frame in frames[:-1]:
            self.assertEqual(frame.body_len, 32)
            self.assertNotIn("END_STREAM", frame.flags)
        self.assertTrue(1 <= frames[-1].body_len <= 32)
        self.assertIn("END_STREAM", frames[-1].flags)

    def test_ex05_gzip_reassembly_and_wire_size(self):
        frames, output = self.run_ex05()
        compressed = b"".join(frame.data for frame in frames)
        expected = "".join(f"第 {i} 次检查：正常\n" for i in range(1, 11))
        self.assertEqual(gzip.decompress(compressed), expected.encode("utf-8"))
        # 压缩结果大小可能因环境而异，每帧的帧头固定为 9 字节。
        self.assertIn(f"含帧头共 {len(compressed) + 9 * len(frames)} 字节", output)
        self.assertIn("共 10 条记录", output)

    def test_ex06_option_results(self):
        output = StringIO()
        with redirect_stdout(output):
            ex06_options.main()
        report = output.getvalue()
        self.assertRegex(report, r"strict=False.*ExtensionFrame.*0xA5.*b'demo'")
        self.assertRegex(report, r"strict=True.*UnknownFrameError.*0xFE.*4 字节")
        self.assertRegex(report, r"max_size=4.*13 字节")
        self.assertRegex(report, r"max_size=3.*InvalidFrameError")

    def test_ex06_extension_body_limit_preserves_wire_bytes(self):
        wire = bytes.fromhex("00 00 04 fe a5 00 00 00 01") + b"demo"
        frame, length = hf.Frame.parse_frame_header(memoryview(wire)[:9], strict=False)
        self.assertIsInstance(frame, hf.ExtensionFrame)
        self.assertEqual(length, 4)
        frame.parse_body(memoryview(wire)[9:])
        with self.assertRaises(exceptions.InvalidFrameError):
            frame.serialize(max_size=3)
        self.assertEqual(frame.serialize(max_size=4), wire)


if __name__ == "__main__":
    unittest.main()
