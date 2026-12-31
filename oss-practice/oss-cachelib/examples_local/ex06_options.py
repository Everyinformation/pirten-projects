"""用 SimpleCache 演示清理阈值和不同的缓存有效期。"""

import sys
from datetime import timedelta
from pathlib import Path

# 优先使用本项目 src 目录下的 CacheLib。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cachelib import SimpleCache


def main() -> None:
    cache = SimpleCache(threshold=2, default_timeout=timedelta(minutes=10))
    print("默认有效期（秒）", cache.default_timeout)

    cache.set("商品名", "绿茶")
    cache.set("库存", 12, timeout=timedelta(minutes=1))
    cache.set("价格", 25, timeout=timedelta(minutes=5))
    print("第三次写入后", cache.get_dict("商品名", "库存", "价格"))

    # 本次写入前已有 3 项，超过阈值，清理时会优先移除最早到期的库存。
    cache.set("分类", "茶叶")
    print("第四次写入后", cache.get_dict("商品名", "库存", "价格", "分类"))


if __name__ == "__main__":
    main()
