"""观察空输入、单复数同形词、特殊字符和错误参数类型的处理结果。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入本地包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import inflection


if __name__ == "__main__":
    # 用 repr 显示引号，让空字符串也清晰可见。
    for word in ("", "sheep"):
        print(f"pluralize({word!r}) -> {inflection.pluralize(word)!r}")

    for text in ("!!!", "中文", "  Café  &  Tea!!!  "):
        print(f"parameterize({text!r}) -> {inflection.parameterize(text)!r}")

    try:
        inflection.underscore(None)
    except TypeError as error:
        print(f"underscore(None) -> {type(error).__name__}")
