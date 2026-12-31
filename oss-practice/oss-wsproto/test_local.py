"""wsproto 基本用法和核心 API 的离线测试。"""

import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

# 固定使用本仓库的 wsproto，缺少 h11 时使用相邻的本地源码。
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
if (ROOT.parent / "oss-h11" / "h11").is_dir():
    sys.path.append(str(ROOT.parent / "oss-h11"))

from examples_local import ex05_compose, ex06_options
from wsproto import Connection, ConnectionType, WSConnection
from wsproto.connection import ConnectionState
from wsproto.events import (
    AcceptConnection,
    BytesMessage,
    CloseConnection,
    Ping,
    Pong,
    RejectConnection,
    RejectData,
    Request,
    TextMessage,
)
from wsproto.extensions import PerMessageDeflate
from wsproto.frame_protocol import CloseReason
from wsproto.utilities import LocalProtocolError, RemoteProtocolError


class WSConnectionTests(unittest.TestCase):
    def setUp(self):
        self.client = WSConnection(ConnectionType.CLIENT)
        self.server = WSConnection(ConnectionType.SERVER)

    def test_handshake_and_text(self):
        self.assertEqual(self.client.state, ConnectionState.CONNECTING)
        self.assertEqual(self.server.state, ConnectionState.CONNECTING)
        request = Request(host="example.test", target="/chat", subprotocols=["chat"])
        self.server.receive_data(self.client.send(request))
        (received,) = self.server.events()
        self.assertIsInstance(received, Request)
        self.assertEqual(received.host, request.host)
        self.assertEqual(received.target, request.target)
        self.assertEqual(received.subprotocols, ["chat"])

        accept = AcceptConnection(subprotocol="chat")
        self.client.receive_data(self.server.send(accept))
        self.assertEqual(list(self.client.events()), [accept])
        self.assertEqual(self.client.state, ConnectionState.OPEN)
        self.assertEqual(self.server.state, ConnectionState.OPEN)

        message = TextMessage(data="你好，wsproto！")
        self.server.receive_data(self.client.send(message))
        self.assertEqual(list(self.server.events()), [message])
        self.assertEqual(list(self.server.events()), [])

    def test_reject_with_body(self):
        request = Request(host="example.test", target="/missing")
        self.server.receive_data(self.client.send(request))
        (received,) = self.server.events()
        self.assertIsInstance(received, Request)
        reject = RejectConnection(
            status_code=404, headers=[(b"content-length", b"7")], has_body=True
        )
        self.client.receive_data(self.server.send(reject))
        self.assertEqual(list(self.client.events()), [reject])
        self.assertEqual(self.client.state, ConnectionState.REJECTING)
        self.client.receive_data(self.server.send(RejectData(data=b"missing")))
        chunks = list(self.client.events())
        self.assertIsInstance(chunks[-1], RejectData)
        self.assertTrue(chunks[-1].body_finished)
        self.assertEqual(b"".join(chunk.data for chunk in chunks), b"missing")
        self.assertEqual(self.client.state, ConnectionState.CLOSED)
        self.assertEqual(self.server.state, ConnectionState.CLOSED)

    def test_cannot_send_text_before_handshake(self):
        with self.assertRaises(LocalProtocolError):
            self.client.send(TextMessage(data="hello"))

    def test_non_get_handshake_suggests_bad_request(self):
        with self.assertRaises(RemoteProtocolError) as error:
            self.server.receive_data(b"POST /chat HTTP/1.1\r\nHost: example.test\r\n\r\n")
        self.assertEqual(error.exception.event_hint, RejectConnection(status_code=400))
        self.assertEqual(list(self.server.events()), [])

    def test_unsupported_websocket_version(self):
        request = self.client.send(Request(host="example.test", target="/chat"))
        request = request.replace(b"Sec-WebSocket-Version: 13", b"Sec-WebSocket-Version: 12")
        with self.assertRaises(RemoteProtocolError) as error:
            self.server.receive_data(request)
        hint = error.exception.event_hint
        self.assertIsInstance(hint, RejectConnection)
        self.assertEqual(hint.status_code, 426)
        self.assertIn((b"Sec-WebSocket-Version", b"13"), hint.headers)

    def test_cannot_accept_unoffered_subprotocol(self):
        request = Request(host="example.test", target="/chat", subprotocols=["chat"])
        self.server.receive_data(self.client.send(request))
        (received,) = self.server.events()
        self.assertEqual(received.subprotocols, ["chat"])
        with self.assertRaises(LocalProtocolError):
            self.server.send(AcceptConnection(subprotocol="other"))
        self.assertEqual(self.server.state, ConnectionState.CONNECTING)

    def test_cannot_send_reject_body_before_rejection(self):
        with self.assertRaises(LocalProtocolError):
            self.server.send(RejectData(data=b"missing"))


