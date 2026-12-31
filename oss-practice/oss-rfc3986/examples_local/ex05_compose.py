"""用 rfc3986 和 urllib.parse 生成文档搜索的分页链接。"""

import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

# 优先导入本项目 src 目录下的 rfc3986。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rfc3986 import uri_reference


def page_link(url, page):
    """替换页码，保留其他查询参数的顺序、重复项和空值。"""
    ref = uri_reference(url)
    # 用键值对列表保留多个同名的 tag 参数。
    pairs = parse_qsl(ref.query or "", keep_blank_values=True)
    params = [(key, value) for key, value in pairs if key != "page"]
    params.append(("page", str(page)))
    return ref.copy_with(query=urlencode(params)).unsplit()


def main():
    url = (
        "https://docs.example.org/search?"
        "q=URI%20guide&tag=python&tag=web&lang=&page=1#results"
    )
    print("原始链接", url)
    print("第 2 页", page_link(url, 2))


if __name__ == "__main__":
    main()
