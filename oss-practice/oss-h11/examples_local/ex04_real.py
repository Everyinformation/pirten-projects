"""用一条内存中的 HTTP/1.1 连接查询两次模拟库存。"""

import json
import sys
from http import HTTPStatus
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import h11


INVENTORY = {
    b"/stock/pen": {"name": "中性笔", "quantity": 12},
    b"/stock/paper": {"name": "打印纸", "quantity": 0},
}


def serve_stock(server, request_bytes):
    """接收一条无正文的 GET 请求，返回完整的 JSON 响应字节。"""
    server.receive_data(request_bytes)
    request = server.next_event()
    end = server.next_event()
    assert isinstance(request, h11.Request) and request.method == b"GET"
    assert isinstance(end, h11.EndOfMessage)

    item = INVENTORY.get(request.target)
    if item is None:
        status = HTTPStatus.NOT_FOUND
        payload = {"error": "商品不存在"}
    else:
        status = HTTPStatus.OK
        payload = item

    # Content-Length 计量的是编码后的字节数，中文字符会占多个字节。
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    response = h11.Response(
        status_code=status,
        reason=status.phrase,
        headers=[
            ("Content-Type", "application/json"),
            ("Content-Length", str(len(body))),
        ],
    )
    return (
        server.send(response)
        + server.send(h11.Data(data=body))
        + server.send(h11.EndOfMessage())
    )


def query_stock(client, server, path):
    request = h11.Request(
        method="GET", target=path, headers=[("Host", "inventory.test")]
    )
    request_bytes = client.send(request) + client.send(h11.EndOfMessage())
    client.receive_data(serve_stock(server, request_bytes))

    response = client.next_event()
    assert isinstance(response, h11.Response)
    body = bytearray()
    while True:
        event = client.next_event()
        if isinstance(event, h11.EndOfMessage):
            break
        if not isinstance(event, h11.Data):
            raise RuntimeError(f"收到意外事件 {event!r}")
        body.extend(event.data)

    headers = dict(response.headers)
    assert headers[b"content-type"] == b"application/json"
    assert int(headers[b"content-length"]) == len(body)
    print(f"GET {path} -> {response.status_code} {response.reason.decode('ascii')}")
    print(body.decode("utf-8"))
    return response.status_code, json.loads(body)


def main():
    client = h11.Connection(h11.CLIENT)
    server = h11.Connection(h11.SERVER)

    result = query_stock(client, server, "/stock/pen")
    assert result == (200, {"name": "中性笔", "quantity": 12})

    # 双方都完成上一轮后，复用同一对 Connection。
    for conn in (client, server):
        assert conn.our_state is conn.their_state is h11.DONE
        conn.start_next_cycle()

    result = query_stock(client, server, "/stock/eraser")
    assert result == (404, {"error": "商品不存在"})


if __name__ == "__main__":
    main()
