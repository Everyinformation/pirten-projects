"""观察 slugify 对空输入、特殊字符、无效字节和错误类型的处理。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本项目的 slugify 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slugify import slugify


if __name__ == "__main__":
    for text in ("", " \t\n", "!@#$%", "A...B___C", b"ab\xffcd"):
        # 用 repr 显示空字符串和不可见字符。
        print(f"{text!r} -> {slugify(text)!r}")

    try:
        slugify(None)
    except TypeError as error:
        print(f"None -> TypeError: {error}")
