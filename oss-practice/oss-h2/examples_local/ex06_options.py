"""对比客户端拆分 Cookie 和服务端合并 Cookie 的四种组合。"""

import sys
from pathlib import Path


# 仅用虚构的界面选项，不读取浏览器数据。
COOKIE = "layout=grid; theme=light; page=2"


def receive_cookies(*, split: bool, normalize: bool) -> list[str]:
    from h2.config import H2Configuration
    from h2.connection import H2Connection
    from h2.events import RequestReceived, StreamEnded

    client = H2Connection(config=H2Configuration(split_outbound_cookies=split))
    server = H2Connection(config=H2Configuration(
        client_side=False,
        header_encoding="utf-8",
        normalize_inbound_headers=normalize,
    ))
    client.initiate_connection()
    server.initiate_connection()
    server.receive_data(client.data_to_send())
    client.receive_data(server.data_to_send())
    server.receive_data(client.data_to_send())

    stream_id = client.get_next_available_stream_id()
    client.send_headers(stream_id, [
        (":method", "GET"),
        (":scheme", "https"),
        (":authority", "example.test"),
        (":path", "/catalog"),
        ("cookie", COOKIE),
    ], end_stream=True)

    request, end = server.receive_data(client.data_to_send())
    assert isinstance(request, RequestReceived) and isinstance(end, StreamEnded)
    # 同名字段可能出现多次，转成 dict 会丢失前面的值。
    return [value for name, value in request.headers if name == "cookie"]


def main() -> None:
    for split in (False, True):
        for normalize in (False, True):
            values = receive_cookies(split=split, normalize=normalize)
            expected = ["layout=grid", "theme=light", "page=2"] if split and not normalize else [COOKIE]
            assert values == expected
            print(f"客户端拆分={split}，服务端规范化={normalize}，收到 {len(values)} 个 cookie 字段 {values}")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ex01_basic import use_local_sources

    use_local_sources()
    main()
