"""批量核算虚构订单，汇总有效金额并列出需要更正的订单。"""

import sys
from pathlib import Path


# 订单号、单价（分）、数量。用整数分计算，避免浮点舍入误差。
ORDERS = [
    ("A001", 1250, 2),
    ("A002", 800, 0),
    ("A003", -100, 1),
    ("A004", 399, 3),
]


def order_total(unit_price, quantity):
    if unit_price < 0:
        raise ValueError("单价不能为负数")
    if quantity <= 0:
        raise ValueError("数量必须大于零")
    return unit_price * quantity


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from outcome import capture

    # 保留订单号，稍后统一处理每笔订单的计算结果。
    results = [
        (order_id, capture(order_total, price, quantity))
        for order_id, price, quantity in ORDERS
    ]

    total = 0
    rejected = []
    for order_id, result in results:
        try:
            total += result.unwrap()
        except ValueError as exc:
            rejected.append((order_id, str(exc)))

    valid_count = len(results) - len(rejected)
    yuan, cents = divmod(total, 100)
    print(f"有效订单 {valid_count} 笔，合计 {yuan}.{cents:02d} 元")
    print(f"待更正订单 {len(rejected)} 笔")
    for order_id, reason in rejected:
        print(f"  {order_id}  {reason}")


if __name__ == "__main__":
    main()
