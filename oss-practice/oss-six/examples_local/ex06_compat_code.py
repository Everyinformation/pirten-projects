# -*- coding: utf-8 -*-
"""按编号打印同时包含 Unicode 文本和 UTF-8 字节串的菜单。"""

import os
import sys

# 优先导入项目根目录的 six.py。
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import six


def print_menu(menu):
    for number, name in sorted(six.iteritems(menu)):
        six.print_(number, six.ensure_text(name), sep=u" · ")


if __name__ == "__main__":
    print_menu({2: u"绿茶", 1: b"caf\xc3\xa9"})
