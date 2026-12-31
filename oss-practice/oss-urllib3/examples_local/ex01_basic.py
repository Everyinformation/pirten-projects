"""离线演示一次 GET 请求，以及如何读取状态码、响应头和正文。"""

import sys
from io import BytesIO
from pathlib import Path
from types import ModuleType
from unittest.mock import patch


def load_local_urllib3():
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))

    # 源码目录可能缺少构建时生成的版本文件，只在内存中提供占位版本。
    if not (src / "urllib3" / "_version.py").is_file():
        version = ModuleType("urllib3._version")
        version.__version__ = "0+local"
        sys.modules[version.__name__] = version

    # 跳过导入时的 IPv6 套接字探测。
    with patch("socket.has_ipv6", False):
        import urllib3

    if Path(urllib3.__file__).resolve() != src / "urllib3" / "__init__.py":
        raise ImportError("未加载项目中的 src/urllib3")
    return urllib3


def main():
    urllib3 = load_local_urllib3()

    # 只模拟底层连接。请求构造和响应解析都由本地 urllib3 完成。
    with patch("urllib3.util.connection.create_connection") as connect:
        connect.return_value.makefile.return_value = BytesIO(
            b"HTTP/1.1 200 OK\r\n"
            b"Content-Type: text/plain; charset=utf-8\r\n"
            b"Connection: close\r\n\r\n"
            b"Hello, urllib3!"
        )

        with urllib3.PoolManager() as http:
            response = http.request("GET", "http://example.invalid/hello")
            print("状态码", response.status)
            print("内容类型", response.headers["Content-Type"])
            print("正文", response.data.decode("utf-8"))


if __name__ == "__main__":
    main()
