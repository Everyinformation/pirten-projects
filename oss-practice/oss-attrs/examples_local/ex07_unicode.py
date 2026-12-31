"""用 attrs 统一中文商品名中的全角字符和组合字符。"""

import sys
import unicodedata
from pathlib import Path

# 优先从本项目的 src 目录导入 attrs 和 attr。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from attrs import asdict, field, frozen, validators


def normalize_name(text: str) -> str:
    return unicodedata.normalize("NFKC", text).strip()


@frozen
class Product:
    品名: str = field(
        converter=normalize_name, validator=validators.min_len(1)
    )


if __name__ == "__main__":
    # U+3000 是全角空格，Ａ４ 使用全角字母和数字。
    raw = "\u3000Ａ４笔记本📘\u3000"
    item = Product(品名=raw)
    print("原始输入", repr(raw))
    print("规范化后", asdict(item))
    print("与半角写法相等", item == Product(品名="A4笔记本📘"))

    # U+0301 是附加在前一个字母上的尖音符。
    decomposed = Product("Cafe\u0301 咖啡豆")
    composed = Product("Café 咖啡豆")
    print("两种重音写法相等", decomposed == composed)

    try:
        Product(品名="\u3000")
    except ValueError as exc:
        print("纯全角空格校验失败", type(exc).__name__)
