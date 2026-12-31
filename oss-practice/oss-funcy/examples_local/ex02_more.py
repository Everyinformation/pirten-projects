"""按水果名称分组，汇总各批次的到货箱数。"""

import sys
from pathlib import Path


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from funcy import group_by, lmap, partial, walk_values

    deliveries = [("苹果", 3), ("梨", 2), ("苹果", 4), ("梨", 1)]

    # 整数参数表示元组下标。按第 0 项分组，再提取每条记录的第 1 项。
    grouped = group_by(0, deliveries)
    get_counts = partial(lmap, 1)
    counts = walk_values(get_counts, grouped)
    totals = walk_values(sum, counts)

    assert counts == {"苹果": [3, 4], "梨": [2, 1]}
    assert totals == {"苹果": 7, "梨": 3}

    print("到货记录", deliveries)
    print("各批次箱数", dict(counts))
    print("总箱数（按水果）", dict(totals))


if __name__ == "__main__":
    main()
