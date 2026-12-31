"""用 SimpleCache 缓存中文词条，演示 Unicode 规范化对查询的影响。"""

import sys
import unicodedata
from pathlib import Path

# 优先使用本项目 src 目录下的 CacheLib。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cachelib import SimpleCache


def pinyin_key(pinyin: str) -> str:
    return "拼音/" + unicodedata.normalize("NFC", pinyin)


def main() -> None:
    cache = SimpleCache()
    cache.set("词条/茶🍵", "茶的读音是 chá")
    print("中文和表情符号", cache.get("词条/茶🍵"))

    # á 可以用单个码点表示，也可以写成 a 加组合锐音符。
    composed = "chá"
    decomposed = "cha\u0301"
    cache.set(pinyin_key(composed), "茶 🍵")
    print("两种拼写的码点数", len(composed), len(decomposed))
    print("直接查询分解形式", cache.get("拼音/" + decomposed))
    print("统一为 NFC 后查询", cache.get(pinyin_key(decomposed)))


if __name__ == "__main__":
    main()
