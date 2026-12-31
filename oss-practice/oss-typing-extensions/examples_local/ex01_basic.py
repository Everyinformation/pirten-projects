"""用光标移动演示 TypedDict、Protocol 和 Self。"""

import sys
from pathlib import Path

# 优先加载当前项目的 src/typing_extensions.py。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from typing_extensions import Protocol, Self, TypedDict


class Point(TypedDict):
    x: int
    y: int


class HasPosition(Protocol):
    position: Point


class Cursor:
    def __init__(self) -> None:
        self.position: Point = {"x": 0, "y": 0}

    def move(self, dx: int, dy: int) -> Self:
        self.position["x"] += dx
        self.position["y"] += dy
        return self


def show_position(obj: HasPosition) -> None:
    point = obj.position
    print(f"坐标 ({point['x']}, {point['y']})")


if __name__ == "__main__":
    cursor = Cursor()
    show_position(cursor)
    show_position(cursor.move(2, 3).move(1, -1))
