"""从模拟的 JSON 订单中读取商品明细，校验后计算总价。"""

import json
import sys
from pathlib import Path
from typing import Annotated, TypedDict

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from typeguard import CollectionCheckStrategy, NoBool, TypeCheckError, check_type


class OrderItem(TypedDict):
    sku: str
    quantity: Annotated[int, NoBool]
    unit_price_fen: Annotated[int, NoBool]


class Order(TypedDict):
    items: list[OrderItem]


def order_total_fen(payload: str) -> int:
    order = check_type(
        json.loads(payload),
        Order,
        argname="order",
        collection_check_strategy=CollectionCheckStrategy.ALL_ITEMS,
    )

    # 类型检查通过后，再检查数量和价格的业务规则。
    if not order["items"]:
        raise ValueError("订单至少需要一件商品")

    total = 0
    for item in order["items"]:
        if item["quantity"] <= 0:
            raise ValueError(f"{item['sku']} 的数量必须大于 0")
        if item["unit_price_fen"] < 0:
            raise ValueError(f"{item['sku']} 的单价不能为负数")
        total += item["quantity"] * item["unit_price_fen"]

    return total


def main() -> None:
    orders = [
        """{"items": [
            {"sku": "PEN", "quantity": 2, "unit_price_fen": 350},
            {"sku": "BOOK", "quantity": 1, "unit_price_fen": 1299}
        ]}""",
        """{"items": [
            {"sku": "PEN", "quantity": 2, "unit_price_fen": 350},
            {"sku": "BOOK", "quantity": "1", "unit_price_fen": 1299}
        ]}""",
        '{"items": [{"sku": "PEN", "quantity": 0, "unit_price_fen": 350}]}',
    ]
    for number, payload in enumerate(orders, start=1):
        try:
            total = order_total_fen(payload)
        except (TypeCheckError, ValueError) as exc:
            print(f"订单 {number} 未通过校验（{type(exc).__name__}）{exc}")
        else:
            yuan, fen = divmod(total, 100)
            print(f"订单 {number} 应付 {yuan}.{fen:02d} 元")


if __name__ == "__main__":
    main()
