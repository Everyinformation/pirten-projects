"""用 io.BytesIO 模拟分段读取，用 gzip 压缩和解压 HTTP 响应正文。"""

import gzip
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import h11


def read_event(conn, stream):
    """先解析已缓存的字节，仅在 h11 需要更多数据时读取内存流。"""
    event = conn.next_event()
    while event is h11.NEED_DATA:
        # BytesIO 在流末尾返回 b""，正好对应 h11 的 EOF 标记。
        conn.receive_data(stream.read(16))
        event = conn.next_event()
    return event


def main():
    client = h11.Connection(h11.CLIENT)
    server = h11.Connection(h11.SERVER)

    request = h11.Request(
        method="GET",
        target="/report.txt",
        headers=[("Host", "reports.test"), ("Accept-Encoding", "gzip")],
    )
    incoming = BytesIO(client.send(request) + client.send(h11.EndOfMessage()))
    received = read_event(server, incoming)
    end = read_event(server, incoming)
    assert received == request
    assert isinstance(end, h11.EndOfMessage)
    assert dict(received.headers)[b"accept-encoding"] == b"gzip"

    report = "".join(f"第 {i:02d} 批处理完成\n" for i in range(1, 21))
    original = report.encode("utf-8")
    compressed = gzip.compress(original, mtime=0)
    response = h11.Response(
        status_code=200,
        reason="OK",
        headers=[
            ("Content-Type", "text/plain; charset=utf-8"),
            ("Content-Encoding", "gzip"),
            ("Content-Length", str(len(compressed))),
        ],
    )
    outgoing = BytesIO(
        server.send(response)
        + server.send(h11.Data(data=compressed))
        + server.send(h11.EndOfMessage())
    )

    reply = read_event(client, outgoing)
    assert isinstance(reply, h11.Response) and reply.status_code == 200
    headers = dict(reply.headers)
    assert headers[b"content-encoding"] == b"gzip"
    body = bytearray()
    while True:
        event = read_event(client, outgoing)
        if isinstance(event, h11.EndOfMessage):
            break
        if not isinstance(event, h11.Data):
            raise RuntimeError(f"收到意外事件 {event!r}")
        body.extend(event.data)

    # h11 负责识别消息边界，应用按 Content-Encoding 解压完整正文。
    assert len(body) == int(headers[b"content-length"])
    decoded = gzip.decompress(bytes(body)).decode("utf-8")
    assert decoded == report
    lines = decoded.splitlines()
    print(f"GET /report.txt -> {reply.status_code}")
    print(f"正文大小：原文 {len(original)} 字节，gzip 压缩后 {len(body)} 字节")
    print(f"解压后共 {len(lines)} 行，最后一行：{lines[-1]}")


if __name__ == "__main__":
    main()
