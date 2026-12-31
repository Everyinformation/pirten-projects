"""比较全角输入、中文单位和带 ANSI 样式的中文文本。"""

import sys
from pathlib import Path
from unicodedata import normalize

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from humanfriendly import InvalidSize, parse_size
from humanfriendly.terminal import ansi_strip, ansi_width, ansi_wrap
from humanfriendly.text import tokenize


def show_size(text):
    try:
        result = f"{parse_size(text)} 字节"
    except InvalidSize:
        result = "InvalidSize"
    print(f"{text} -> {tokenize(text)} -> {result}")


def main():
    # 全角数字可以直接解析。全角拉丁字母和空格可用 NFKC 转为半角。
    show_size("３２ MiB")
    full_width = "３２\u3000ＭｉＢ"
    show_size(full_width)
    show_size(normalize("NFKC", full_width))
    show_size("３２ 兆字节")

    label = ansi_wrap("备份完成", color="green")
    print("去除样式后", ansi_strip(label))
    print("ansi_width() 返回", ansi_width(label))


if __name__ == "__main__":
    main()
