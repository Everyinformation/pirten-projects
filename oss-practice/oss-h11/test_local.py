"""在项目根目录运行 python3 -B -m unittest -v test_local。"""

import codecs
import gzip
import unittest
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from urllib.parse import quote, unquote

import h11
from examples_local import ex05_compose, ex06_options


class TestH11(unittest.TestCase):
    def setUp(self) -> None:
        self.client = h11.Connection(h11.CLIENT)
        self.server = h11.Connection(h11.SERVER)

    def test_initial_roles_and_states(self) -> None:
        self.assertIs(self.client.our_role, h11.CLIENT)
        self.assertIs(self.server.our_role, h11.SERVER)
        self.assertIs(self.client.their_role, self.server.our_role)
        self.assertIs(self.server.their_role, self.client.our_role)
        for conn in (self.client, self.server):
            self.assertEqual(conn.states, {h11.CLIENT: h11.IDLE, h11.SERVER: h11.IDLE})
            self.assertIs(conn.next_event(), h11.NEED_DATA)

    def test_request_header_normalization(self) -> None:
        request = h11.Request(method="GET", target="/", headers=[("Host", "app.test")])
        self.assertEqual(request.method, b"GET")
        self.assertEqual(request.target, b"/")
        self.assertEqual(request.http_version, b"1.1")
        self.assertEqual(list(request.headers), [(b"host", b"app.test")])
        self.assertEqual(request.headers.raw_items(), [(b"Host", b"app.test")])

    def test_get_response_round_trip(self) -> None:
        request = h11.Request(
            method="GET", target="/ok", headers=[("Host", "app.test")]
        )
        wire = self.client.send(request) + self.client.send(h11.EndOfMessage())
        self.assertEqual(wire, b"GET /ok HTTP/1.1\r\nHost: app.test\r\n\r\n")
        self.server.receive_data(wire)
        self.assertEqual(self.server.next_event(), request)
        self.assertEqual(self.server.next_event(), h11.EndOfMessage())
        self.assertIs(self.server.our_state, h11.SEND_RESPONSE)

        response = h11.Response(
            status_code=200, reason="OK", headers=[("Content-Length", "2")]
        )
        wire = (
            self.server.send(response)
            + self.server.send(h11.Data(data=b"ok"))
            + self.server.send(h11.EndOfMessage())
        )
        self.assertEqual(wire, b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok")
        self.client.receive_data(wire)
        self.assertEqual(self.client.next_event(), response)
        self.assertEqual(self.client.next_event(), h11.Data(data=b"ok"))
        self.assertEqual(self.client.next_event(), h11.EndOfMessage())
        for conn in (self.client, self.server):
            self.assertEqual(conn.states, {h11.CLIENT: h11.DONE, h11.SERVER: h11.DONE})

    def test_incremental_request(self) -> None:
        self.server.receive_data(b"POST / HTTP/1.1\r\nHost: app.test\r\nContent-Len")
        self.assertIs(self.server.next_event(), h11.NEED_DATA)
        self.server.receive_data(b"gth: 5\r\n\r\nhe")
        self.assertIsInstance(self.server.next_event(), h11.Request)
        self.assertEqual(self.server.next_event(), h11.Data(data=b"he"))
        self.assertIs(self.server.next_event(), h11.NEED_DATA)
        self.server.receive_data(b"llo")
        self.assertEqual(self.server.next_event(), h11.Data(data=b"llo"))
        self.assertEqual(self.server.next_event(), h11.EndOfMessage())

    def test_chunked_post_with_trailers(self) -> None:
        request = h11.Request(
            method="POST",
            target="/upload",
            headers=[
                ("Host", "app.test"),
                ("Transfer-Encoding", "chunked"),
                ("Trailer", "X-Size"),
            ],
        )
        end = h11.EndOfMessage(headers=[("X-Size", "3")])
        head = self.client.send(request)
        body = self.client.send(h11.Data(data=b"abc")) + self.client.send(end)
        self.assertEqual(body, b"3\r\nabc\r\n0\r\nX-Size: 3\r\n\r\n")
        self.server.receive_data(head + body)
        self.assertEqual(self.server.next_event(), request)
        self.assertEqual(
            self.server.next_event(),
            h11.Data(data=b"abc", chunk_start=True, chunk_end=True),
        )
        self.assertEqual(self.server.next_event(), end)

    def test_expect_100_continue(self) -> None:
        request = h11.Request(
            method="POST",
            target="/",
            headers=[
                ("Host", "app.test"),
                ("Expect", "100-continue"),
                ("Content-Length", "1"),
            ],
        )
        self.server.receive_data(self.client.send(request))
        self.assertEqual(self.server.next_event(), request)
        self.assertTrue(self.server.they_are_waiting_for_100_continue)
        info = h11.InformationalResponse(status_code=100, headers=[])
        self.client.receive_data(self.server.send(info))
        self.assertEqual(self.client.next_event(), info)
        self.assertFalse(self.client.client_is_waiting_for_100_continue)
        self.assertIs(self.server.our_state, h11.SEND_RESPONSE)

    def test_pipelined_requests_resume_after_next_cycle(self) -> None:
        first = b"GET /one HTTP/1.1\r\nHost: app.test\r\n\r\n"
        second = b"GET /two HTTP/1.1\r\nHost: app.test\r\n\r\n"
        self.server.receive_data(first + second)
        headers = [("Host", "app.test")]
        self.assertEqual(
            self.server.next_event(),
            h11.Request(method="GET", target="/one", headers=headers),
        )
        self.assertEqual(self.server.next_event(), h11.EndOfMessage())
        self.assertIs(self.server.next_event(), h11.PAUSED)
        self.assertEqual(self.server.trailing_data, (second, False))

        self.server.send(h11.Response(status_code=204, headers=[]))
        self.server.send(h11.EndOfMessage())
        self.server.start_next_cycle()
        self.assertIs(self.server.our_state, h11.IDLE)
        self.assertEqual(
            self.server.next_event(),
            h11.Request(method="GET", target="/two", headers=headers),
        )
        self.assertEqual(self.server.next_event(), h11.EndOfMessage())

    def test_connection_closed(self) -> None:
        self.assertIsNone(self.client.send(h11.ConnectionClosed()))
        self.assertIs(self.client.our_state, h11.CLOSED)
        self.server.receive_data(b"")
        self.assertEqual(self.server.next_event(), h11.ConnectionClosed())
        self.assertIs(self.server.their_state, h11.CLOSED)

    def test_data_before_request_is_local_error(self) -> None:
        with self.assertRaises(h11.LocalProtocolError):
            self.client.send(h11.Data(data=b"early"))
        self.assertIs(self.client.our_state, h11.ERROR)

    def test_missing_host_is_remote_error(self) -> None:
        self.server.receive_data(b"GET / HTTP/1.1\r\n\r\n")
        with self.assertRaises(h11.RemoteProtocolError):
            self.server.next_event()
        self.assertIs(self.server.their_state, h11.ERROR)


class TestH11Boundaries(unittest.TestCase):
    def test_none_and_empty_trailers(self) -> None:
        end = h11.EndOfMessage(headers=None)
        self.assertEqual(list(end.headers), [])
        self.assertEqual(end, h11.EndOfMessage(headers=[]))
        self.assertEqual(end, h11.EndOfMessage())

    def test_empty_request_method_or_target(self) -> None:
        for method, target in [("", "/"), ("GET", "")]:
            with self.subTest(method=method, target=target):
                with self.assertRaises(h11.LocalProtocolError):
                    h11.Request(
                        method=method, target=target, headers=[("Host", "app.test")]
                    )

    def test_zero_content_length(self) -> None:
        server = h11.Connection(h11.SERVER)
        server.receive_data(
            b"POST / HTTP/1.1\r\nHost: app.test\r\nContent-Length: 0\r\n\r\n"
        )
        self.assertIsInstance(server.next_event(), h11.Request)
        self.assertEqual(server.next_event(), h11.EndOfMessage())
        self.assertIs(server.their_state, h11.DONE)

    def test_empty_data_does_not_end_chunked_body(self) -> None:
        client = h11.Connection(h11.CLIENT)
        client.send(
            h11.Request(
                method="POST",
                target="/",
                headers=[("Host", "app.test"), ("Transfer-Encoding", "chunked")],
            )
        )
        self.assertEqual(client.send(h11.Data(data=b"")), b"")
        self.assertIs(client.our_state, h11.SEND_BODY)
        self.assertEqual(client.send(h11.Data(data=b"x")), b"1\r\nx\r\n")
        self.assertEqual(client.send(h11.EndOfMessage()), b"0\r\n\r\n")

    def test_repeated_eof_and_data_after_eof(self) -> None:
        server = h11.Connection(h11.SERVER)
        server.receive_data(b"")
        self.assertEqual(server.next_event(), h11.ConnectionClosed())
        server.receive_data(b"")
        self.assertEqual(server.next_event(), h11.ConnectionClosed())
        with self.assertRaises(RuntimeError):
            server.receive_data(b"x")

    def test_eof_one_byte_short(self) -> None:
        server = h11.Connection(h11.SERVER)
        server.receive_data(
            b"POST / HTTP/1.1\r\nHost: app.test\r\nContent-Length: 2\r\n\r\nx"
        )
        self.assertIsInstance(server.next_event(), h11.Request)
        self.assertEqual(server.next_event(), h11.Data(data=b"x"))
        self.assertIs(server.next_event(), h11.NEED_DATA)
        server.receive_data(b"")
        with self.assertRaises(h11.RemoteProtocolError):
            server.next_event()
        self.assertIs(server.their_state, h11.ERROR)

    def test_status_code_boundaries(self) -> None:
        for response, low, high in [
            (h11.InformationalResponse, 100, 199),
            (h11.Response, 200, 999),
        ]:
            for code in (low, high):
                with self.subTest(response=response, code=code):
                    event = response(status_code=code, headers=[])
                    self.assertEqual(event.status_code, code)
            for code in (low - 1, high + 1):
                with self.subTest(response=response, code=code):
                    with self.assertRaises(h11.LocalProtocolError):
                        response(status_code=code, headers=[])

    def test_content_length_digit_limit(self) -> None:
        # 仅校验长度字段，无需分配对应大小的正文。
        length = "9" * 20
        response = h11.Response(status_code=200, headers=[("Content-Length", length)])
        self.assertEqual(response.headers[0], (b"content-length", b"9" * 20))
        with self.assertRaises(h11.LocalProtocolError):
            h11.Response(status_code=200, headers=[("Content-Length", length + "0")])

    def test_incomplete_event_at_limit_and_one_byte_over(self) -> None:
        partial = b"GET / HTTP/1.1\r\nHost: app"
        server = h11.Connection(h11.SERVER, max_incomplete_event_size=len(partial))
        server.receive_data(partial)
        self.assertIs(server.next_event(), h11.NEED_DATA)
        server.receive_data(b"x")
        with self.assertRaises(h11.RemoteProtocolError) as caught:
            server.next_event()
        self.assertEqual(caught.exception.error_status_hint, 431)
        self.assertIs(server.their_state, h11.ERROR)


class TestH11Errors(unittest.TestCase):
    def test_invalid_connection_role(self) -> None:
        with self.assertRaises(ValueError):
            h11.Connection(h11.IDLE)

    def test_invalid_request_headers(self) -> None:
        for header in [
            ("hOsT", "other.test"),
            ("Bad Name", "value"),
            ("X-Note", "one\ntwo"),
            ("Content-Length", "-1"),
        ]:
            with self.subTest(header=header):
                with self.assertRaises(h11.LocalProtocolError):
                    h11.Request(
                        method="POST",
                        target="/",
                        headers=[("Host", "app.test"), header],
                    )

    def test_invalid_remote_framing_headers(self) -> None:
        for headers, hint in [
            (b"Content-Length: 1\r\nContent-Length: 2", 400),
            (b"Transfer-Encoding: gzip", 501),
        ]:
            with self.subTest(headers=headers):
                server = h11.Connection(h11.SERVER)
                server.receive_data(
                    b"POST / HTTP/1.1\r\nHost: app.test\r\n" + headers + b"\r\n\r\n"
                )
                with self.assertRaises(h11.RemoteProtocolError) as caught:
                    server.next_event()
                self.assertEqual(caught.exception.error_status_hint, hint)
                self.assertIs(server.their_state, h11.ERROR)
                self.assertIs(server.our_state, h11.IDLE)

    def test_invalid_chunk_size(self) -> None:
        server = h11.Connection(h11.SERVER)
        server.receive_data(
            b"POST / HTTP/1.1\r\nHost: app.test\r\n"
            b"Transfer-Encoding: chunked\r\n\r\nZZ\r\n"
        )
        self.assertIsInstance(server.next_event(), h11.Request)
        with self.assertRaises(h11.RemoteProtocolError):
            server.next_event()
        self.assertIs(server.their_state, h11.ERROR)
        # 解析失败后，继续取事件也会报错。
        with self.assertRaises(h11.RemoteProtocolError):
            server.next_event()

    def test_malformed_response_status_line(self) -> None:
        client = h11.Connection(h11.CLIENT)
        request = h11.Request(method="GET", target="/", headers=[("Host", "app.test")])
        client.send(request)
        client.send(h11.EndOfMessage())
        client.receive_data(b"HTTP/1.1 OK\r\n\r\n")
        with self.assertRaises(h11.RemoteProtocolError):
            client.next_event()
        self.assertIs(client.their_state, h11.ERROR)
        self.assertIs(client.our_state, h11.MUST_CLOSE)

    def test_sent_body_length_mismatch(self) -> None:
        # 声明 1 字节，分别尝试发送 2 字节和直接结束消息。
        request = h11.Request(
            method="POST",
            target="/",
            headers=[("Host", "app.test"), ("Content-Length", "1")],
        )
        for event in (h11.Data(data=b"ab"), h11.EndOfMessage()):
            with self.subTest(event=event):
                client = h11.Connection(h11.CLIENT)
                client.send(request)
                with self.assertRaises(h11.LocalProtocolError):
                    client.send(event)
                self.assertIs(client.our_state, h11.ERROR)

    def test_premature_next_cycle_preserves_state(self) -> None:
        server = h11.Connection(h11.SERVER)
        server.receive_data(b"GET / HTTP/1.1\r\nHost: app.test\r\n\r\n")
        self.assertIsInstance(server.next_event(), h11.Request)
        self.assertEqual(server.next_event(), h11.EndOfMessage())
        with self.assertRaises(h11.LocalProtocolError):
            server.start_next_cycle()
        self.assertIs(server.our_state, h11.SEND_RESPONSE)
        self.assertIs(server.their_state, h11.DONE)

    def test_send_failed_prevents_further_sends(self) -> None:
        client = h11.Connection(h11.CLIENT)
        request = h11.Request(method="GET", target="/", headers=[("Host", "app.test")])
        client.send(request)
        client.send_failed()
        self.assertIs(client.our_state, h11.ERROR)
        self.assertIs(client.their_state, h11.SEND_RESPONSE)
        with self.assertRaises(h11.LocalProtocolError):
            client.send(h11.EndOfMessage())


class TestEx05Compose(unittest.TestCase):
    def test_buffered_events_do_not_advance_stream(self) -> None:
        server = h11.Connection(h11.SERVER)
        server.receive_data(b"GET / HTTP/1.1\r\nHost: app.test\r\n\r\n")
        stream = BytesIO(b"GET /next HTTP/1.1\r\nHost: app.test\r\n\r\n")
        self.assertIsInstance(ex05_compose.read_event(server, stream), h11.Request)
        self.assertEqual(ex05_compose.read_event(server, stream), h11.EndOfMessage())
        self.assertEqual(stream.tell(), 0)

    def test_read_event_forwards_eof_on_truncated_body(self) -> None:
        server = h11.Connection(h11.SERVER)
        stream = BytesIO(
            b"POST / HTTP/1.1\r\nHost: app.test\r\nContent-Length: 2\r\n\r\nx"
        )
        self.assertIsInstance(ex05_compose.read_event(server, stream), h11.Request)
        self.assertEqual(ex05_compose.read_event(server, stream), h11.Data(data=b"x"))
        with self.assertRaises(h11.RemoteProtocolError):
            ex05_compose.read_event(server, stream)

    def test_read_gzip_response_in_fragments(self) -> None:
        client = h11.Connection(h11.CLIENT)
        request = h11.Request(method="GET", target="/", headers=[("Host", "app.test")])
        client.send(request)
        client.send(h11.EndOfMessage())
        original = "分段读取压缩报告\n".encode("utf-8") * 10
        compressed = gzip.compress(original, mtime=0)
        stream = BytesIO(
            b"HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\n"
            b"Content-Length: %d\r\n\r\n" % len(compressed) + compressed
        )
        response = ex05_compose.read_event(client, stream)
        self.assertIsInstance(response, h11.Response)
        headers = dict(response.headers)
        self.assertEqual(headers[b"content-encoding"], b"gzip")
        parts = []
        event = ex05_compose.read_event(client, stream)
        while isinstance(event, h11.Data):
            parts.append(event.data)
            event = ex05_compose.read_event(client, stream)
        self.assertEqual(event, h11.EndOfMessage())
        self.assertGreater(len(parts), 1)
        body = b"".join(parts)
        self.assertEqual(len(body), int(headers[b"content-length"]))
        self.assertEqual(gzip.decompress(body), original)

    def test_report_round_trip(self) -> None:
        with redirect_stdout(StringIO()) as output:
            ex05_compose.main()
        self.assertIn("GET /report.txt -> 200", output.getvalue())
        self.assertIn("解压后共 20 行，最后一行：第 20 批处理完成", output.getvalue())


class TestEx06Options(unittest.TestCase):
    def test_options_demo(self) -> None:
        with redirect_stdout(StringIO()) as output:
            ex06_options.main()
        text = output.getvalue()
        self.assertIn("NEED_DATA", text)
        self.assertIn("RemoteProtocolError", text)
        self.assertIn("431", text)
        self.assertIn("EndOfMessage(", text)

    def test_same_partial_request_with_default_and_custom_limits(self) -> None:
        wire = b"GET / HTTP/1.1\r\nHost: example.test\r\n\r\n"
        default = h11.Connection(h11.SERVER)
        limited = h11.Connection(h11.SERVER, max_incomplete_event_size=32)
        for server in (default, limited):
            server.receive_data(wire[:32])
            self.assertIs(server.next_event(), h11.NEED_DATA)
            server.receive_data(wire[32:33])

        self.assertIs(default.next_event(), h11.NEED_DATA)
        with self.assertRaises(h11.RemoteProtocolError) as caught:
            limited.next_event()
        self.assertEqual(caught.exception.error_status_hint, 431)
        self.assertIs(limited.their_state, h11.ERROR)

        default.receive_data(wire[33:])
        self.assertIsInstance(default.next_event(), h11.Request)
        self.assertEqual(default.next_event(), h11.EndOfMessage())

    def test_complete_request_can_exceed_incomplete_event_limit(self) -> None:
        wire = b"GET / HTTP/1.1\r\nHost: example.test\r\n\r\n"
        expected = h11.Request(
            method="GET", target="/", headers=[("Host", "example.test")]
        )
        # 同一请求分两次传入时，只要首次解析前已收全，也能超过 32 字节。
        for pieces in [(wire,), (wire[:33], wire[33:])]:
            with self.subTest(pieces=pieces):
                server = h11.Connection(h11.SERVER, max_incomplete_event_size=32)
                for piece in pieces:
                    server.receive_data(piece)
                self.assertEqual(server.next_event(), expected)
                self.assertEqual(server.next_event(), h11.EndOfMessage())
                self.assertIs(server.their_state, h11.DONE)


class TestUnicodeRequests(unittest.TestCase):
    def test_percent_encoded_paths(self) -> None:
        for path, expected in [
            ("/留言", b"/%E7%95%99%E8%A8%80"),
            ("/a b", b"/a%20b"),
            ("/100%", b"/100%25"),
            ("/🌍", b"/%F0%9F%8C%8D"),
        ]:
            with self.subTest(path=path):
                client = h11.Connection(h11.CLIENT)
                server = h11.Connection(h11.SERVER)
                request = h11.Request(
                    method="GET", target=quote(path), headers=[("Host", "app.test")]
                )
                wire = client.send(request) + client.send(h11.EndOfMessage())
                server.receive_data(wire)
                received = server.next_event()
                self.assertIsInstance(received, h11.Request)
                self.assertEqual(received.target, expected)
                target = received.target.decode("ascii")
                self.assertEqual(unquote(target, errors="strict"), path)
                self.assertEqual(server.next_event(), h11.EndOfMessage())

    def test_invalid_unescaped_targets(self) -> None:
        for target in (b"/a b", b"/a\x00b", "/留言".encode("utf-8")):
            with self.subTest(target=target):
                server = h11.Connection(h11.SERVER)
                server.receive_data(
                    b"GET " + target + b" HTTP/1.1\r\nHost: app.test\r\n\r\n"
                )
                with self.assertRaises(h11.RemoteProtocolError):
                    server.next_event()
                self.assertIs(server.their_state, h11.ERROR)

    def test_utf8_body_at_every_byte_split(self) -> None:
        # 遍历正文内所有切分点，包括多字节字符的内部。
        for text in ("h11", "café", "你好，h11！", "A🌍B"):
            body = text.encode("utf-8")
            head = (
                b"POST / HTTP/1.1\r\nHost: app.test\r\n"
                b"Content-Type: text/plain; charset=utf-8\r\n"
                b"Content-Length: %d\r\n\r\n" % len(body)
            )
            for split in range(1, len(body)):
                with self.subTest(text=text, split=split):
                    server = h11.Connection(h11.SERVER)
                    decoder = codecs.getincrementaldecoder("utf-8")()
                    server.receive_data(head + body[:split])
                    self.assertIsInstance(server.next_event(), h11.Request)
                    first = server.next_event()
                    self.assertEqual(first, h11.Data(data=body[:split]))
                    prefix = decoder.decode(first.data)
                    self.assertIs(server.next_event(), h11.NEED_DATA)

                    server.receive_data(body[split:])
                    second = server.next_event()
                    self.assertEqual(second, h11.Data(data=body[split:]))
                    self.assertEqual(server.next_event(), h11.EndOfMessage())
                    suffix = decoder.decode(second.data, final=True)
                    self.assertEqual(prefix + suffix, text)


if __name__ == "__main__":
    unittest.main()
