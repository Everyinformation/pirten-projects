"""在内存中传输中文路径、首部和跨 DATA 帧的 UTF-8 正文。"""

import codecs
import sys
from pathlib import Path
from urllib.parse import quote, unquote


def main() -> None:
    from h2.config import H2Configuration
    from h2.connection import H2Connection
    from h2.events import DataReceived, RequestReceived, ResponseReceived, StreamEnded

    client = H2Connection(config=H2Configuration(header_encoding="utf-8"))
    server = H2Connection(config=H2Configuration(client_side=False, header_encoding="utf-8"))
    client.initiate_connection()
    server.initiate_connection()
    server.receive_data(client.data_to_send())
    client.receive_data(server.data_to_send())
    server.receive_data(client.data_to_send())

    # 路径用百分号编码。双方约定自定义首部 x-topic 的值使用 UTF-8。
    stream_id = client.get_next_available_stream_id()
    client.send_headers(stream_id, [
        (":method", "GET"),
        (":scheme", "https"),
        (":authority", "example.test"),
        (":path", quote("/问候")),
        ("x-topic", "春天"),
    ], end_stream=True)
    request, end = server.receive_data(client.data_to_send())
    assert isinstance(request, RequestReceived) and isinstance(end, StreamEnded)
    headers = dict(request.headers)
    path = unquote(headers[":path"])
    topic = headers["x-topic"]
    assert path == "/问候" and topic == "春天"
    print(f"请求路径 {headers[':path']} → {path}，主题 {topic}")

    prefix = "你好，"
    body = f"{prefix}{topic}！🌱".encode("utf-8")
    server.send_headers(request.stream_id, [
        (":status", "200"),
        ("content-type", "text/plain; charset=utf-8"),
        ("content-length", str(len(body))),
    ])
    # 第一帧只包含“春”的第一个字节，其余两个字节留给第二帧。
    split = len(prefix.encode("utf-8")) + 1
    server.send_data(request.stream_id, body[:split])
    server.send_data(request.stream_id, body[split:], end_stream=True)

    # header_encoding 只处理首部，正文需要应用按流维护解码器。
    response, first, second, end = client.receive_data(server.data_to_send())
    assert isinstance(response, ResponseReceived) and isinstance(end, StreamEnded)
    decoder = codecs.getincrementaldecoder("utf-8")()
    parts = []
    for index, chunk in enumerate((first, second), start=1):
        assert isinstance(chunk, DataReceived) and chunk.stream_id == stream_id
        text = decoder.decode(chunk.data, final=chunk.stream_ended is not None)
        parts.append(text)
        client.acknowledge_received_data(chunk.flow_controlled_length, stream_id)
        print(f"第 {index} 帧收到 {len(chunk.data)} 字节，解码得到「{text}」")

    message = "".join(parts)
    assert parts == ["你好，", "春天！🌱"]
    assert len(message.encode("utf-8")) == int(dict(response.headers)["content-length"])
    print(f"完整正文「{message}」共 {len(message)} 个 Unicode 码点，{len(body)} 个 UTF-8 字节")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ex01_basic import use_local_sources

    use_local_sources()
    main()
