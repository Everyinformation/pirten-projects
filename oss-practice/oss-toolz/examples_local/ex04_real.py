"""根据文具店的待发货订单和现有库存，生成补货清单。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先加载项目根目录下的 toolz。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from toolz import merge_with, valfilter


def restock_plan(stock, pending_orders):
    """按商品汇总需求，只列出库存不足的商品及其缺口。"""
    demand = merge_with(sum, pending_orders)
    gaps = {
        item: quantity - stock.get(item, 0)
        for item, quantity in demand.items()
    }
    return valfilter(lambda gap: gap > 0, gaps)


def main():
    # 每个字典代表一笔待发货订单，库存表中缺失的商品按零库存处理。
    stock = {"铅笔": 5, "橡皮": 4, "直尺": 6}
    pending_orders = [
        {"铅笔": 4, "橡皮": 2},
        {"铅笔": 3, "直尺": 1},
        {"橡皮": 2, "笔记本": 3},
    ]

    plan = restock_plan(stock, pending_orders)
    assert plan == {"铅笔": 2, "笔记本": 3}
    assert restock_plan(stock, []) == {}

    print("待发货订单补货清单（按缺口降序）")
    ranked = sorted(plan.items(), key=lambda pair: pair[1], reverse=True)
    for item, quantity in ranked:
        print(f"{item} 需补 {quantity} 件")
    print(f"合计 {len(plan)} 种商品，{sum(plan.values())} 件")


if __name__ == "__main__":
    main()
