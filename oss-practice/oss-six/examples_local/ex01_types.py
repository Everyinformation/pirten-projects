"""查看本地 six.py 在 Python 3 下的类型别名。"""

import sys
from pathlib import Path

# 优先导入项目根目录的 six.py。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import six


if __name__ == "__main__":
    print("six.string_types =", six.string_types)
    print("six.integer_types =", six.integer_types)
    print("six.text_type =", six.text_type)
    print("six.binary_type =", six.binary_type)
