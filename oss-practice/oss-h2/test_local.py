"""h2 核心 API 的内存测试。运行方式为 python3 -I -B test_local.py -v。"""

import codecs
import gzip
import json
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote, unquote


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "examples_local"))
import ex05_compose
import ex06_options
from ex01_basic import use_local_sources

use_local_sources()

import h2
from h2 import events
from h2.config import H2Configuration
from h2.connection import H2Connection
from h2.errors import ErrorCodes
from h2.exceptions import (
    FlowControlError,
    FrameTooLargeError,
    InvalidBodyLengthError,
    InvalidSettingsValueError,
    NoSuchStreamError,
    ProtocolError,
    StreamClosedError,
    TooManyStreamsError,
)
from h2.settings import SettingCodes, Settings

if Path(h2.__file__).resolve() != ROOT / "src/h2/__init__.py":
    raise ImportError("测试需要使用当前仓库的 src/h2")


class ConnectionTestCase(unittest.TestCase):
    def setUp(self):
        # 客户端保留默认的字节首部，服务端将收到的首部解码为字符串。
        self.client = H2Connection()
        self.server = H2Connection(config=H2Configuration(client_side=False, header_encoding="utf-8"))
        self.client.initiate_connection()
        self.server.initiate_connection()
        self.server_initial = self.server.receive_data(self.client.data_to_send())
        self.client_initial = self.client.receive_data(self.server.data_to_send())
        self.server_initial.extend(self.server.receive_data(self.client.data_to_send()))

    def send_request(self, path="/", *, method="GET", end_stream=True):
        stream_id = self.client.get_next_available_stream_id()
        headers = [
            (":method", method),
            (":scheme", "https"),
            (":authority", "example.test"),
            (":path", path),
        ]
        self.client.send_headers(stream_id, headers, end_stream=end_stream)
        return stream_id

    def set_initial_window(self, size):
        self.server.update_settings({SettingCodes.INITIAL_WINDOW_SIZE: size})
        self.client.receive_data(self.server.data_to_send())
        self.server.receive_data(self.client.data_to_send())


