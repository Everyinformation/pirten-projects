"""用 SimpleCache 演示缓存的写入、读取和删除。"""

import sys
from pathlib import Path

# 优先使用本项目 src 目录下的 CacheLib。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cachelib import SimpleCache


def main() -> None:
    cache = SimpleCache()
    print("写入成功", cache.set("message", "Hello, CacheLib!"))
    print("读取结果", cache.get("message"))
    print("删除成功", cache.delete("message"))
    print("删除后读取", cache.get("message"))


if __name__ == "__main__":
    main()
