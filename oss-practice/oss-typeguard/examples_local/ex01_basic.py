"""用 Typeguard 检查函数参数和普通 Python 值。"""

import sys
from pathlib import Path

# 优先导入本项目的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from typeguard import TypeCheckError, check_type, typechecked


@typechecked
def double(n: int) -> int:
    return n * 2


def main() -> None:
    print("double(3) =", double(3))
    try:
        double("3")
    except TypeCheckError as exc:
        print(f'double("3") -> TypeCheckError: {exc}')

    print("check_type([1, 2], list[int]) =", check_type([1, 2], list[int]))
    try:
        check_type(["1", 2], list[int])
    except TypeCheckError as exc:
        print(f'check_type(["1", 2], list[int]) -> TypeCheckError: {exc}')


if __name__ == "__main__":
    main()
