"""演示 SimpleCache 对空键、特殊字符、None 和无效超时参数的处理。"""

import sys
from pathlib import Path

# 优先使用本项目 src 目录下的 CacheLib。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cachelib import SimpleCache


def main() -> None:
    cache = SimpleCache()

    cache.set("", "")
    print("空键对应的值", repr(cache.get("")))

    key = "商品/绿茶 50g"
    cache.set(key, 12)
    print("特殊字符键", cache.get_dict(key))

    # get() 对这两种情况都返回 None，可用 has() 区分。
    cache.set("cached_none", None)
    for name in ("cached_none", "missing"):
        print(f"{name}  get={cache.get(name)!r}  has={cache.has(name)}")

    # 故意传入字符串，观察写入失败后原值是否保留。
    try:
        cache.set(key, 99, timeout="60")
    except TypeError as exc:
        print("无效超时参数", type(exc).__name__, exc)
    print("尝试覆盖后读取", cache.get(key))


if __name__ == "__main__":
    main()
