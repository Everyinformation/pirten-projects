"""用 Annotated 和 Gt 描述正整数，并读取约束。"""

import sys
from pathlib import Path
from typing import Annotated, get_args

# 直接运行此脚本时，优先导入项目根目录下的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from annotated_types import Gt

PositiveInt = Annotated[int, Gt(0)]


def main() -> None:
    base_type, bound = get_args(PositiveInt)
    print(f"基础类型：{base_type.__name__}")
    print(f"约束元数据：{bound}")

    count: PositiveInt = 0  # Python 不会自动检查 Gt(0)。
    print(f"赋值后 count = {count}")
    for value in (count, 1):
        print(f"手动检查 {value} > {bound.gt}：{value > bound.gt}")


if __name__ == "__main__":
    main()
