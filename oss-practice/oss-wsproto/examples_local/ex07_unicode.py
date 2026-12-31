"""将汉字拆在两次输入之间，将表情符号拆在两个 WebSocket 帧之间。"""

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
    client = Connection(ConnectionType.CLIENT)
    text = "中文🚀"
    payload = text.encode("utf-8")
    print(f"原文 {text}，{len(text)} 个码点，{len(payload)} 个 UTF-8 字节")

    # TextMessage 接收 str。为了从 🚀 的 4 个字节中间分帧，直接构造
    # 两个短的服务端帧。0x01 是非末尾文本帧，0x80 是末尾续帧。
    start, end = payload[:-2], payload[-2:]
    first = bytes([0x01, len(start)]) + start
    last = bytes([0x80, len(end)]) + end

    # 第一次只输入 2 字节帧头和“中”的前 2 个字节。
    received = []
    for chunk in (first[:4], first[4:], last):
        client.receive_data(chunk)
        for event in client.events():
            assert isinstance(event, TextMessage)
            received.append(event)
            print(event)

    assert received == [
        TextMessage(data="", frame_finished=False, message_finished=False),
        TextMessage(data="中文", frame_finished=True, message_finished=False),
        TextMessage(data="🚀", frame_finished=True, message_finished=True),
    ]
    result = "".join(event.data for event in received)
    assert result == text
    print("还原消息", result)


if __name__ == "__main__":
    main()
