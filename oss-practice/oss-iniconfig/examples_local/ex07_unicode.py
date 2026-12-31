"""演示中文配置、全角空格和 Unicode 键名的规范化。"""

import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from iniconfig import IniConfig


def main() -> None:
    # 节名两侧的 \u3000 表示全角空格。
    data = """[\u3000菜单\u3000]
今日推荐 = 桂花乌龙茶 🍵
café = 咖啡 ☕
"""
    config = IniConfig.parse("menu.ini", data=data, strip_section_whitespace=True)
    menu = config["菜单"]
    assert menu["今日推荐"] == "桂花乌龙茶 🍵"
    print(f"[{menu.name}] 今日推荐 = {menu['今日推荐']}")

    # 配置中的 é 是单个字符，查询时用 e 加组合重音符。
    query = "cafe\u0301"
    direct = menu.get(query)
    normalized = unicodedata.normalize("NFC", query)
    assert direct is None
    assert menu[normalized] == "咖啡 ☕"
    print(f"直接查询 {query!a} 得到 {direct}")
    print(f"NFC 规范化后查询 {normalized!a} 得到 {menu[normalized]}")


if __name__ == "__main__":
    main()
