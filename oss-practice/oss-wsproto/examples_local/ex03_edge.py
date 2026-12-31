"""离线验证空输入、空文本、Ping 载荷上限和底层连接中断。"""

import sys
from pathlib import Path

# 优先加载本仓库的 wsproto，缺少 h11 时使用相邻的本地源码。
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
if (root.parent / "oss-h11" / "h11").is_dir():
    sys.path.append(str(root.parent / "oss-h11"))

from wsproto import Connection, ConnectionType
from wsproto.connection import ConnectionState
from wsproto.events import CloseConnection, Ping, TextMessage
from wsproto.frame_protocol import CloseReason


def main() -> None:
    server = Connection(ConnectionType.SERVER)
    client = Connection(ConnectionType.CLIENT)

    client.receive_data(b"")
    events = list(client.events())
    assert events == [] and client.state is ConnectionState.OPEN
    print("空字节输入", events, client.state.name)

    # 空文本仍会编码为一个带帧头的完整消息。
    client.receive_data(server.send(TextMessage(data="")))
    (message,) = client.events()
    assert message == TextMessage(data="")
    print("空文本消息", message)

    # Ping 是控制帧，载荷最多 125 字节。
    payload = b"x" * 125
    client.receive_data(server.send(Ping(payload=payload)))
    (ping,) = client.events()
    assert ping == Ping(payload=payload)
    print("收到 Ping，载荷字节数", len(ping.payload))

    try:
        server.send(Ping(payload=payload + b"x"))
    except ValueError as exc:
        print("发送 126 字节 Ping", type(exc).__name__, str(exc))
    else:
        raise AssertionError("超长 Ping 应触发 ValueError")

    # 未收到关闭帧时，用 None 模拟底层连接中断。
    client.receive_data(None)
    (close,) = client.events()
    assert close == CloseConnection(code=CloseReason.ABNORMAL_CLOSURE)
    assert client.state is ConnectionState.CLOSED
    print("底层连接中断", int(close.code), client.state.name)


if __name__ == "__main__":
    main()
