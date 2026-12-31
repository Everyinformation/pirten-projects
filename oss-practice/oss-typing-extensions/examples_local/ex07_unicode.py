"""用饮品库存演示 TypedDict 的中文键名和 Unicode 规范化。"""

import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from typing_extensions import TypedDict, get_type_hints


DrinkStock = TypedDict("DrinkStock", {"绿茶": int, "Café": int})


if __name__ == "__main__":
    stock: DrinkStock = {"绿茶": 8, "Café": 5}
    fields = get_type_hints(DrinkStock)
    assert fields == {"绿茶": int, "Café": int}
    print(f"绿茶库存 {stock['绿茶']} 杯，字段类型 {fields['绿茶'].__name__}")

    # 输入的末尾是字母 e 和组合重音符，声明的键名末尾是单个 é。
    raw = "Cafe\u0301"
    normalized = unicodedata.normalize("NFC", raw)
    assert raw not in fields
    assert normalized == "Café" and normalized in fields

    for label, key in (("原始输入", raw), ("NFC 规范化后", normalized)):
        points = " ".join(f"U+{ord(char):04X}" for char in key)
        print(f"{label} {key} ({points})，匹配字段 {key in fields}")
