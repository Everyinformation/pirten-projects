"""库存看板：在一条 HTTP/2 连接上获取库存和目标数量，生成补货清单。"""

import json
import sys
from pathlib import Path


def serve(server, request_bytes: bytes) -> bytes:
    """模拟两个 JSON 接口，让较晚请求的目标数量先返回。"""
    from h2.events import RequestReceived

    stock = {"铅笔": 8, "橡皮": 12, "笔记本": 3}
    targets = {"铅笔": 20, "橡皮": 10, "笔记本": 8}
    streams = {}
    for event in server.receive_data(request_bytes):
        if isinstance(event, RequestReceived):
            streams[dict(event.headers)[":path"]] = event.stream_id

    stock_id = streams["/api/stock"]
    targets_id = streams["/api/targets"]
    headers = [(":status", "200"), ("content-type", "application/json")]
    data = json.dumps(stock, ensure_ascii=False).encode("utf-8")
    split = len(data) // 2
    server.send_headers(stock_id, headers)
    server.send_data(stock_id, data[:split])

    # 库存只发了一半，此时另一条流可以独立完成。
    server.send_headers(targets_id, headers)
    server.send_data(targets_id, json.dumps(targets, ensure_ascii=False).encode("utf-8"), end_stream=True)
    server.send_data(stock_id, data[split:], end_stream=True)
    return server.data_to_send()


def main() -> None:
    from h2.config import H2Configuration
    from h2.connection import H2Connection
    from h2.events import DataReceived, ResponseReceived, StreamEnded

    client = H2Connection(config=H2Configuration(header_encoding="utf-8"))
    server = H2Connection(config=H2Configuration(client_side=False, header_encoding="utf-8"))
    client.initiate_connection()
    server.initiate_connection()
    server.receive_data(client.data_to_send())
    client.receive_data(server.data_to_send())

    # 两个请求都发出后再读取响应，记录每条流对应的接口。
    paths = {}
    bodies = {}
    for path in ("/api/stock", "/api/targets"):
        stream_id = client.get_next_available_stream_id()
        paths[stream_id] = path
        bodies[stream_id] = bytearray()
        client.send_headers(stream_id, [
            (":method", "GET"),
            (":scheme", "https"),
            (":authority", "store.example.test"),
            (":path", path),
        ], end_stream=True)
        print(f"流 {stream_id} 发出 GET {path}")

    responses = {}
    response_bytes = serve(server, client.data_to_send())
    for event in client.receive_data(response_bytes):
        if isinstance(event, ResponseReceived):
            status = dict(event.headers)[":status"]
            if status != "200":
                raise RuntimeError(f"{paths[event.stream_id]} 返回 HTTP {status}")
        elif isinstance(event, DataReceived):
            bodies[event.stream_id].extend(event.data)
            client.acknowledge_received_data(event.flow_controlled_length, event.stream_id)
        elif isinstance(event, StreamEnded):
            # 同一条流的 JSON 可能跨多个 DATA 帧，收齐后再解码。
            path = paths[event.stream_id]
            responses[path] = json.loads(bodies.pop(event.stream_id))
            print(f"流 {event.stream_id} 收齐 {path}")

    assert list(responses) == ["/api/targets", "/api/stock"]
    assert not bodies
    stock = responses["/api/stock"]
    targets = responses["/api/targets"]
    orders = {item: goal - stock[item] for item, goal in targets.items() if stock[item] < goal}
    assert orders == {"铅笔": 12, "笔记本": 5}
    print("补货清单")
    for item, amount in orders.items():
        print(f"  {item}现有 {stock[item]} 件，目标 {targets[item]} 件，需补 {amount} 件")
    print(f"合计补货 {sum(orders.values())} 件")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ex01_basic import use_local_sources

    use_local_sources()
    main()
