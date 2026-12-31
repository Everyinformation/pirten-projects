"""离线比较 permessage-deflate 是否跨消息复用服务端压缩上下文。"""

import sys
from pathlib import Path

# 优先加载本仓库的 wsproto，缺少 h11 时使用相邻的本地源码。
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
if (root.parent / "oss-h11" / "h11").is_dir():
    sys.path.append(str(root.parent / "oss-h11"))

from wsproto import ConnectionType, WSConnection
from wsproto.events import AcceptConnection, Request, TextMessage
from wsproto.extensions import PerMessageDeflate


def compare_frames(text: str, no_takeover: bool) -> None:
    client = WSConnection(ConnectionType.CLIENT)
    server = WSConnection(ConnectionType.SERVER)

    # 客户端提议服务端使用 2**12 字节的压缩窗口。
    offer = PerMessageDeflate(
        server_max_window_bits=12,
        server_no_context_takeover=no_takeover,
    )
    request = Request(host="example.test", target="/status", extensions=[offer])
    server.receive_data(client.send(request))
    (received,) = server.events()
    assert isinstance(received, Request) and received.extensions

    # 两端各自维护压缩状态，服务端用独立的扩展实例参与协商。
    extension = PerMessageDeflate()
    client.receive_data(server.send(AcceptConnection(extensions=[extension])))
    (accepted,) = client.events()
    assert isinstance(accepted, AcceptConnection)
    (negotiated,) = accepted.extensions
    for side in (negotiated, extension):
        assert side.enabled() and side.server_max_window_bits == 12
        assert side.server_no_context_takeover == no_takeover

    # 同一连接上发送两条相同的消息，统计含帧头的字节数。
    sizes = []
    message = TextMessage(data=text)
    for _ in range(2):
        frame = server.send(message)
        sizes.append(len(frame))
        client.receive_data(frame)
        (decoded,) = client.events()
        assert decoded == message

    print(f"server_no_context_takeover={no_takeover}，两帧大小 {sizes} 字节")


def main() -> None:
    text = "仓库 A 区，温度 22°C，湿度 45%，设备运行正常。"
    print("每条消息的 UTF-8 字节数", len(text.encode("utf-8")))
    compare_frames(text, no_takeover=False)
    compare_frames(text, no_takeover=True)


if __name__ == "__main__":
    main()
