"""用分批记录的到站数据演示 follow、key 和 step 参数。"""

import sys
from pathlib import Path


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from funcy import is_list, ldistinct, lflatten, lmap, lpartition

    # 每条记录为（站名，出发后经过的分钟数）。B 站记录了两次。
    batches = [[("A", 0), ("B", 5)], [("B", 7), ("C", 12), ("D", 18)]]

    # 默认也会展开元组。只展开列表就能保留完整的到站记录。
    flattened = lflatten(batches)
    records = lflatten(batches, follow=is_list)
    assert flattened == ["A", 0, "B", 5, "B", 7, "C", 12, "D", 18]
    assert records == batches[0] + batches[1]
    print("默认展平", flattened)
    print("只展开列表", records)

    # 按站名去重，保留输入中首次出现的记录。
    first_visits = ldistinct(records, key=0)
    assert ldistinct(records) == records
    assert first_visits == [("A", 0), ("B", 5), ("C", 12), ("D", 18)]
    print("各站首次到达", first_visits)

    # 每组两个站名，步长为 1 时相邻两组共享一个站点。
    stops = lmap(0, first_visits)
    pairs = lpartition(2, stops)
    legs = lpartition(2, step=1, seq=stops)
    assert pairs == [["A", "B"], ["C", "D"]]
    assert legs == [["A", "B"], ["B", "C"], ["C", "D"]]
    print("默认分组", pairs)
    print("相邻站点", legs)


if __name__ == "__main__":
    main()