class ConnectionTests(ConnectionTestCase):
    def test_initial_settings_exchange(self):
        for received in (self.server_initial, self.client_initial):
            changed, ack = received
            self.assertIsInstance(changed, events.RemoteSettingsChanged)
            self.assertIsInstance(ack, events.SettingsAcknowledged)
        self.assertEqual(self.client.data_to_send(), b"")
        self.assertEqual(self.server.data_to_send(), b"")

    def test_get_response(self):
        stream_id = self.send_request("/hello")
        request, end = self.server.receive_data(self.client.data_to_send())
        self.assertIsInstance(request, events.RequestReceived)
        self.assertEqual(request.stream_id, stream_id)
        self.assertEqual(dict(request.headers)[":method"], "GET")
        self.assertEqual(dict(request.headers)[":path"], "/hello")
        self.assertIsInstance(end, events.StreamEnded)
        self.assertIs(request.stream_ended, end)

        self.server.send_headers(stream_id, [(":status", "200")])
        self.server.send_data(stream_id, b"hello", end_stream=True)
        response, data, end = self.client.receive_data(self.server.data_to_send())
        self.assertIsInstance(response, events.ResponseReceived)
        self.assertEqual(dict(response.headers)[b":status"], b"200")
        self.assertIsInstance(data, events.DataReceived)
        self.assertEqual(data.data, b"hello")
        self.assertIsInstance(end, events.StreamEnded)
        self.assertIs(data.stream_ended, end)
        self.assertEqual(self.client.open_outbound_streams, 0)

    def test_post_with_trailers(self):
        stream_id = self.send_request("/upload", method="POST", end_stream=False)
        self.client.send_data(stream_id, b"abc")
        self.client.send_data(stream_id, b"def")
        self.client.send_headers(stream_id, [("x-count", "6")], end_stream=True)
        request, first, last, trailers, end = self.server.receive_data(self.client.data_to_send())
        self.assertEqual(dict(request.headers)[":method"], "POST")
        self.assertEqual(first.data + last.data, b"abcdef")
        self.assertIsNone(last.stream_ended)
        self.assertIsInstance(trailers, events.TrailersReceived)
        self.assertEqual(dict(trailers.headers), {"x-count": "6"})
        self.assertIs(trailers.stream_ended, end)

    def test_explicit_end_stream(self):
        stream_id = self.send_request(method="POST", end_stream=False)
        self.client.end_stream(stream_id)
        request, data, end = self.server.receive_data(self.client.data_to_send())
        self.assertIsNone(request.stream_ended)
        self.assertIsInstance(data, events.DataReceived)
        self.assertEqual(data.data, b"")
        self.assertIsInstance(end, events.StreamEnded)
        self.assertEqual(end.stream_id, stream_id)

    def test_interleaved_responses(self):
        first = self.send_request("/first")
        second = self.send_request("/second")
        self.assertEqual((first, second), (1, 3))
        self.server.receive_data(self.client.data_to_send())
        self.assertEqual(self.server.open_inbound_streams, 2)
        self.server.send_headers(first, [(":status", "200")])
        self.server.send_data(first, b"a")
        self.server.send_headers(second, [(":status", "200")])
        self.server.send_data(second, b"b", end_stream=True)
        self.server.send_data(first, b"c", end_stream=True)

        received = self.client.receive_data(self.server.data_to_send())
        chunks = [(e.stream_id, e.data) for e in received if isinstance(e, events.DataReceived)]
        ended = [e.stream_id for e in received if isinstance(e, events.StreamEnded)]
        self.assertEqual(chunks, [(first, b"a"), (second, b"b"), (first, b"c")])
        self.assertEqual(ended, [second, first])

    def test_settings_take_effect_on_ack(self):
        code = SettingCodes.MAX_CONCURRENT_STREAMS
        original = self.server.local_settings[code]
        self.server.update_settings({code: 5})
        changed, = self.client.receive_data(self.server.data_to_send())
        self.assertIsInstance(changed, events.RemoteSettingsChanged)
        self.assertEqual(changed.changed_settings[code].original_value, original)
        self.assertEqual(self.client.remote_settings[code], 5)
        self.assertEqual(self.server.local_settings[code], original)
        ack, = self.server.receive_data(self.client.data_to_send())
        self.assertIsInstance(ack, events.SettingsAcknowledged)
        self.assertEqual(ack.changed_settings[code].new_value, 5)
        self.assertEqual(self.server.local_settings[code], 5)

    def test_acknowledge_padded_data(self):
        self.set_initial_window(8)
        stream_id = self.send_request(method="POST", end_stream=False)
        self.client.send_data(stream_id, b"hello", pad_length=2)
        _, data = self.server.receive_data(self.client.data_to_send())
        self.assertEqual(data.data, b"hello")
        self.assertEqual(data.flow_controlled_length, 8)
        self.assertEqual(self.client.local_flow_control_window(stream_id), 0)
        self.assertEqual(self.server.remote_flow_control_window(stream_id), 0)

        self.server.acknowledge_received_data(data.flow_controlled_length, stream_id)
        update, = self.client.receive_data(self.server.data_to_send())
        self.assertIsInstance(update, events.WindowUpdated)
        self.assertEqual((update.stream_id, update.delta), (stream_id, 8))
        self.assertEqual(self.client.local_flow_control_window(stream_id), 8)

    def test_connection_and_stream_windows(self):
        stream_id = self.send_request(method="POST", end_stream=False)
        self.server.receive_data(self.client.data_to_send())
        initial = self.client.local_flow_control_window(stream_id)
        self.server.increment_flow_control_window(100, stream_id=stream_id)
        self.client.receive_data(self.server.data_to_send())
        # 流窗口已增大，连接窗口仍限制发送量。
        self.assertEqual(self.client.local_flow_control_window(stream_id), initial)
        self.server.increment_flow_control_window(50)
        update, = self.client.receive_data(self.server.data_to_send())
        self.assertEqual((update.stream_id, update.delta), (0, 50))
        self.assertEqual(self.client.local_flow_control_window(stream_id), initial + 50)

    def test_ping_and_automatic_ack(self):
        payload = b"abcdefgh"
        self.client.ping(payload)
        ping, = self.server.receive_data(self.client.data_to_send())
        self.assertIsInstance(ping, events.PingReceived)
        self.assertEqual(ping.ping_data, payload)
        ack, = self.client.receive_data(self.server.data_to_send())
        self.assertIsInstance(ack, events.PingAckReceived)
        self.assertEqual(ack.ping_data, payload)

    def test_partial_buffer_reads(self):
        self.send_request("/partial")
        prefix = self.client.data_to_send(amount=5)
        self.assertEqual(len(prefix), 5)
        self.assertEqual(self.server.receive_data(prefix), [])
        request, end = self.server.receive_data(self.client.data_to_send())
        self.assertEqual(dict(request.headers)[":path"], "/partial")
        self.assertIsInstance(end, events.StreamEnded)
        self.assertEqual(self.client.data_to_send(), b"")

    def test_empty_input_preserves_partial_frame(self):
        self.assertEqual(self.server.receive_data(b""), [])
        payload = b"\x00PING\r\n\xff"
        self.client.ping(payload)
        frame = self.client.data_to_send()
        self.assertEqual(self.server.receive_data(frame[:-1]), [])
        self.assertEqual(self.server.receive_data(b""), [])
        self.assertEqual(self.server.data_to_send(), b"")
        ping, = self.server.receive_data(frame[-1:])
        self.assertIsInstance(ping, events.PingReceived)
        self.assertEqual(ping.ping_data, payload)

    def test_receive_data_rejects_none(self):
        with self.assertRaises(TypeError):
            self.server.receive_data(None)

    def test_zero_and_none_buffer_limits(self):
        self.send_request("/buffer")
        self.assertEqual(self.client.data_to_send(amount=0), b"")
        request, end = self.server.receive_data(self.client.data_to_send(amount=None))
        self.assertEqual(dict(request.headers)[":path"], "/buffer")
        self.assertIsInstance(end, events.StreamEnded)
        self.assertEqual(self.client.data_to_send(), b"")

    def test_invalid_ping_payloads(self):
        for payload in (None, b"", b"1234567", b"123456789", "12345678"):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    self.client.ping(payload)
                self.assertEqual(self.client.data_to_send(), b"")

    def test_empty_request_headers(self):
        with self.assertRaises(ProtocolError):
            self.client.send_headers(1, [], end_stream=True)

    def test_empty_request_path(self):
        with self.assertRaises(ProtocolError):
            self.send_request(path="")

    def test_padding_length_boundaries(self):
        stream_id = self.send_request(method="POST", end_stream=False)
        self.server.receive_data(self.client.data_to_send())
        # pad_length=0 仍带有 1 字节的长度字段，None 则省略该字段。
        for padding, consumed in ((None, 1), (0, 2), (255, 257)):
            with self.subTest(padding=padding):
                before = self.client.local_flow_control_window(stream_id)
                self.client.send_data(stream_id, b"x", pad_length=padding)
                data, = self.server.receive_data(self.client.data_to_send())
                self.assertEqual(data.data, b"x")
                self.assertEqual(data.flow_controlled_length, consumed)
                self.assertEqual(self.client.local_flow_control_window(stream_id), before - consumed)

    def test_invalid_padding_lengths(self):
        stream_id = self.send_request(method="POST", end_stream=False)
        self.server.receive_data(self.client.data_to_send())
        for padding, error in ((-1, ValueError), (256, ValueError), ("1", TypeError)):
            with self.subTest(padding=padding):
                with self.assertRaises(error):
                    self.client.send_data(stream_id, b"x", pad_length=padding)
                self.assertEqual(self.client.data_to_send(), b"")

    def test_data_frame_size_limit(self):
        stream_id = self.send_request(method="POST", end_stream=False)
        payload = b"x" * self.client.max_outbound_frame_size
        self.client.send_data(stream_id, payload)
        _, data = self.server.receive_data(self.client.data_to_send())
        self.assertEqual(data.data, payload)
        with self.assertRaises(FrameTooLargeError):
            self.client.send_data(stream_id, payload + b"x")

    def test_empty_end_stream_at_zero_window(self):
        self.set_initial_window(0)
        stream_id = self.send_request(method="POST", end_stream=False)
        self.assertEqual(self.client.local_flow_control_window(stream_id), 0)
        self.client.send_data(stream_id, b"", end_stream=True)
        _, data, end = self.server.receive_data(self.client.data_to_send())
        self.assertEqual(data.flow_controlled_length, 0)
        self.assertIsInstance(end, events.StreamEnded)
        self.assertIs(data.stream_ended, end)

    def test_nonempty_data_at_zero_window(self):
        self.set_initial_window(0)
        stream_id = self.send_request(method="POST", end_stream=False)
        with self.assertRaises(FlowControlError):
            self.client.send_data(stream_id, b"x")

    def test_invalid_window_increments(self):
        for increment in (-1, 0, 2**31):
            with self.subTest(increment=increment):
                with self.assertRaises(ValueError):
                    self.server.increment_flow_control_window(increment)
                self.assertEqual(self.server.data_to_send(), b"")

    def test_reset_only_cancels_one_stream(self):
        cancelled = self.send_request("/cancel")
        active = self.send_request("/keep")
        self.server.receive_data(self.client.data_to_send())
        self.client.reset_stream(cancelled, error_code=ErrorCodes.CANCEL)
        reset, = self.server.receive_data(self.client.data_to_send())
        self.assertIsInstance(reset, events.StreamReset)
        self.assertEqual((reset.stream_id, reset.error_code), (cancelled, ErrorCodes.CANCEL))
        self.assertTrue(reset.remote_reset)
        self.assertEqual(self.server.open_inbound_streams, 1)
        self.server.send_headers(active, [(":status", "204")], end_stream=True)
        response, end = self.client.receive_data(self.server.data_to_send())
        self.assertEqual(response.stream_id, active)
        self.assertEqual(end.stream_id, active)

    def test_graceful_shutdown(self):
        stream_id = self.send_request()
        self.server.receive_data(self.client.data_to_send())
        self.server.close_connection(error_code=ErrorCodes.NO_ERROR)
        closed, = self.client.receive_data(self.server.data_to_send())
        self.assertIsInstance(closed, events.ConnectionTerminated)
        self.assertEqual(closed.error_code, ErrorCodes.NO_ERROR)
        self.assertEqual(closed.last_stream_id, stream_id)
        self.assertTrue(self.client.is_in_graceful_shutdown)