class ConnectionTests(unittest.TestCase):
    def setUp(self):
        # Connection 直接从握手已完成的状态开始。
        self.client = Connection(ConnectionType.CLIENT)
        self.server = Connection(ConnectionType.SERVER)

    def test_binary_message(self):
        message = BytesMessage(data=b"\x00\xff\x80")
        self.client.receive_data(self.server.send(message))
        self.assertEqual(list(self.client.events()), [message])

    def test_binary_payload_length_boundaries(self):
        # 无掩码帧的帧头随载荷长度从 2 字节增至 4 或 10 字节。
        for size, header_size in [(0, 2), (125, 2), (126, 4), (65535, 4), (65536, 10)]:
            with self.subTest(size=size):
                message = BytesMessage(data=b"x" * size)
                wire = self.server.send(message)
                self.assertEqual(len(wire), header_size + size)
                self.client.receive_data(wire)
                self.assertEqual(list(self.client.events()), [message])

    def test_empty_input_and_empty_text(self):
        self.client.receive_data(b"")
        self.assertEqual(list(self.client.events()), [])
        self.assertEqual(self.client.state, ConnectionState.OPEN)
        self.client.receive_data(self.server.send(TextMessage(data="")))
        self.assertEqual(list(self.client.events()), [TextMessage(data="")])

    def test_fragmented_text_across_reads(self):
        first = self.server.send(TextMessage(data="A你", message_finished=False))
        last = self.server.send(TextMessage(data="好"))
        # 在“你”的 UTF-8 字节中间切开第一帧。
        self.client.receive_data(first[:-1])
        partial = TextMessage(data="A", frame_finished=False, message_finished=False)
        self.assertEqual(list(self.client.events()), [partial])
        self.client.receive_data(first[-1:] + last)
        self.assertEqual(
            list(self.client.events()),
            [TextMessage(data="你", message_finished=False), TextMessage(data="好")],
        )

    def test_empty_final_fragment(self):
        first = TextMessage(data="开始", message_finished=False)
        last = TextMessage(data="")
        following = BytesMessage(data=b"next")
        for event in (first, last, following):
            self.client.receive_data(self.server.send(event))
        self.assertEqual(list(self.client.events()), [first, last, following])

    def test_cannot_switch_fragment_type(self):
        first = TextMessage(data="开始", message_finished=False)
        self.client.receive_data(self.server.send(first))
        with self.assertRaises(TypeError):
            self.server.send(BytesMessage(data=b"wrong type"))
        # 拒绝错误类型后，原消息仍可用文本分片结束。
        last = TextMessage(data="结束")
        self.client.receive_data(self.server.send(last))
        self.assertEqual(list(self.client.events()), [first, last])

    def test_unexpected_continuation_returns_protocol_error(self):
        # 没有正在接收的分片消息，却收到了空的后续帧。
        self.client.receive_data(b"\x80\x00")
        (close,) = self.client.events()
        self.assertIsInstance(close, CloseConnection)
        self.assertEqual(close.code, CloseReason.PROTOCOL_ERROR)

    def test_invalid_utf8_returns_payload_error(self):
        # 文本帧中唯一的载荷字节 0xff 不是合法的 UTF-8。
        self.client.receive_data(b"\x81\x01\xff")
        (close,) = self.client.events()
        self.assertIsInstance(close, CloseConnection)
        self.assertEqual(close.code, CloseReason.INVALID_FRAME_PAYLOAD_DATA)

    def test_empty_ping_pong(self):
        self.client.receive_data(self.server.send(Ping()))
        (ping,) = self.client.events()
        self.assertEqual(ping, Ping(payload=b""))
        self.server.receive_data(self.client.send(ping.response()))
        self.assertEqual(list(self.server.events()), [Pong(payload=b"")])

    def test_ping_pong_at_payload_limit(self):
        payload = b"x" * 125
        self.client.receive_data(self.server.send(Ping(payload=payload)))
        (ping,) = self.client.events()
        self.assertEqual(ping, Ping(payload=payload))
        self.server.receive_data(self.client.send(ping.response()))
        self.assertEqual(list(self.server.events()), [Pong(payload=payload)])

    def test_oversized_ping(self):
        with self.assertRaises(ValueError):
            self.server.send(Ping(payload=b"x" * 126))

    def test_close_handshake(self):
        close = CloseConnection(code=CloseReason.NORMAL_CLOSURE, reason="完成")
        self.server.receive_data(self.client.send(close))
        self.assertEqual(self.client.state, ConnectionState.LOCAL_CLOSING)
        self.assertEqual(self.server.state, ConnectionState.OPEN)
        (received,) = self.server.events()
        self.assertEqual(received, close)
        self.assertEqual(self.server.state, ConnectionState.REMOTE_CLOSING)
        self.client.receive_data(self.server.send(received.response()))
        self.assertEqual(list(self.client.events()), [close])
        self.assertEqual(self.server.state, ConnectionState.CLOSED)
        self.assertEqual(self.client.state, ConnectionState.CLOSED)

    def test_close_without_reason(self):
        close = CloseConnection(code=CloseReason.NORMAL_CLOSURE, reason=None)
        self.client.receive_data(self.server.send(close))
        self.assertEqual(list(self.client.events()), [CloseConnection(code=1000, reason="")])

    def test_close_reason_utf8_byte_limit(self):
        # 关闭码占 2 字节，剩余 123 字节必须以完整的 UTF-8 字符结束。
        for prefix_size in (120, 121):
            with self.subTest(prefix_size=prefix_size):
                server = Connection(ConnectionType.SERVER)
                client = Connection(ConnectionType.CLIENT)
                prefix = "x" * prefix_size
                reason = prefix + "好"
                expected = reason if prefix_size == 120 else prefix
                client.receive_data(server.send(CloseConnection(code=1000, reason=reason)))
                self.assertEqual(
                    list(client.events()), [CloseConnection(code=1000, reason=expected)]
                )

    def test_transport_disconnected(self):
        self.client.receive_data(None)
        abnormal = CloseConnection(code=CloseReason.ABNORMAL_CLOSURE)
        self.assertEqual(list(self.client.events()), [abnormal])
        self.assertEqual(self.client.state, ConnectionState.CLOSED)

    def test_eof_while_waiting_for_close_reply(self):
        self.client.send(CloseConnection(code=CloseReason.NORMAL_CLOSURE))
        self.assertEqual(self.client.state, ConnectionState.LOCAL_CLOSING)
        self.client.receive_data(None)
        self.assertEqual(
            list(self.client.events()), [CloseConnection(code=CloseReason.ABNORMAL_CLOSURE)]
        )
        self.assertEqual(self.client.state, ConnectionState.CLOSED)

    def test_no_io_after_eof(self):
        self.client.receive_data(None)
        with self.assertRaises(LocalProtocolError):
            self.client.receive_data(b"")
        with self.assertRaises(LocalProtocolError):
            self.client.send(TextMessage(data=""))


