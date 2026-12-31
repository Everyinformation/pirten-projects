"""用 attrs 定义一个二维坐标点。"""

import sys
from pathlib import Path

# 优先从本项目的 src 目录导入 attrs 和 attr。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from attrs import asdict, define, field


@define
class Point:
    x: int
    y: int = field(default=0)


if __name__ == "__main__":
    point = Point(3)
    print(point)
    print(point == Point(3, 0))
    print(point == Point(3, 4))
    print(asdict(point))
