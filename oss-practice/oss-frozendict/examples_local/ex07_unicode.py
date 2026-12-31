"""用中文、表情符号和带重音的商品名查询不可变价目表。"""

import sys
from pathlib import Path
from unicodedata import normalize

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from frozendict import frozendict


def main():
    prices = frozendict({"乌龙茶": 12, "🍋茶": 15, "café": 18})
    assert prices["乌龙茶"] == 12 and prices["🍋茶"] == 15
    print("乌龙茶", prices["乌龙茶"], "元")
    print("🍋茶", prices["🍋茶"], "元")

    # 价目表中的 é 是单个码位，查询中的 e 和组合重音占两个码位。
    query = "cafe\u0301"
    key = normalize("NFC", query)
    assert query not in prices
    assert key == "café" and prices[key] == 18
    print("直接查询", prices.get(query, "未找到"))
    print("NFC 规范化后", key, prices[key], "元")

    # 用规范化后的键调价，避免为同一商品添加第二个条目。
    updated = prices.set(key, 16)
    assert len(updated) == len(prices)
    assert prices["café"] == 18 and updated["café"] == 16
    print("café 调价前后", prices["café"], "元 →", updated["café"], "元")


if __name__ == "__main__":
    main()
