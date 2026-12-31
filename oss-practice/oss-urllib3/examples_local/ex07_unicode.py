"""离线演示中文、空格、加号和 emoji 在 URL 查询串及 JSON 中的往返。"""

import json
import sys
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit


def echo_response(request_bytes):
    """从实际请求行取出查询词，模拟服务端以 UTF-8 JSON 原样返回。"""
    target = request_bytes.split(b" ", 2)[1].decode("ascii")
    params = parse_qs(urlsplit(target).query, errors="strict")
    body = json.dumps({"回显": params["q"][0]}, ensure_ascii=False).encode("utf-8")
    return BytesIO(
        b"HTTP/1.1 200 OK\r\n"
        b"Content-Type: application/json; charset=utf-8\r\n"
        b"Connection: close\r\n\r\n" + body
    )


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ex01_basic import load_local_urllib3

    urllib3 = load_local_urllib3()
    query = "绿茶 + 🍋"
    sent = BytesIO()
    with patch("urllib3.util.connection.create_connection") as connect:
        sock = connect.return_value
        sock.sendall.side_effect = sent.write
        sock.makefile.side_effect = lambda mode: echo_response(sent.getvalue())

        with urllib3.PoolManager() as http:
            response = http.request(
                "GET", "http://example.invalid/search", fields={"q": query}
            )

    request_line = sent.getvalue().split(b"\r\n", 1)[0].decode("ascii")
    echoed = response.json()["回显"]
    assert "+%2B+" in request_line
    assert echoed == query
    print("原始查询", query)
    print(f"查询词长度 {len(query)} 个码点，{len(query.encode('utf-8'))} 个 UTF-8 字节")
    print("请求行", request_line)
    print("JSON 回显", echoed)


if __name__ == "__main__":
    main()
