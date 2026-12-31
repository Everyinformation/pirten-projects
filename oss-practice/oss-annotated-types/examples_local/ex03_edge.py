"""观察空字符串、Unicode 数字和错误类型在两项约束下的表现。"""

import sys
from pathlib import Path
from typing import Annotated, get_args

# 直接运行此脚本时，优先导入项目根目录下的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from annotated_types import Len, Predicate

ShortDigits = Annotated[str, Len(0, 3), Predicate(str.isdigit)]


def main() -> None:
    _, length, digits = get_args(ShortDigits)
    # 每组依次为输入、预期长度检查结果、预期谓词结果。
    cases = [
        ("", True, False),
        ("123", True, True),
        ("１２３", True, True),
        ("²", True, True),
        ("1 2", True, False),
        ("1234", False, True),
    ]
    for value, expected_length, expected_digits in cases:
        length_ok = length.min_length <= len(value) <= length.max_length
        digits_ok = digits.func(value)
        print(f"{value!r}  长度={length_ok}  数字={digits_ok}  通过={length_ok and digits_ok}")
        assert (length_ok, digits_ok) == (expected_length, expected_digits)

    # 直接给字符串谓词传入整数，演示由调用方处理异常。
    try:
        digits.func(123)
    except TypeError:
        print("整数 123 调用 str.isdigit 时触发 TypeError")
    else:
        raise AssertionError("预期 str.isdigit 拒绝整数输入")


if __name__ == "__main__":
    main()
