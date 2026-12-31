"""演示 h11 对空输入、正文提前结束和非法首部值的处理。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import h11


def idle_eof():
    server = h11.Connection(h11.SERVER)
    pending = server.next_event()
    assert pending is h11.NEED_DATA
    print("尚未收到数据", pending)

    # 空字节串表示对端已关闭发送方向。
    server.receive_data(b"")
    closed = server.next_event()
    assert isinstance(closed, h11.ConnectionClosed)
    assert server.their_state is h11.CLOSED
    print("空闲时收到 EOF", closed, server.their_state)


def incomplete_body():
    server = h11.Connection(h11.SERVER)
    server.receive_data(
        b"POST / HTTP/1.1\r\n"
        b"Host: example.test\r\n"
        b"Content-Length: 5\r\n\r\n"
        b"hi"
    )
    request = server.next_event()
    data = server.next_event()
    pending = server.next_event()
    assert isinstance(request, h11.Request)
    assert data == h11.Data(data=b"hi")
    assert pending is h11.NEED_DATA
    print("正文只收到 2 字节", pending)

    server.receive_data(b"")
    try:
        server.next_event()
    except h11.RemoteProtocolError as exc:
        assert server.their_state is h11.ERROR
        print("正文未收完时收到 EOF", repr(exc), server.their_state)
    else:
        raise AssertionError("正文提前结束时应抛出 RemoteProtocolError")


def invalid_header():
    try:
        h11.Request(
            method="GET",
            target="/",
            headers=[("Host", "example.test"), ("X-Note", "one\ntwo")],
        )
    except h11.LocalProtocolError as exc:
        print("本地首部值含换行符", repr(exc))
    else:
        raise AssertionError("首部值含换行符时应抛出 LocalProtocolError")


if __name__ == "__main__":
    idle_eof()
    incomplete_body()
    invalid_header()
