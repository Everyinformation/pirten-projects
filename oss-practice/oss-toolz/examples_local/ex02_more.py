"""按商品汇总已付款的销量，找出销量最高的两种商品。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先加载项目根目录下的 toolz。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from toolz import curried, pipe, topk


def add_quantity(total, order):
    return total + order["qty"]


def main():
    orders = [
        {"item": "铅笔", "qty": 2, "paid": True},
        {"item": "橡皮", "qty": 1, "paid": True},
        {"item": "直尺", "qty": 4, "paid": True},
        {"item": "橡皮", "qty": 8, "paid": False},
        {"item": "铅笔", "qty": 3, "paid": True},
    ]

    # pipe 从左到右传递数据，每种商品的销量都从 0 开始累加。
    totals = pipe(
        orders,
        curried.filter(lambda order: order["paid"]),
        curried.reduceby("item", add_quantity, init=0),
    )
    # totals.items() 产生 (商品, 销量) 对，索引 1 对应销量。
    best = topk(2, totals.items(), key=1)

    assert totals == {"铅笔": 5, "橡皮": 1, "直尺": 4}
    assert best == (("铅笔", 5), ("直尺", 4))
    print("已付款销量", totals)
    print("销量前两名", best)


if __name__ == "__main__":
    main()
