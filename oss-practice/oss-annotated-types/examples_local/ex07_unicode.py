"""用汉字、带声调的拼音和全角数字演示 Unicode 字符串约束。"""

import sys
from pathlib import Path
from typing import Annotated, get_args
from unicodedata import normalize

# 直接运行此脚本时，优先导入项目根目录下的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from annotated_types import IsAscii, IsDigit, Len

TwoCodePoints = Annotated[str, Len(2, 2)]


def main() -> None:
    _, length = get_args(TwoCodePoints)
    # 拼音 mā 的第二个字母可以写成单个 ā，也可以写成 a 加组合长音符。
    decomposed = "ma\u0304"
    composed = normalize("NFC", decomposed)
    assert composed == "mā"
    for text, expected in [("中文", True), (decomposed, False), (composed, True)]:
        points = " ".join(f"U+{ord(char):04X}" for char in text)
        fits = length.min_length <= len(text) <= length.max_length
        print(f"{text!r}（{points}）长度={len(text)}，满足 Len(2, 2)={fits}")
        assert fits == expected

    _, digit = get_args(IsDigit[str])
    _, ascii_only = get_args(IsAscii[str])
    cases = [("一二", False, False), ("１２", True, False), ("12", True, True)]
    for text, expected_digit, expected_ascii in cases:
        is_digit = digit.func(text)
        is_ascii = ascii_only.func(text)
        print(f"{text!r}  IsDigit={is_digit}，IsAscii={is_ascii}")
        assert (is_digit, is_ascii) == (expected_digit, expected_ascii)


if __name__ == "__main__":
    main()
