"""观察 attrs 如何校验标签的类型和长度边界。"""

import sys
from pathlib import Path

# 优先从本项目的 src 目录导入 attrs 和 attr。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from attrs import define, field, validators


@define
class Tag:
    text: str = field(
        validator=[
            validators.instance_of(str),
            validators.min_len(1),
            validators.max_len(3),
        ]
    )


if __name__ == "__main__":
    for value in ("", " \t ", "雪", "雪\n★", "abcd", None, 42):
        try:
            tag = Tag(value)
        except (TypeError, ValueError) as exc:
            print(f"{value!r} -> {type(exc).__name__}: {exc.args[0]}")
        else:
            print(f"{value!r} -> {tag!r}")
