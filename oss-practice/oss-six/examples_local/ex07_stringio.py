# -*- coding: utf-8 -*-
"""比较文本流、字节流和 cStringIO 兼容别名。"""

import os
import sys
from contextlib import closing

# 优先导入项目根目录的 six.py。
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import six
from six.moves import cStringIO


def round_trip(stream_type, value):
    with closing(stream_type()) as stream:
        stream.write(value)
        stream.seek(0)
        return stream.read()


if __name__ == "__main__":
    text = u"café"
    six.print_("six.StringIO =", repr(round_trip(six.StringIO, text)))
    six.print_("six.BytesIO =", repr(round_trip(six.BytesIO, text.encode("utf-8"))))
    six.print_("cStringIO =", repr(round_trip(cStringIO, "six")))
    six.print_("cStringIO is six.StringIO =", cStringIO is six.StringIO)
