"""检查空列表、缺失值、特殊字符和布尔值。"""

import sys
from pathlib import Path
from typing import Annotated

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from typeguard import NoBool, TypeCheckError, check_type


def main() -> None:
    # list[int] 允许空列表，但不接受 None。
    print("check_type([], list[int]) =", check_type([], list[int]))
    try:
        check_type(None, list[int])
    except TypeCheckError as exc:
        print(f"check_type(None, list[int]) -> TypeCheckError: {exc}")
    else:
        raise AssertionError("list[int] 应拒绝 None")

    # 用 repr 显示字符串中保留的换行符和制表符。
    text = "第一行\n第二行\t✓"
    print("check_type(text, str) =", repr(check_type(text, str)))

    # bool 是 int 的子类。使用 NoBool 可以明确排除布尔值。
    print("check_type(True, int) =", check_type(True, int))
    print(
        "check_type(0, Annotated[int, NoBool]) =",
        check_type(0, Annotated[int, NoBool]),
    )
    try:
        check_type(True, Annotated[int, NoBool])
    except TypeCheckError as exc:
        print(f"check_type(True, Annotated[int, NoBool]) -> TypeCheckError: {exc}")
    else:
        raise AssertionError("NoBool 应拒绝 True")


if __name__ == "__main__":
    main()