class ConnectionErrorTests(ConnectionTestCase):
    """每个用例使用独立的连接，避免复用发生协议错误的连接。"""

    def test_data_on_unknown_stream(self):
        with self.assertRaises(NoSuchStreamError) as raised:
            self.client.send_data(1, b"hello")
        # 已关闭的流也属于 NoSuchStreamError，但这里的流从未打开。
        self.assertNotIsInstance(raised.exception, StreamClosedError)
        self.assertEqual(raised.exception.stream_id, 1)

    def test_data_after_reset(self):
        stream_id = self.send_request(method="POST", end_stream=False)
        self.client.reset_stream(stream_id, ErrorCodes.CANCEL)
        with self.assertRaises(StreamClosedError) as raised:
            self.client.send_data(stream_id, b"late")
        self.assertEqual(raised.exception.stream_id, stream_id)
        self.assertEqual(raised.exception.error_code, ErrorCodes.STREAM_CLOSED)

    def test_duplicate_reset_is_ignored(self):
        stream_id = self.send_request()
        self.server.receive_data(self.client.data_to_send())
        self.client.reset_stream(stream_id, ErrorCodes.CANCEL)
        reset_bytes = self.client.data_to_send()
        reset, = self.server.receive_data(reset_bytes)
        self.assertIsInstance(reset, events.StreamReset)
        self.assertEqual(self.server.receive_data(reset_bytes), [])
        self.assertEqual(self.server.data_to_send(), b"")

    def test_concurrent_stream_limit_exceeded(self):
        self.server.update_settings({SettingCodes.MAX_CONCURRENT_STREAMS: 1})
        self.client.receive_data(self.server.data_to_send())
        self.send_request("/first")
        self.server.receive_data(self.client.data_to_send())
        with self.assertRaises(TooManyStreamsError):
            self.send_request("/second")

    def test_new_request_after_goaway(self):
        self.server.close_connection()
        self.client.receive_data(self.server.data_to_send())
        self.assertTrue(self.client.is_in_graceful_shutdown)
        with self.assertRaisesRegex(ProtocolError, "GOAWAY"):
            self.send_request()

    def test_unsolicited_server_response(self):
        with self.assertRaises(ProtocolError):
            self.server.send_headers(2, [(":status", "200")], end_stream=True)

    def test_pseudo_header_after_regular_header(self):
        stream_id = self.send_request()
        self.server.receive_data(self.client.data_to_send())
        headers = [("content-type", "text/plain"), (":status", "200")]
        with self.assertRaisesRegex(ProtocolError, "pseudo-header field out of sequence"):
            self.server.send_headers(stream_id, headers)

    def test_trailers_without_end_stream(self):
        stream_id = self.send_request(method="POST", end_stream=False)
        self.client.send_data(stream_id, b"abc")
        with self.assertRaisesRegex(ProtocolError, "END_STREAM"):
            self.client.send_headers(stream_id, [("x-count", "3")], end_stream=False)

    def test_short_response_body_triggers_goaway(self):
        stream_id = self.send_request()
        self.server.receive_data(self.client.data_to_send())
        self.server.send_headers(stream_id, [(":status", "200"), ("content-length", "5")])
        self.server.send_data(stream_id, b"abc", end_stream=True)
        with self.assertRaises(InvalidBodyLengthError) as raised:
            self.client.receive_data(self.server.data_to_send())
        self.assertEqual(raised.exception.expected_length, 5)
        self.assertEqual(raised.exception.actual_length, 3)

        # 取出 h2 在接收失败时准备的 GOAWAY，核对对端观察到的错误码。
        closed, = self.server.receive_data(self.client.data_to_send())
        self.assertIsInstance(closed, events.ConnectionTerminated)
        self.assertEqual(closed.error_code, ErrorCodes.PROTOCOL_ERROR)

    def test_invalid_data_acknowledgements(self):
        stream_id = self.send_request(method="POST", end_stream=False)
        self.server.receive_data(self.client.data_to_send())
        for size, target in ((-1, stream_id), (1, 0), (1, -1)):
            with self.subTest(size=size, stream_id=target):
                with self.assertRaises(ValueError):
                    self.server.acknowledge_received_data(size, target)
                self.assertEqual(self.server.data_to_send(), b"")

    def test_invalid_push_setting(self):
        with self.assertRaises(InvalidSettingsValueError) as raised:
            self.client.update_settings({SettingCodes.ENABLE_PUSH: 2})
        self.assertEqual(raised.exception.error_code, ErrorCodes.PROTOCOL_ERROR)
        self.assertEqual(self.client.data_to_send(), b"")


