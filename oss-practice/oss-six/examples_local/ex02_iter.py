# -*- coding: utf-8 -*-
"""演示字典迭代器和跨版本取下一项的写法。"""

from __future__ import print_function

import os
import sys

# 优先导入项目根目录的 six.py。
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import six


if __name__ == "__main__":
    data = {"a": 10, "b": 20, "c": 30}
    print("list(six.iteritems(data)) =", list(six.iteritems(data)))
    print("list(six.iterkeys(data)) =", list(six.iterkeys(data)))
    print("list(six.itervalues(data)) =", list(six.itervalues(data)))

    # 在同一个迭代器上依次取值，观察剩余的键值对。
    items = six.iteritems(data)
    print("six.next(items) =", six.next(items))
    print("next(items) =", next(items))
    print("list(items) =", list(items))
