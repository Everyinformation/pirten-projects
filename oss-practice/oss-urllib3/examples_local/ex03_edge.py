"""离线验证 parse_url() 对空字符串、特殊字符和端口边界的处理。"""

import sys
from pathlib import Path


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ex01_basic import load_local_urllib3

    urllib3 = load_local_urllib3()
    parse_url = urllib3.util.parse_url

    # 空 URL 没有主机和路径，但请求路径默认取根路径。
    empty = parse_url("")
    assert empty.host is None and empty.path is None
    assert empty.request_uri == "/"
    print(f"空输入  host={empty.host}  path={empty.path}  请求目标={empty.request_uri}")

    # 空格和中文会被编码，片段标识符不进入请求目标。
    special = parse_url("https://example.invalid/a b?q=茶#top")
    assert special.request_uri == "/a%20b?q=%E8%8C%B6"
    assert special.fragment == "top"
    print("请求目标", special.request_uri)
    print("片段", special.fragment)

    # 对比端口上限和刚好超出上限的输入。
    upper = parse_url("https://example.invalid:65535/")
    assert upper.port == 65535
    print("端口上限", upper.port)

    try:
        parse_url("https://example.invalid:65536/")
    except urllib3.exceptions.LocationParseError as error:
        print("端口越界", type(error).__name__, error.location)
    else:
        raise AssertionError("端口 65536 应触发 LocationParseError")


if __name__ == "__main__":
    main()
