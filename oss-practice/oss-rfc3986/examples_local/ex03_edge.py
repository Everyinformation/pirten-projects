"""观察空引用、特殊字符和非数字端口的解析结果。"""

import sys
from pathlib import Path

# 优先导入本项目 src 目录下的 rfc3986。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rfc3986 import uri_reference, urlparse
from rfc3986.exceptions import InvalidAuthority, InvalidPort


def main():
    # 用 repr 区分缺失的组件和显式给出的空字符串。
    for uri in ("", "?#"):
        ref = uri_reference(uri)
        print(
            f"{uri!r} -> query={ref.query!r}, fragment={ref.fragment!r}, "
            f"unsplit()={ref.unsplit()!r}"
        )

    # 比较空格、Unicode 字符、已有的转义序列和单独的百分号。
    for uri in ("/a b?q=雪", "/a%20b", "/100%"):
        print(f"{uri!r} -> {uri_reference(uri).unsplit()!r}")

    # 同一个非数字端口在两个接口中会触发不同的异常。
    uri = "https://example.org:abc/docs"
    ref = uri_reference(uri)
    print(f"{uri!r} -> authority={ref.authority!r}")
    try:
        ref.authority_info()
    except InvalidAuthority as error:
        print("authority_info() ->", type(error).__name__)

    try:
        urlparse(uri)
    except InvalidPort as error:
        print("urlparse() ->", type(error).__name__)


if __name__ == "__main__":
    main()
