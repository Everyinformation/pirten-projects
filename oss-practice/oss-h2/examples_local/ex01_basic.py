"""在内存中完成一次 HTTP/2 GET 请求和响应。"""

import sys
from pathlib import Path
from types import ModuleType


def main() -> None:
    from h2.config import H2Configuration
    from h2.connection import H2Connection
    from h2.events import DataReceived, RequestReceived, ResponseReceived, StreamEnded

    client = H2Connection(config=H2Configuration(header_encoding="utf-8"))
    server = H2Connection(config=H2Configuration(client_side=False, header_encoding="utf-8"))

    # 直接把一端生成的字节交给另一端，交换连接前言和初始设置。
    client.initiate_connection()
    server.initiate_connection()
    server.receive_data(client.data_to_send())
    client.receive_data(server.data_to_send())

    # GET 没有请求体，发送完首部就结束客户端的发送方向。
    stream_id = client.get_next_available_stream_id()
    headers = [
        (":method", "GET"),
        (":scheme", "https"),
        (":authority", "example.test"),
        (":path", "/"),
    ]
    client.send_headers(stream_id, headers, end_stream=True)

    for event in server.receive_data(client.data_to_send()):
        if isinstance(event, RequestReceived):
            request = dict(event.headers)
            print(f"服务端收到请求（流 {event.stream_id}） {request[':method']} {request[':path']}")
            server.send_headers(event.stream_id, [(":status", "200")])
            server.send_data(event.stream_id, b"Hello, HTTP/2!", end_stream=True)

    for event in client.receive_data(server.data_to_send()):
        if isinstance(event, ResponseReceived):
            print(f"客户端收到响应（流 {event.stream_id}） {dict(event.headers)[':status']}")
        elif isinstance(event, DataReceived):
            print("客户端收到正文", event.data.decode("utf-8"))
            client.acknowledge_received_data(event.flow_controlled_length, event.stream_id)
        elif isinstance(event, StreamEnded):
            print(f"流 {event.stream_id} 的响应结束")


def use_local_sources() -> None:
    """优先加载当前仓库的 h2 和相邻的两个依赖源码包。"""
    root = Path(__file__).resolve().parents[1]
    for name in ("hpack", "hyperframe", "h2"):
        repo = root if name == "h2" else root.parent / f"oss-{name}"
        package = repo / "src" / name
        if name != "h2" and not package.is_dir():
            continue
        sys.path.insert(0, str(package.parent))
        # 未构建的源码缺少 _version.py，在当前进程中提供开发版标记。
        if not (package / "_version.py").exists():
            module = ModuleType(f"{name}._version")
            module.version = "0.0.0-dev"
            sys.modules[module.__name__] = module


if __name__ == "__main__":
    use_local_sources()
    main()
