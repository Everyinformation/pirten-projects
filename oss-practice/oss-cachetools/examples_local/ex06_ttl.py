"""用假时钟区分 TTLCache 的到期失效和惰性清理。"""

from cachetools import TTLCache


def main():
    now = [0]
    cache = TTLCache(maxsize=2, ttl=5, timer=lambda: now[0])
    cache["a"] = 1
    print(f"t={now[0]} 写入 a")

    now[0] = 2
    cache["b"] = 2
    print(f"t={now[0]} 写入 b")

    now[0] = 4
    value = cache["a"]
    print(f"t={now[0]} 读取 a = {value}")
    assert value == 1

    now[0] = 5
    assert "a" not in cache and "b" in cache
    try:
        cache["a"]
    except KeyError:
        print(f"t={now[0]} 读取 a 触发 KeyError，仍能读取 b = {cache['b']}")
    else:
        raise AssertionError("a 到期后仍能读取")

    # 此处先不调用 len(cache)，以免它提前清理过期条目。
    expired = list(cache.expire())
    print(f"t={now[0]} expire() 移除 {expired}")
    assert expired == [("a", 1)]

    now[0] = 7
    assert "b" not in cache
    remaining = len(cache)
    expired = list(cache.expire())
    print(f"t={now[0]} len(cache) = {remaining}，随后 expire() 返回 {expired}")
    assert remaining == 0 and expired == []


if __name__ == "__main__":
    main()
