"""只准备 GET 请求，离线验证查询参数的边界情况和输入错误。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import requests


def main():
    url = "https://example.invalid/search"

    empty = requests.Request("GET", url, params={}).prepare()
    assert empty.url == url
    print("空参数字典", empty.path_url)

    # 空字符串和 0 会保留，None 会被略过。
    params = {"q": "", "category": None, "page": 0}
    values = requests.Request("GET", url, params=params).prepare()
    assert values.path_url == "/search?q=&page=0"
    print("空字符串、None 和 0", values.path_url)

    special = requests.Request("GET", url, params={"q": "茶 & C++"}).prepare()
    assert special.path_url == "/search?q=%E8%8C%B6+%26+C%2B%2B"
    print("特殊字符", special.path_url)

    try:
        requests.Request("GET", "example.invalid/search").prepare()
    except requests.exceptions.MissingSchema as error:
        print("URL 缺少协议", type(error).__name__)
    else:
        raise AssertionError("预期抛出 MissingSchema")

    try:
        requests.Request("GET", url, headers={"Accept": " text/plain"}).prepare()
    except requests.exceptions.InvalidHeader as error:
        print("请求头值以空格开头", type(error).__name__)
    else:
        raise AssertionError("预期抛出 InvalidHeader")


if __name__ == "__main__":
    main()
