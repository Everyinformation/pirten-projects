"""在内存中完成 WebSocket 握手，并从客户端发送一条文本消息。"""

import sys
from pathlib import Path

# 优先加载本仓库的 wsproto。若未安装 h11，可使用旁边的源码副本。
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
if (root.parent / "oss-h11" / "h11").is_dir():
    sys.path.append(str(root.parent / "oss-h11"))

from wsproto import ConnectionType, WSConnection
from wsproto.events import AcceptConnection, Request, TextMessage


def main() -> None:
    client = WSConnection(ConnectionType.CLIENT)
    server = WSConnection(ConnectionType.SERVER)

    # 直接把 send() 返回的字节交给另一端，无需套接字。
    request = Request(host="example.test", target="/chat")
    server.receive_data(client.send(request))
    for event in server.events():
        if isinstance(event, Request):
            print("服务端收到升级请求", event.host + event.target)
            client.receive_data(server.send(AcceptConnection()))

    for event in client.events():
        if isinstance(event, AcceptConnection):
            print("握手成功，客户端和服务端状态分别为", client.state.name, server.state.name)

    server.receive_data(client.send(TextMessage(data="你好，wsproto！")))
    for event in server.events():
        if isinstance(event, TextMessage):
            print("服务端收到文本", event.data)


if __name__ == "__main__":
    main()