class UnicodeSplitTests(unittest.TestCase):
    @staticmethod
    def split_cases():
        # 遍历 2、3、4 字节 UTF-8 字符内部的每个切分位置。
        for char in ("é", "中", "🚀"):
            data = char.encode("utf-8")
            for cut in range(1, len(data)):
                yield char, data[:cut], data[cut:]

    def test_character_split_across_reads(self):
        for char, prefix, suffix in self.split_cases():
            with self.subTest(char=char, cut=len(prefix)):
                client = Connection(ConnectionType.CLIENT)
                server = Connection(ConnectionType.SERVER)
                frame = server.send(TextMessage(data=char))
                split_at = len(frame) - len(suffix)
                client.receive_data(frame[:split_at])
                partial = TextMessage(data="", frame_finished=False, message_finished=False)
                self.assertEqual(list(client.events()), [partial])
                client.receive_data(frame[split_at:])
                self.assertEqual(list(client.events()), [TextMessage(data=char)])

    def test_character_split_across_frames(self):
        for char, prefix, suffix in self.split_cases():
            with self.subTest(char=char, cut=len(prefix)):
                client = Connection(ConnectionType.CLIENT)
                # 首帧结束时字符尚未完整，末尾续帧补齐剩余字节。
                client.receive_data(bytes([0x01, len(prefix)]) + prefix)
                partial = TextMessage(data="", frame_finished=True, message_finished=False)
                self.assertEqual(list(client.events()), [partial])
                client.receive_data(bytes([0x80, len(suffix)]) + suffix)
                self.assertEqual(list(client.events()), [TextMessage(data=char)])

    def test_message_ends_mid_character(self):
        for char, prefix, _ in self.split_cases():
            with self.subTest(char=char, cut=len(prefix)):
                client = Connection(ConnectionType.CLIENT)
                # FIN 已置位，消息结束时仍缺字节，应报告无效载荷。
                client.receive_data(bytes([0x81, len(prefix)]) + prefix)
                (close,) = client.events()
                self.assertIsInstance(close, CloseConnection)
                self.assertEqual(close.code, CloseReason.INVALID_FRAME_PAYLOAD_DATA)


