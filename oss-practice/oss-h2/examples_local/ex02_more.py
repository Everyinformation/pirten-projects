"""用两帧 DATA 发送 POST 正文，观察填充和流量控制窗口。"""

import sys
from pathlib import Path


def main() -> None:
    from h2.config import H2Configuration
    from h2.connection import H2Connection
    from h2.events import DataReceived, RequestReceived, ResponseReceived, StreamEnded, WindowUpdated
    from h2.settings import SettingCodes

    client = H2Connection(config=H2Configuration(header_encoding="utf-8"))
    server = H2Connection(config=H2Configuration(client_side=False, header_encoding="utf-8"))
    client.initiate_connection()
    server.initiate_connection()
    server.receive_data(client.data_to_send())
    client.receive_data(server.data_to_send())
    server.receive_data(client.data_to_send())

    # 用一个很小的流窗口，让两帧数据恰好耗尽它。
    server.update_settings({SettingCodes.INITIAL_WINDOW_SIZE: 12})
    client.receive_data(server.data_to_send())
    server.receive_data(client.data_to_send())

    stream_id = client.get_next_available_stream_id()
    client.send_headers(stream_id, [
        (":method", "POST"),
        (":scheme", "https"),
        (":authority", "example.test"),
        (":path", "/submit"),
        ("content-length", "9"),
    ], end_stream=False)

    initial = client.local_flow_control_window(stream_id)
    client.send_data(stream_id, b"hello", pad_length=2)
    remaining = client.local_flow_control_window(stream_id)
    client.send_data(stream_id, b" h2!", end_stream=True)
    final = client.local_flow_control_window(stream_id)
    assert (initial, remaining, final) == (12, 4, 0)
    print(f"客户端发送窗口（字节） {initial} → {remaining} → {final}")

    request, first, last, end = server.receive_data(client.data_to_send())
    assert isinstance(request, RequestReceived)
    assert isinstance(first, DataReceived) and isinstance(last, DataReceived)
    assert isinstance(end, StreamEnded) and end.stream_id == stream_id
    assert first.stream_ended is None and last.stream_ended is end
    body = first.data + last.data
    assert body == b"hello h2!"
    print(f"服务端收到完整正文 {body.decode()}（{len(body)} 字节）")

    # 在处理完两帧后一次确认。第一帧还包含 1 字节的填充长度和 2 字节填充。
    consumed = first.flow_controlled_length + last.flow_controlled_length
    assert consumed == 12
    server.acknowledge_received_data(consumed, stream_id)
    update, = client.receive_data(server.data_to_send())
    assert isinstance(update, WindowUpdated) and update.stream_id == stream_id
    assert update.delta == consumed
    restored = client.local_flow_control_window(stream_id)
    assert restored == initial
    print(f"服务端确认 {consumed} 字节，客户端发送窗口恢复到 {restored} 字节")

    server.send_headers(stream_id, [(":status", "204")], end_stream=True)
    response, end = client.receive_data(server.data_to_send())
    assert isinstance(response, ResponseReceived) and isinstance(end, StreamEnded)
    status = dict(response.headers)[":status"]
    assert status == "204"
    print(f"客户端收到响应 {status}，流 {end.stream_id} 结束")


if __name__ == "__main__":
    # 复用示例 01 的离线源码加载逻辑，兼容 python3 -I。
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ex01_basic import use_local_sources

    use_local_sources()
    main()
