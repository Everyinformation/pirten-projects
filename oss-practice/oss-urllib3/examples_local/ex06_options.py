"""离线对比 encode_multipart 和 multipart_boundary 对 POST 表单的影响。"""

import sys
from http.client import parse_headers
from io import BytesIO
from pathlib import Path
from unittest.mock import patch


def capture_form(http, **options):
    """用内存连接收集 urllib3 生成的请求头和请求体。"""
    sent = BytesIO()
    with patch("urllib3.util.connection.create_connection") as connect:
        sock = connect.return_value
        sock.sendall.side_effect = sent.write
        sock.makefile.return_value = BytesIO(
            b"HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n"
        )
        http.request(
            "POST",
            "http://example.invalid/orders",
            fields={"item": "green tea", "qty": "2"},
            **options,
        )

    sent.seek(0)
    sent.readline()  # 跳过请求行
    headers = parse_headers(sent)
    return headers["Content-Type"], sent.read().decode("utf-8")


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ex01_basic import load_local_urllib3

    urllib3 = load_local_urllib3()
    with urllib3.PoolManager() as http:
        # 关闭 multipart，普通表单中的空格会编码成加号。
        content_type, body = capture_form(http, encode_multipart=False)
        assert content_type == "application/x-www-form-urlencoded"
        assert body == "item=green+tea&qty=2"
        print(content_type)
        print(body)

        # 默认启用 multipart。这里固定分隔符，便于重复运行时比对输出。
        content_type, body = capture_form(http, multipart_boundary="demo-form")
        assert content_type == "multipart/form-data; boundary=demo-form"
        assert body.count("--demo-form\r\n") == 2
        assert body.endswith("--demo-form--\r\n")
        print()
        print(content_type)
        print("\n".join(body.splitlines()))


if __name__ == "__main__":
    main()
