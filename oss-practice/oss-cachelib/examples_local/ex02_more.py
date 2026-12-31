"""用 SimpleCache 批量写入、读取和删除缓存。"""

import sys
from pathlib import Path

# 优先使用本项目 src 目录下的 CacheLib。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cachelib import SimpleCache


def main() -> None:
    cache = SimpleCache(default_timeout=60)

    # 这批条目覆盖默认的 60 秒有效期，不按时间过期。
    written = cache.set_many({"apple": 3, "pear": 5}, timeout=0)
    print("写入的键", written)

    # 读取顺序与写入顺序不同，中间的 orange 未写入。
    keys = ("pear", "orange", "apple")
    print("按顺序读取", cache.get_many(*keys))
    print("按键读取", cache.get_dict(*keys))

    print("删除的键", cache.delete_many("apple", "pear"))
    print("删除后读取", cache.get_dict(*keys))


if __name__ == "__main__":
    main()
