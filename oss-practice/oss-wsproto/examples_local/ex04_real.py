"""离线库存查询，客户端在同一条 WebSocket 连接上查询多个商品。"""

import json
import sys
from pathlib import Path

# 优先加载本仓库的 wsproto，缺少 h11 时使用相邻的本地源码。
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
if (root.parent / "oss-h11" / "h11").is_dir():
    sys.path.append(str(root.parent / "oss-h11"))

from wsproto import ConnectionType, WSConnection
from wsproto.connection import ConnectionState
from wsproto.events import AcceptConnection, CloseConnection, Request, TextMessage
from wsproto.frame_protocol import CloseReason

STOCK = {"PEN-01": 12, "BOOK-02": 0}


def transfer_json(sender: WSConnection, receiver: WSConnection, data: dict) -> dict:
    """模拟分批读取一条 JSON 消息，收齐后再解析。"""
    wire = sender.send(TextMessage(data=json.dumps(data, ensure_ascii=False)))
    parts = []
    for start in range(0, len(wire), 8):
        receiver.receive_data(wire[start : start + 8])
        for event in receiver.events():
            assert isinstance(event, TextMessage)
            parts.append(event.data)
            if event.message_finished:
                return json.loads("".join(parts))
    raise AssertionError("未收到完整的 JSON 消息")


def lookup(query: dict) -> dict:
    sku = query["sku"]
    if sku not in STOCK:
        return {"sku": sku, "error": "商品不存在"}
    return {"sku": sku, "quantity": STOCK[sku]}


def main() -> None:
    client = WSConnection(ConnectionType.CLIENT)
    server = WSConnection(ConnectionType.SERVER)

    server.receive_data(client.send(Request(host="example.test", target="/stock")))
    (request,) = server.events()
    assert isinstance(request, Request) and request.target == "/stock"
    client.receive_data(server.send(AcceptConnection()))
    (accepted,) = client.events()
    assert isinstance(accepted, AcceptConnection)
    print("库存查询已连接", request.target)

    for sku, expected in [("PEN-01", 12), ("BOOK-02", 0), ("BOX-03", None)]:
        query = transfer_json(client, server, {"sku": sku})
        reply = transfer_json(server, client, lookup(query))
        assert reply["sku"] == sku
        if "error" in reply:
            assert expected is None and reply["error"] == "商品不存在"
            print(sku, reply["error"])
        else:
            assert reply["quantity"] == expected
            print(sku, "库存", reply["quantity"])

    # 查询结束后由客户端发起关闭，服务端显式应答。
    server.receive_data(client.send(CloseConnection(code=CloseReason.NORMAL_CLOSURE)))
    (close,) = server.events()
    assert isinstance(close, CloseConnection)
    client.receive_data(server.send(close.response()))
    (ack,) = client.events()
    assert ack == close and close.code == CloseReason.NORMAL_CLOSURE
    assert client.state == server.state == ConnectionState.CLOSED
    print("正常关闭", int(close.code), client.state.name, server.state.name)


if __name__ == "__main__":
    main()
