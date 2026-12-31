"""离线演示中文域名、路径、查询参数和响应正文的编码。"""

import sys
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import requests


def main():
    # 仅准备请求，不解析 DNS 或发送请求。
    request = requests.Request(
        "GET", "https://例子.invalid/搜索", params={"q": "蓝色 铅笔"}
    ).prepare()
    parts = urlsplit(request.url)
    query = parse_qs(parts.query)
    assert request.url.isascii()
    assert parts.hostname.encode("ascii").decode("idna") == "例子.invalid"
    assert unquote(parts.path) == "/搜索"
    assert query == {"q": ["蓝色 铅笔"]}
    print("编码后的地址", request.url)
    print("还原的搜索词", query["q"][0])

    # 同一句中文用两种字符集传输，按响应头声明的编码还原。
    message = "蓝色铅笔库存 8 支"
    for charset in ("utf-8", "gb18030"):
        with BytesIO(message.encode(charset)) as stream:
            response = requests.Response()
            response.status_code = 200
            response.raw = stream
            response.headers["Content-Type"] = f"text/plain; charset={charset}"
            response.encoding = requests.utils.get_encoding_from_headers(
                response.headers
            )
            text = response.text
            assert text == message
            print(response.encoding, len(response.content), "字节", text)


if __name__ == "__main__":
    main()
