"""检查一批虚构的饮料补货单，汇总仓库需要准备的箱数。"""

import sys
from pathlib import Path
from typing import Annotated, get_args

# 直接运行此脚本时，优先导入项目根目录下的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from annotated_types import Interval, MultipleOf

OrderQuantity = Annotated[int, Interval(ge=12, le=120), MultipleOf(12)]


def boxes_for(quantity: OrderQuantity) -> int:
    """按注解中的订货范围和每箱瓶数检查订单，返回整箱数。"""
    _, limits, packing = get_args(OrderQuantity)
    if type(quantity) is not int:
        raise ValueError("瓶数必须是整数")
    if not limits.ge <= quantity <= limits.le:
        raise ValueError(f"每单限 {limits.ge} 至 {limits.le} 瓶")

    bottles_per_box = packing.multiple_of
    boxes, remainder = divmod(quantity, bottles_per_box)
    if remainder:
        raise ValueError(f"每箱 {bottles_per_box} 瓶，请按整箱订购")
    return boxes


def main() -> None:
    orders = [24, 18, 0, 132, 120, 12]
    accepted = total_bottles = total_boxes = 0
    for number, quantity in enumerate(orders, start=1):
        try:
            boxes = boxes_for(quantity)
        except ValueError as error:
            print(f"第 {number} 单（{quantity} 瓶）退回：{error}")
            continue
        print(f"第 {number} 单（{quantity} 瓶）通过，备货 {boxes} 箱")
        accepted += 1
        total_bottles += quantity
        total_boxes += boxes

    print(
        f"通过 {accepted} 单，退回 {len(orders) - accepted} 单，"
        f"共备货 {total_boxes} 箱（{total_bottles} 瓶）"
    )
    assert (accepted, total_boxes, total_bottles) == (3, 13, 156)


if __name__ == "__main__":
    main()
