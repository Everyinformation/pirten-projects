"""检查空标题、特殊字符和截断长度的边界行为。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from boltons.strutils import ellipsize, slugify


def main():
    # 用 repr 显示空字符串和空白字符。
    for text, expected in [
        ("", ""),
        ("  !!!  ", "_"),
        ("Café / Python，入门!", "café_python，入门"),
    ]:
        result = slugify(text)
        assert result == expected
        print(f"slugify({text!r}) -> {result!r}")

    title = "学习笔记"
    for limit, expected in [(4, title), (3, "学习…")]:
        result = ellipsize(title, max_len=limit)
        assert result == expected
        print(f"ellipsize({title!r}, max_len={limit}) -> {result!r}")

    # 长度上限必须大于省略号本身的长度。
    try:
        ellipsize(title, max_len=1)
    except ValueError as exc:
        print(f"ellipsize({title!r}, max_len=1) -> {type(exc).__name__}: {exc}")
    else:
        raise AssertionError("max_len=1 应触发 ValueError")


if __name__ == "__main__":
    main()
