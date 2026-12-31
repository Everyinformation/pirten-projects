"""用函数体的执行次数验证 @cached 的命中统计和缓存清空行为。"""

from cachetools import CacheInfo, LRUCache, cached


def main():
    calls = 0

    @cached(cache=LRUCache(maxsize=2), info=True)
    def square(n):
        nonlocal calls
        calls += 1
        return n * n

    for n, expected_calls in ((3, 1), (3, 1), (4, 2), (3, 2)):
        result = square(n)
        print(f"square({n}) = {result}，底层累计执行 {calls} 次，{square.cache_info()}")
        assert result == n * n
        assert calls == expected_calls

    assert square.cache_info() == CacheInfo(hits=2, misses=2, maxsize=2, currsize=2)

    square.cache_clear()
    print(f"清空缓存后，底层累计执行 {calls} 次，{square.cache_info()}")
    assert calls == 2
    assert square.cache_info() == CacheInfo(hits=0, misses=0, maxsize=2, currsize=0)

    result = square(3)
    print(f"square(3) = {result}，底层累计执行 {calls} 次，{square.cache_info()}")
    assert result == 9 and calls == 3
    assert square.cache_info() == CacheInfo(hits=0, misses=1, maxsize=2, currsize=1)


if __name__ == "__main__":
    main()
