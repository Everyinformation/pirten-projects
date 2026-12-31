"""比较中文、重音字母和全角字符在命名与 URL 转换中的表现。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入本地包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import inflection


if __name__ == "__main__":
    field = "商品ItemCount"
    print(f"underscore({field!r}) -> {inflection.underscore(field)!r}")

    # 用 repr 显示空串和空格。最后两项使用相同的全角编号。
    for text in ("商品目录", "Café 中文 Menu", "红茶Ａ１２", "绿茶Ａ１２"):
        print(f"transliterate({text!r}) -> {inflection.transliterate(text)!r}")
        print(f"parameterize({text!r}) -> {inflection.parameterize(text)!r}")
