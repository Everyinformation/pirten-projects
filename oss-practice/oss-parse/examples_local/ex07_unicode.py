"""解析含中文字段名、全角数字和表情符号的商品记录。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 parse。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import parse


@parse.with_pattern(r"\d+")
def unicode_integer(text):
    """匹配 Unicode 十进制数字，包括全角数字。"""
    return int(text)


def main():
    text = "📦商品：乌龙茶，数量：１２"
    basic = parse.parse("📦商品：{商品:w}，数量：{数量:d}", text)
    print("内置 d 匹配全角数字", basic)

    result = parse.parse(
        "📦商品：{商品:w}，数量：{数量:数字}",
        text,
        extra_types={"数字": unicode_integer},
    )
    print("解析结果", result.named)

    # spans 可以直接用于原字符串切片，保留数量转换前的全角写法。
    for field in ("商品", "数量"):
        start, end = result.spans[field]
        print(f"{field}原文 [{start}:{end}] = {text[start:end]}")


if __name__ == "__main__":
    main()
