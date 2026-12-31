# -*- coding: utf-8 -*-
"""用 six.print_ 控制输出目标、分隔符和结尾。"""

import os
import sys

# 优先导入项目根目录的 six.py。
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import six


if __name__ == "__main__":
    buffer = six.StringIO()
    six.print_("apples", 3, file=buffer, sep="=", end=", ")
    six.print_("pears", 2, file=buffer, sep="=")

    # 用 repr 显示第二次输出末尾的默认换行符。
    six.print_("buffer =", repr(buffer.getvalue()))