class ComposeExampleTests(unittest.TestCase):
    def setUp(self):
        with redirect_stdout(io.StringIO()) as output:
            ex05_compose.main()
        self.lines = output.getvalue().splitlines()

    def test_csv_preserves_commas_and_embedded_newlines(self):
        self.assertEqual(
            self.lines[:-1],
            [
                "PEN-01 库存 12 备注 '蓝色, 0.5 mm'",
                "BOOK-02 库存 8 备注 '方格本\\n第二层'",
            ],
        )

    def test_csv_inventory_total(self):
        self.assertEqual(self.lines[-1], "共 2 种商品，库存合计 20 件")


class CompressionExampleTests(unittest.TestCase):
    def run_comparison(self, no_takeover):
        text = "仓库 B 区，温度 20°C，湿度 50%，设备运行正常。"
        extensions = []
        frames = []

        # 保留真实握手和编解码，只记录示例使用的扩展和发送的文本帧。
        class RecordingConnection(WSConnection):
            def send(self, event):
                data = super().send(event)
                if isinstance(event, (Request, AcceptConnection)):
                    extensions.extend(event.extensions)
                elif isinstance(event, TextMessage):
                    frames.append(data)
                return data

        with patch.object(ex06_options, "WSConnection", RecordingConnection):
            with redirect_stdout(io.StringIO()) as output:
                ex06_options.compare_frames(text, no_takeover=no_takeover)

        self.assertEqual(len(extensions), 2)
        self.assertIsNot(extensions[0], extensions[1])
        for extension in extensions:
            self.assertIsInstance(extension, PerMessageDeflate)
            self.assertTrue(extension.enabled())
            self.assertEqual(extension.server_max_window_bits, 12)
            self.assertEqual(extension.server_no_context_takeover, no_takeover)

        self.assertEqual(len(frames), 2)
        sizes = [len(frame) for frame in frames]
        self.assertIn(str(sizes), output.getvalue())
        return sizes

    def test_reusing_context_reduces_repeated_message_size(self):
        first, second = self.run_comparison(no_takeover=False)
        self.assertLess(second, first)

    def test_resetting_context_keeps_repeated_message_size(self):
        first, second = self.run_comparison(no_takeover=True)
        self.assertEqual(second, first)


if __name__ == "__main__":
    unittest.main()
