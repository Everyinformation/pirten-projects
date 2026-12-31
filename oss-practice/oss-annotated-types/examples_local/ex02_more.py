"""用 Interval 组合不含端点的下界和包含端点的上界。"""

import sys
from pathlib import Path
from typing import Annotated, get_args

# 直接运行此脚本时，优先导入项目根目录下的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from annotated_types import Gt, Interval, Le

Count = Annotated[int, Interval(gt=4, le=10)]


def main() -> None:
    _, interval = get_args(Count)
    lower, upper = interval
    assert (lower, upper) == (Gt(4), Le(10))
    print(f"展开后的约束：{lower} 和 {upper}")

    # 显式检查两个端点、区间内的值和超过上界的值。
    for value, expected in [(4, False), (5, True), (10, True), (11, False)]:
        result = lower.gt < value <= upper.le
        print(f"{lower.gt} < {value} <= {upper.le}：{result}")
        assert result == expected


if __name__ == "__main__":
    main()
