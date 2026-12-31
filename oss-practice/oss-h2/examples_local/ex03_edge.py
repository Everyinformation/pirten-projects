"""在内存中测试 PING 的参数边界、分段接收和空输入。"""

import sys
from pathlib import Path


def main() -> None:
    from h2.config import H2Configuration
    from h2.connection import H2Connection
    from h2.events import PingAckReceived, PingReceived

    client = H2Connection()
    server = H2Connection(config=H2Configuration(client_side=False))
    client.initiate_connection()
    server.initiate_connection()
    server.receive_data(client.data_to_send())
    client.receive_data(server.data_to_send())
    server.receive_data(client.data_to_send())

    # PING 只接受恰好 8 字节的 bytes。
    for invalid in (b"1234567", b"123456789", "12345678"):
        try:
            client.ping(invalid)
        except ValueError as error:
            print(f"ping({invalid!r}) 抛出 {type(error).__name__}")
        else:
            raise AssertionError(f"意外接受了 {invalid!r}")
        assert client.data_to_send() == b""

    # 9 字节帧头加 8 字节载荷。先让帧头缺 1 字节，再让载荷缺 1 字节。
    payload = b"\x00PING\r\n\xff"
    client.ping(payload)
    frame = client.data_to_send()
    assert len(frame) == 17
    received = 0
    for chunk in (frame[:8], frame[8:16], b""):
        events = server.receive_data(chunk)
        received += len(chunk)
        print(f"本次输入 {len(chunk)} 字节，累计 {received}/{len(frame)} 字节，事件列表为 {events}")
        assert events == []
        assert server.data_to_send() == b""

    # 空输入不会清除已有的半帧。补齐最后一个字节后，h2 自动生成 ACK。
    ping, = server.receive_data(frame[16:])
    assert isinstance(ping, PingReceived) and ping.ping_data == payload
    print(f"补齐最后 1 字节，服务端收到 {type(ping).__name__} {ping.ping_data!r}")

    ack, = client.receive_data(server.data_to_send())
    assert isinstance(ack, PingAckReceived) and ack.ping_data == payload
    print(f"客户端收到 {type(ack).__name__} {ack.ping_data!r}")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ex01_basic import use_local_sources

    use_local_sources()
    main()
