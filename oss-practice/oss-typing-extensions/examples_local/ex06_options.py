"""比较 get_annotations 的 format、eval_str 和 locals 参数。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from typing_extensions import TYPE_CHECKING, Format, get_annotations


if TYPE_CHECKING:
    Stock = dict[str, int]


def total_units(stock: "Stock") -> int:
    return sum(stock.values())


if __name__ == "__main__":
    original = get_annotations(total_units)
    text = get_annotations(total_units, format=Format.STRING)

    # 运行时没有定义 Stock，解析字符串标注时通过 locals 提供它的含义。
    resolved = get_annotations(
        total_units, eval_str=True, locals={"Stock": dict[str, int]}
    )

    assert original == {"stock": "Stock", "return": int}
    assert all(isinstance(value, str) for value in text.values())
    assert resolved == {"stock": dict[str, int], "return": int}

    print("默认读取", original)
    print("字符串格式", text)
    print("解析别名后", resolved)
