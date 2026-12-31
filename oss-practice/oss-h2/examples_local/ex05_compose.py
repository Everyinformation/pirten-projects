"""用 h2 传输 gzip 压缩的 JSON，再用 statistics 汇总模拟气温。"""

import gzip
import json
import sys
from pathlib import Path
from statistics import mean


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

    stream_id = client.get_next_available_stream_id()
    client.send_headers(stream_id, [
        (":method", "GET"),
        (":scheme", "https"),
        (":authority", "weather.example.test"),
        (":path", "/hourly"),
        ("accept-encoding", "gzip"),
    ], end_stream=True)

    request, end = server.receive_data(client.data_to_send())
    assert isinstance(request, RequestReceived) and isinstance(end, StreamEnded)
    assert dict(request.headers)["accept-encoding"] == "gzip"

    # 服务端先序列化再压缩。Content-Length 计量压缩后的正文。
    readings = [{"hour": h, "temperature_c": 24 - abs(h - 12) / 2} for h in range(24)]
    raw = json.dumps(readings, separators=(",", ":")).encode("utf-8")
    compressed = gzip.compress(raw, compresslevel=6, mtime=0)
    server.send_headers(request.stream_id, [
        (":status", "200"),
        ("content-type", "application/json"),
        ("content-encoding", "gzip"),
        ("content-length", str(len(compressed))),
    ])
    # 每帧最多放 64 字节，演示一个 gzip 数据流跨越多个 DATA 帧。
    chunk_size = 64
    for start in range(0, len(compressed), chunk_size):
        stop = start + chunk_size
        server.send_data(request.stream_id, compressed[start:stop], end_stream=stop >= len(compressed))

    response, *chunks, end = client.receive_data(server.data_to_send())
    assert isinstance(response, ResponseReceived) and isinstance(end, StreamEnded)
    headers = dict(response.headers)
    assert headers[":status"] == "200" and headers["content-encoding"] == "gzip"
    body = bytearray()
    for chunk in chunks:
        assert isinstance(chunk, DataReceived) and chunk.stream_id == stream_id
        body.extend(chunk.data)
        client.acknowledge_received_data(chunk.flow_controlled_length, chunk.stream_id)
    assert len(body) == int(headers["content-length"])

    # 客户端收齐所有帧后，一次解压并解析完整的 JSON。
    decoded = json.loads(gzip.decompress(body))
    assert decoded == readings
    temperatures = [row["temperature_c"] for row in decoded]
    print(f"JSON 正文 {len(raw)} 字节，gzip 压缩后 {len(body)} 字节")
    print(f"客户端从 {len(chunks)} 个 DATA 帧还原了 {len(decoded)} 条模拟气温记录")
    print(f"日均气温 {mean(temperatures):.1f} °C，最低 {min(temperatures):.1f} °C，最高 {max(temperatures):.1f} °C")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ex01_basic import use_local_sources

    use_local_sources()
    main()