class ConfigurationErrorTests(unittest.TestCase):
    def test_invalid_configuration_values(self):
        for options in (
            {"client_side": "false"},
            {"header_encoding": True},
            {"max_concurrent_connect_streams": False},
            {"validate_inbound_headers": 1},
        ):
            with self.subTest(options=options):
                with self.assertRaises(ValueError):
                    H2Configuration(**options)


class SettingsBoundaryTests(unittest.TestCase):
    def test_setting_limits_and_error_codes(self):
        limits = (
            (SettingCodes.INITIAL_WINDOW_SIZE, 0, 2**31 - 1, ErrorCodes.FLOW_CONTROL_ERROR),
            (SettingCodes.MAX_FRAME_SIZE, 2**14, 2**24 - 1, ErrorCodes.PROTOCOL_ERROR),
        )
        for code, minimum, maximum, error_code in limits:
            for value in (minimum, maximum):
                with self.subTest(code=code, value=value):
                    settings = Settings(initial_values={code: value})
                    self.assertEqual(settings[code], value)
            for value in (minimum - 1, maximum + 1):
                with self.subTest(code=code, value=value):
                    with self.assertRaises(InvalidSettingsValueError) as raised:
                        Settings(initial_values={code: value})
                    self.assertEqual(raised.exception.error_code, error_code)


