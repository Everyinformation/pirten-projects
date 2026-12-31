"""用相同的读写操作比较 LRUCache 和 FIFOCache 的淘汰顺序。"""

from cachetools import FIFOCache, LRUCache


def run(cache):
    cache["a"] = 1
    cache["b"] = 2
    cache["c"] = 3
    print(f"{type(cache).__name__} 初始键 {list(cache)}")
    print(f"读取 a = {cache['a']}")

    # 只查看键，避免读取其他值时改变 LRU 的使用顺序。
    evicted = []
    for key, value in (("d", 4), ("e", 5), ("f", 6)):
        before = list(cache)
        cache[key] = value
        removed = [old for old in before if old not in cache]
        assert len(removed) == 1 and key in cache
        evicted.append(removed[0])
        print(f"写入 {key}，淘汰 {removed[0]}，剩余键 {list(cache)}")

    return evicted


def main():
    lru = run(LRUCache(maxsize=3))
    fifo = run(FIFOCache(maxsize=3))
    assert lru == ["b", "c", "a"]
    assert fifo == ["a", "b", "c"]
    print("读取 a 后，LRU 将 a 标记为最近使用，FIFO 仍最先淘汰 a。")


if __name__ == "__main__":
    main()
