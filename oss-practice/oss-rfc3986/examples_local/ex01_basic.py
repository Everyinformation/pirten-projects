"""用 uri_reference() 拆解 URI，再用 unsplit() 拼回字符串。"""

import sys
from pathlib import Path

# 优先导入本项目 src 目录下的 rfc3986。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rfc3986 import uri_reference


def main():
    ref = uri_reference("https://example.org:8443/docs/start?lang=zh#intro")
    print("scheme =", ref.scheme)
    print("authority =", ref.authority)
    print("host =", ref.host)
    print("port =", ref.port)
    print("path =", ref.path)
    print("query =", ref.query)
    print("fragment =", ref.fragment)
    print("unsplit() =", ref.unsplit())


if __name__ == "__main__":
    main()
