"""用两个 WebSocket 帧、三次输入演示一条文本消息的接收过程。"""

import sys
from pathlib import Path

# 优先加载本仓库的 wsproto，缺少 h11 时使用相邻的本地源码。
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
if (root.parent / "oss-h11" / "h11").is_dir():
    sys.path.append(str(root.parent / "oss-h11"))

from wsproto import Connection, ConnectionType
from wsproto.events import TextMessage


def main() -> None:
    # Connection 直接从握手已完成的 OPEN 状态开始。
    server = Connection(ConnectionType.SERVER)
    client = Connection(ConnectionType.CLIENT)

    first = server.send(TextMessage(data="你好，", message_finished=False))
    last = server.send(TextMessage(data="wsproto！", message_finished=True))

    # 模拟分批读取，让全角逗号的 UTF-8 字节跨越前两次输入。
    received = []
    for chunk in (first[:-2], first[-2:], last):
        client.receive_data(chunk)
        for event in client.events():
            assert isinstance(event, TextMessage)
            received.append(event)
            print(event)

    assert received == [
        TextMessage(data="你好", frame_finished=False, message_finished=False),
        TextMessage(data="，", frame_finished=True, message_finished=False),
        TextMessage(data="wsproto！", frame_finished=True, message_finished=True),
    ]
    message = "".join(event.data for event in received)
    assert message == "你好，wsproto！"
    print("完整消息", message)


if __name__ == "__main__":
    main()
