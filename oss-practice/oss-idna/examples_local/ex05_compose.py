"""用 urllib.parse 拆分和重组网址，只对主机名进行 IDNA 转换。"""

import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

# 直接运行脚本时，优先从项目根目录导入 idna。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import idna


def main() -> None:
    url = "https://例子.test:8443/docs?lang=zh#intro"
    parts = urlsplit(url)
    assert parts.hostname is not None

    # 示例网址的 netloc 由域名和端口组成。
    ascii_host = idna.encode(parts.hostname, uts46=True).decode("ascii")
    netloc = ascii_host
    if parts.port is not None:
        netloc += f":{parts.port}"
    result = urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))

    print("原始网址", url)
    print("ASCII 主机名", ascii_host)
    print("重组网址", result)
    assert result == "https://xn--fsqu00a.test:8443/docs?lang=zh#intro"
    assert idna.decode(ascii_host) == parts.hostname


if __name__ == "__main__":
    main()
