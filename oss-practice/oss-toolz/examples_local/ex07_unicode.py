"""用 Unicode 规范化后的键对商品标签去重并计数。"""

import sys
import unicodedata
from pathlib import Path

# 直接运行脚本时，优先加载项目根目录下的 toolz。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from toolz import countby, unique


def tag_key(tag):
    """统一全角和半角字母、组合字符及大小写。"""
    return unicodedata.normalize("NFKC", tag).casefold()


def main():
    # Café 的末尾是预组合的 é，另一种写法使用 e 和组合重音符。
    tags = ["茶具Ａ款", "茶具A款", "茶具a款", "Café", "Cafe\u0301", "绿茶", "綠茶"]

    original = list(unique(tags))
    display = list(unique(tags, key=tag_key))
    counts = countby(tag_key, tags)

    assert len(original) == 7
    assert display == ["茶具Ａ款", "Café", "绿茶", "綠茶"]
    assert counts == {"茶具a款": 3, "café": 2, "绿茶": 1, "綠茶": 1}

    print(f"不同标签数 {len(original)} → {len(display)}")
    print("去重后保留首次写法", display)
    print("按规范化后的键计数", counts)


if __name__ == "__main__":
    main()
