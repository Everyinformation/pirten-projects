"""把文章标题转换成网址片段，并缓存转换结果。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入 boltons。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from boltons.cacheutils import LRU
from boltons.strutils import slugify


def main():
    # 首次查找标题时，LRU 调用 slugify(title) 并保存结果。
    slugs = LRU(on_miss=slugify)
    for title in ["Hello, World!", "Python Basics", "Hello, World!"]:
        print(f"{title} -> {slugs[title]}")
    print(f"缓存命中 {slugs.hit_count} 次，未命中 {slugs.miss_count} 次")


if __name__ == "__main__":
    main()