class ComposeExampleTests(unittest.TestCase):
    def setUp(self):
        # ex05 的 main() 只打印结果。保留真实的协议处理，同时收集双方收到的事件。
        received = []
        receive_data = H2Connection.receive_data

        def record_events(connection, data):
            batch = receive_data(connection, data)
            received.extend(batch)
            return batch

        output = StringIO()
        with patch.object(H2Connection, "receive_data", record_events), redirect_stdout(output):
            ex05_compose.main()

        self.output = output.getvalue()
        self.request, = (event for event in received if isinstance(event, events.RequestReceived))
        self.response, = (event for event in received if isinstance(event, events.ResponseReceived))
        self.chunks = [event for event in received if isinstance(event, events.DataReceived)]
        self.body = b"".join(chunk.data for chunk in self.chunks)

    def test_gzip_headers_and_compressed_length(self):
        request = dict(self.request.headers)
        self.assertEqual((request[":method"], request[":path"]), ("GET", "/hourly"))
        self.assertEqual(request["accept-encoding"], "gzip")
        self.assertEqual(self.response.stream_id, self.request.stream_id)
        response = dict(self.response.headers)
        self.assertEqual(response[":status"], "200")
        self.assertEqual(response["content-type"], "application/json")
        self.assertEqual(response["content-encoding"], "gzip")
        self.assertEqual(int(response["content-length"]), len(self.body))

    def test_gzip_json_across_data_frames(self):
        self.assertGreater(len(self.chunks), 1)
        for chunk in self.chunks:
            self.assertEqual(chunk.stream_id, self.request.stream_id)
            self.assertTrue(0 < len(chunk.data) <= 64)
        self.assertTrue(all(chunk.stream_ended is None for chunk in self.chunks[:-1]))
        self.assertIsInstance(self.chunks[-1].stream_ended, events.StreamEnded)

        readings = json.loads(gzip.decompress(self.body))
        self.assertEqual([row["hour"] for row in readings], list(range(24)))
        self.assertEqual(readings[0]["temperature_c"], 18.0)
        self.assertEqual(readings[12]["temperature_c"], 24.0)

    def test_temperature_report(self):
        raw = gzip.decompress(self.body)
        self.assertIn(f"JSON 正文 {len(raw)} 字节，gzip 压缩后 {len(self.body)} 字节", self.output)
        self.assertIn(f"{len(self.chunks)} 个 DATA 帧还原了 24 条模拟气温记录", self.output)
        self.assertIn("日均气温 21.0 °C，最低 18.0 °C，最高 24.0 °C", self.output)


