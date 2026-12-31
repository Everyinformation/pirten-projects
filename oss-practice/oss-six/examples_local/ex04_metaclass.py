# -*- coding: utf-8 -*-
"""用两种方式指定元类，让它在创建类时添加标签。"""

from __future__ import print_function

import os
import sys

# 优先导入项目根目录的 six.py。
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import six


class LabelMeta(type):
    def __new__(mcls, name, bases, namespace):
        namespace["label"] = name.lower()
        return type.__new__(mcls, name, bases, namespace)


class Item(object):
    pass


class Book(six.with_metaclass(LabelMeta, Item)):
    pass


@six.add_metaclass(LabelMeta)
class Movie(Item):
    pass


if __name__ == "__main__":
    for cls in (Book, Movie):
        print("{}: metaclass={}, base={}, label={}".format(
            cls.__name__, type(cls).__name__, cls.__base__.__name__, cls.label
        ))
