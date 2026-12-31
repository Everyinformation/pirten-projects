"""用 OrderedMultiDict 保留查询参数中的重复键及其顺序。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入 boltons。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from boltons.dictutils import OrderedMultiDict


def main():
    # 用键值对列表表示查询串 tag=python&sort=new&tag=tools。
    pairs = [("tag", "python"), ("sort", "new"), ("tag", "tools")]
    params = OrderedMultiDict(pairs)

    latest = params.items(multi=False)
    all_pairs = params.items(multi=True)
    grouped = params.todict(multi=True)

    assert latest == [("tag", "tools"), ("sort", "new")]
    assert all_pairs == pairs
    assert grouped == {"tag": ["python", "tools"], "sort": ["new"]}

    print("items(multi=False)", latest)
    print("items(multi=True)", all_pairs)
    print("todict(multi=True)", grouped)


if __name__ == "__main__":
    main()
