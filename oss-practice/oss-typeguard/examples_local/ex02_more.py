"""对比 check_type 的默认抽查和逐项检查。"""

import sys
from pathlib import Path

# 优先导入本项目的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from typeguard import CollectionCheckStrategy, TypeCheckError, check_type


def main() -> None:
    quantities = [1, "2", 3]

    # 默认只检查首项，第二项的字符串会被保留。
    result = check_type(quantities, list[int], argname="quantities")
    print("FIRST_ITEM（默认）通过，返回", result)

    # 用同一份数据逐项检查，错误信息会包含列表名称和下标。
    try:
        check_type(
            quantities,
            list[int],
            argname="quantities",
            collection_check_strategy=CollectionCheckStrategy.ALL_ITEMS,
        )
    except TypeCheckError as exc:
        print(f"ALL_ITEMS -> TypeCheckError: {exc}")
    else:
        raise AssertionError("逐项检查应发现第二项是字符串")


if __name__ == "__main__":
    main()
