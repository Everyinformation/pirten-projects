"""库存报表：用不可变的筛选条件缓存同一批库存数据的汇总结果。"""

import sys
from pathlib import Path

# 优先使用本项目的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from frozendict import frozendict


# 模拟库存快照，每行依次是仓库、商品和库存件数。
STOCK = (
    ("东仓", "笔记本", 12),
    ("东仓", "铅笔", 30),
    ("西仓", "笔记本", 9),
    ("东仓", "笔记本", 8),
)


def stock_total(filters):
    return sum(
        quantity
        for warehouse, product, quantity in STOCK
        if warehouse == filters["warehouse"] and product == filters["product"]
    )


def main():
    east = frozendict(warehouse="东仓", product="笔记本")
    west = east.set("warehouse", "西仓")
    # 再次查询东仓，这次用户先选商品，再选仓库。
    east_again = frozendict(product="笔记本", warehouse="东仓")

    cache = {}
    for filters in (east, west, east_again):
        if filters in cache:
            source = "命中缓存"
        else:
            cache[filters] = stock_total(filters)
            source = "按明细汇总"

        print(filters["warehouse"], filters["product"], cache[filters], "件", source)

    assert east["warehouse"] == "东仓" and west["warehouse"] == "西仓"
    assert cache[east] == 20 and cache[west] == 9
    assert east_again == east and len(cache) == 2


if __name__ == "__main__":
    main()
