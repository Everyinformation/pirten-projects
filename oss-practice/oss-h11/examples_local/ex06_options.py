"""比较 max_incomplete_event_size 对完整请求和未收全请求的影响。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import h11


def main():
    wire = b"GET / HTTP/1.1\r\nHost: example.test\r\n\r\n"
    limit = 32

    # 同一段未收全的请求，在默认设置下可以继续等待。
    default = h11.Connection(h11.SERVER)
    default.receive_data(wire[: limit + 1])
    event = default.next_event()
    assert event is h11.NEED_DATA
    print(f"默认上限，收到 {limit + 1} 字节：{event}")

    # 缓冲区恰好达到上限时仍可等待，多收到一个字节后再尝试解析。
    server = h11.Connection(h11.SERVER, max_incomplete_event_size=limit)
    server.receive_data(wire[:limit])
    event = server.next_event()
    assert event is h11.NEED_DATA
    print(f"上限 {limit}，收到 {limit} 字节：{event}")

    server.receive_data(wire[limit : limit + 1])
    try:
        server.next_event()
    except h11.RemoteProtocolError as exc:
        assert exc.error_status_hint == 431
        assert server.their_state is h11.ERROR
        print(f"上限 {limit}，收到 {limit + 1} 字节：{type(exc).__name__}")
        print(f"建议响应状态码 {exc.error_status_hint}，对端状态 {server.their_state}")
    else:
        raise AssertionError("未完成的请求超过缓冲上限，应触发协议异常")

    # 换一条相同配置的连接，第一次解析时已收到完整请求。
    complete = h11.Connection(h11.SERVER, max_incomplete_event_size=limit)
    complete.receive_data(wire)
    request = complete.next_event()
    end = complete.next_event()
    assert isinstance(request, h11.Request)
    assert isinstance(end, h11.EndOfMessage)
    print(f"上限 {limit}，一次收到完整的 {len(wire)} 字节：")
    print(request)
    print(end)


if __name__ == "__main__":
    main()
