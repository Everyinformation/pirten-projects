"""用默认参数把标题转换成 slug。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本项目的 slugify 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slugify import slugify


if __name__ == "__main__":
    print(slugify("Hello, World!"))
    print(slugify("  Python   3: Getting Started  "))
