"""在内存中分两次接收一个带尾部字段的分块 POST 请求。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import h11


def main():
    client = h11.Connection(h11.CLIENT)
    server = h11.Connection(h11.SERVER)

    request = h11.Request(
        method="POST",
        target="/upload",
        headers=[
            ("Host", "example.test"),
            ("Transfer-Encoding", "chunked"),
            ("Trailer", "X-Body-Bytes"),
        ],
    )
    head = client.send(request)
    first = client.send(h11.Data(data=b"hello"))
    second = client.send(h11.Data(data=b" world"))
    end = client.send(h11.EndOfMessage(headers=[("X-Body-Bytes", "11")]))

    # 模拟第一次读取只拿到首部和第一个分块的前两个正文字节。
    split = first.index(b"hello") + 2
    server.receive_data(head + first[:split])
    received = server.next_event()
    assert received == request
    print("请求", received.method, received.target)

    part1 = server.next_event()
    assert part1 == h11.Data(data=b"he", chunk_start=True, chunk_end=False)
    print(part1)
    pending = server.next_event()
    assert pending is h11.NEED_DATA
    print(pending)

    # 第二次读取包含第一个分块的剩余内容、第二个分块和尾部字段。
    server.receive_data(first[split:] + second + end)
    part2 = server.next_event()
    part3 = server.next_event()
    finished = server.next_event()
    assert part2 == h11.Data(data=b"llo", chunk_start=False, chunk_end=True)
    assert part3 == h11.Data(data=b" world", chunk_start=True, chunk_end=True)
    assert isinstance(finished, h11.EndOfMessage)
    print(part2)
    print(part3)
    print(finished)

    body = b"".join([part1.data, part2.data, part3.data])
    assert body == b"hello world"
    assert list(finished.headers) == [(b"x-body-bytes", str(len(body)).encode("ascii"))]
    print("完整正文", body)


if __name__ == "__main__":
    main()
