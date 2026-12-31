# -*- coding: utf-8 -*-
"""通过 six.moves 解析查询参数并给每个标签编号。"""

from __future__ import print_function

import os
import sys

# 优先导入项目根目录的 six.py。
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from six.moves import range, zip
from six.moves.urllib.parse import parse_qs, urlparse


if __name__ == "__main__":
    # 只解析本地字符串，不发送请求。
    parts = urlparse("/books?tag=python&tag=six")
    tags = parse_qs(parts.query)["tag"]
    print("path =", parts.path)
    print("tags =", tags)

    numbers = range(1, len(tags) + 1)
    print("range =", list(numbers))
    print("zip =", list(zip(numbers, tags)))
