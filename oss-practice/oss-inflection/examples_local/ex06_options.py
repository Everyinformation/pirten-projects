"""演示 parameterize 的多字符分隔符和含正则特殊字符的分隔符。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入本地包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import inflection


if __name__ == "__main__":
    text = "!!API v2 / Product_List!!"
    print(f"text = {text!r}")
    # 原始字符串 r"\1" 包含两个字符：反斜杠和数字 1。
    for separator in ("::", ".", r"\1"):
        result = inflection.parameterize(text, separator=separator)
        print(f"separator={separator!r} -> {result}")
