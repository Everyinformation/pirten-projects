"""用 frozen 和 evolve 调整商品数量，保留原来的记录。"""

import sys
from pathlib import Path

# 优先从本项目的 src 目录导入 attrs 和 attr。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from attrs import evolve, field, frozen, validators
from attrs.exceptions import FrozenInstanceError


@frozen
class LineItem:
    product: str
    quantity: int = field(converter=int, validator=validators.gt(0))


if __name__ == "__main__":
    item = LineItem("pencil", "3")

    try:
        item.quantity = 5
    except FrozenInstanceError as exc:
        print("直接赋值失败", type(exc).__name__)

    updated = evolve(item, quantity="5")
    print("原记录", item)
    print("新记录", updated)

    try:
        evolve(item, quantity="0")
    except ValueError as exc:
        print("数量校验失败", exc)