class CookieOptionsExampleTests(unittest.TestCase):
    def test_split_and_normalize_combinations(self):
        combined = ["layout=grid; theme=light; page=2"]
        separate = ["layout=grid", "theme=light", "page=2"]
        for split, normalize, expected in (
            (False, False, combined),
            (False, True, combined),
            (True, False, separate),
            (True, True, combined),
        ):
            with self.subTest(split=split, normalize=normalize):
                values = ex06_options.receive_cookies(split=split, normalize=normalize)
                self.assertEqual(values, expected)

    def test_cookie_values_survive_split_and_merge(self):
        cookie = "filter=a=b; label=; page=3"
        with patch.object(ex06_options, "COOKIE", cookie):
            parts = ex06_options.receive_cookies(split=True, normalize=False)
            merged = ex06_options.receive_cookies(split=True, normalize=True)
        self.assertEqual(parts, ["filter=a=b", "label=", "page=3"])
        self.assertEqual(merged, [cookie])


class UnicodeTransferTests(ConnectionTestCase):
    def test_encoded_paths_and_utf8_headers(self):
        for path, topic in (
            ("/问候", "春天"),
            ("/café", "été"),
            ("/表情/🌱", "幼苗🌱"),
            ("/第 1 页/100%", "进度 100%"),
        ):
            with self.subTest(path=path, topic=topic):
                stream_id = self.client.get_next_available_stream_id()
                self.client.send_headers(stream_id, [
                    (":method", "GET"),
                    (":scheme", "https"),
                    (":authority", "example.test"),
                    (":path", quote(path)),
                    ("x-topic", topic),
                ], end_stream=True)
                request, end = self.server.receive_data(self.client.data_to_send())
                self.assertIsInstance(request, events.RequestReceived)
                self.assertEqual(end.stream_id, stream_id)
                headers = dict(request.headers)
                self.assertEqual(headers[":path"], quote(path))
                self.assertEqual(unquote(headers[":path"]), path)
                self.assertEqual(headers["x-topic"], topic)
                self.server.send_headers(stream_id, [(":status", "204")], end_stream=True)
                self.client.receive_data(self.server.data_to_send())

    def test_utf8_body_at_every_byte_split(self):
        # 枚举每个字节边界，包括空帧、完整字符边界和多字节字符内部。
        for text in ("", "A", "é", "春", "🌱", "你好，春天！🌱"):
            body = text.encode("utf-8")
            for split in range(len(body) + 1):
                with self.subTest(text=text, split=split):
                    stream_id = self.send_request()
                    self.server.receive_data(self.client.data_to_send())
                    self.server.send_headers(stream_id, [
                        (":status", "200"),
                        ("content-length", str(len(body))),
                    ])
                    self.server.send_data(stream_id, body[:split])
                    self.server.send_data(stream_id, body[split:], end_stream=True)

                    _, first, last, end = self.client.receive_data(self.server.data_to_send())
                    self.assertEqual((first.data, last.data), (body[:split], body[split:]))
                    self.assertEqual(first.flow_controlled_length, split)
                    self.assertEqual(last.flow_controlled_length, len(body) - split)
                    self.assertIsNone(first.stream_ended)
                    self.assertIsInstance(end, events.StreamEnded)
                    self.assertIs(last.stream_ended, end)
                    self.assertEqual(end.stream_id, stream_id)

                    decoder = codecs.getincrementaldecoder("utf-8")()
                    prefix = decoder.decode(first.data)
                    suffix = decoder.decode(last.data, final=True)
                    self.assertEqual(prefix + suffix, text)


if __name__ == "__main__":
    unittest.main()
